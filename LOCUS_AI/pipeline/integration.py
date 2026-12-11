"""
Integração inicial de datasets E-REDES para o LOCUS AI.

Granularidade de saída: mês × código de freguesia × nível de tensão.
O dataset de consumo municipal é a base (variável observada). Os restantes
datasets são agregados primeiro à granularidade mês × freguesia e só depois
associados à base, evitando relações muitos-para-muitos.

A ausência de uma observação num dataset auxiliar permanece NaN: não é
convertida automaticamente em zero, porque ausência de registo não prova
ausência da característica.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable
import re
import unicodedata

import pandas as pd


TARGET_FILE = "3-consumos-faturados-por-municipio-ultimos-10-anos.csv"

# Ficheiros que podem contribuir com variáveis auxiliares mensais.
FEATURE_FILES = {
    "upac": "8-total-upac-mensal.csv",
    "pes": "20-caracterizacao-pes-contrato-ativo.csv",
    "clients": "clientes-por-escalao-de-potencia.csv",
    "contracted_power": "potencia-contratada-contratos-ativos-municipio.csv",
}

# Estes ficheiros não entram na integração mensal inicial:
# - consumos-faturados-por-periodo-tarifario.csv: contém desagregações
#   do próprio consumo e pode introduzir leakage na previsão.
# - postos_carregamento_ves.csv: granularidade trimestral.
# - cadastro_iluminacao_publica.csv: cobertura temporal observada apenas
#   em 2026 na amostra fornecida; ainda não é uma série histórica utilizável.


def _key(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value).casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", text)


def _find_column(df: pd.DataFrame, aliases: Iterable[str], required: bool = True):
    lookup = {_key(c): c for c in df.columns}
    for alias in aliases:
        if _key(alias) in lookup:
            return lookup[_key(alias)]
    if required:
        raise ValueError(f"Não foi encontrada nenhuma coluna de {list(aliases)}. "
                         f"Colunas disponíveis: {list(df.columns)}")
    return None


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Dataset não encontrado: {path}")
    # Os datasets E-REDES fornecidos usam separador ';' e UTF-8 BOM.
    return pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str,
                       low_memory=False)


def _to_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(cleaned, errors="coerce")


def _month_key(df: pd.DataFrame) -> pd.Series:
    date_col = _find_column(df, ["Data"], required=False)
    if date_col:
        parsed = pd.to_datetime(df[date_col].astype("string"), errors="coerce")
        # Formatos YYYY-MM e YYYY-MM-DD são aceites.
        return parsed.dt.to_period("M").astype("string")
    year_col = _find_column(df, ["Ano"])
    month_col = _find_column(df, ["Mês", "Mes"])
    year = _to_numeric(df[year_col]).astype("Int64").astype("string")
    month = _to_numeric(df[month_col]).astype("Int64").astype("string").str.zfill(2)
    return year + "-" + month


def _territory_key(df: pd.DataFrame) -> pd.Series:
    col = _find_column(df, [
        "Código Freguesia", "coddistritoconcelhofreguesia",
        "CodDistritoConcelhoFreguesia", "Código Distrito Concelho Freguesia",
        "CodDistritoConcelhoFreguesia",
    ])
    return df[col].astype("string").str.strip().str.upper()


def _base_consumption(path: Path) -> pd.DataFrame:
    raw = _read_csv(path)
    date_col = _find_column(raw, ["Data"])
    code_col = _find_column(raw, ["Código Freguesia"])
    name_col = _find_column(raw, ["Freguesia"], required=False)
    voltage_col = _find_column(raw, ["Nível de Tensão"])
    value_col = _find_column(raw, ["Energia Ativa"])

    base = pd.DataFrame({
        "date": pd.to_datetime(raw[date_col].astype("string"), errors="coerce").dt.to_period("M").dt.to_timestamp(),
        "territory_code": raw[code_col].astype("string").str.strip().str.upper(),
        "territory_name": raw[name_col].astype("string").str.strip() if name_col else pd.NA,
        "voltage_level": raw[voltage_col].astype("string").str.strip(),
        "target_consumption_kwh": _to_numeric(raw[value_col]),
    })
    base = base.dropna(subset=["date", "territory_code", "voltage_level", "target_consumption_kwh"])
    key = ["date", "territory_code", "voltage_level"]
    if base.duplicated(key).any():
        # Não somar silenciosamente: duplicados na base carecem de explicação.
        duplicates = int(base.duplicated(key).sum())
        raise ValueError(f"A base contém {duplicates} chaves mensais duplicadas: {key}")
    base["year"] = base["date"].dt.year
    base["month"] = base["date"].dt.month
    return base.sort_values(key).reset_index(drop=True)


def _aggregate_feature(path: Path, kind: str) -> pd.DataFrame:
    raw = _read_csv(path)
    raw["_date"] = pd.to_datetime(_month_key(raw), format="%Y-%m", errors="coerce")
    raw["_territory_code"] = _territory_key(raw)
    raw = raw.dropna(subset=["_date", "_territory_code"])
    keys = ["_date", "_territory_code"]

    if kind == "upac":
        count_col = _find_column(raw, ["Número de Instalações"])
        capacity_col = _find_column(raw, ["Potência Total Instalada UPAC (kW)"])
        raw["_installations"] = _to_numeric(raw[count_col])
        raw["_capacity_kw"] = _to_numeric(raw[capacity_col])
        out = raw.groupby(keys, as_index=False).agg(
            upac_installations=("_installations", "sum"),
            upac_capacity_kw=("_capacity_kw", "sum"),
        )
    elif kind == "pes":
        cpes_col = _find_column(raw, ["cpes"])
        raw["_cpes"] = _to_numeric(raw[cpes_col])
        out = raw.groupby(keys, as_index=False).agg(active_cpes=("_cpes", "sum"))
    elif kind == "clients":
        count_col = _find_column(raw, ["Número de Contratos"])
        raw["_contracts"] = _to_numeric(raw[count_col])
        out = raw.groupby(keys, as_index=False).agg(
            contracts_by_power_band=("_contracts", "sum")
        )
    elif kind == "contracted_power":
        power_col = _find_column(raw, ["Potência Contratada"])
        count_col = _find_column(raw, ["Número de Contratos"])
        raw["_power"] = _to_numeric(raw[power_col])
        raw["_contracts"] = _to_numeric(raw[count_col])
        out = raw.groupby(keys, as_index=False).agg(
            contracted_power=("_power", "sum"),
            power_contracts=("_contracts", "sum"),
        )
    else:
        raise ValueError(f"Tipo de feature desconhecido: {kind}")

    out = out.rename(columns={"_date": "date", "_territory_code": "territory_code"})
    if out.duplicated(["date", "territory_code"]).any():
        raise AssertionError(f"Agregação {kind} não produziu chave única.")
    return out


def build_integrated_dataset(
    data_dir: str | Path,
    output_path: str | Path | None = None,
    feature_files: dict[str, str] | None = None,
    include_optional: bool = True,
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Constrói a tabela mensal de consumo com variáveis auxiliares territoriais.

    Args:
        data_dir: pasta que contém os CSV E-REDES.
        output_path: caminho opcional para guardar o resultado (CSV ';').
        feature_files: permite substituir os nomes dos ficheiros auxiliares.
        include_optional: se False, integra apenas a base de consumo.

    Returns:
        DataFrame com uma linha por mês, freguesia e nível de tensão.
    """
    folder = Path(data_dir)
    if verbose:
        print(f"[1/5] A carregar dataset-base: {TARGET_FILE}", flush=True)
    base = _base_consumption(folder / TARGET_FILE)
    result = base.copy()
    if verbose:
        print(f"      Base carregada: {len(base):,} linhas.", flush=True)

    if include_optional:
        files = dict(FEATURE_FILES)
        if feature_files:
            files.update(feature_files)
        total = len(files)
        for index, (kind, filename) in enumerate(files.items(), start=2):
            path = folder / filename
            if verbose:
                print(f"[{index}/{total + 1}] A agregar {filename}...", flush=True)
            if not path.exists():
                # Features auxiliares são opcionais; a ausência fica registada
                # como colunas NaN para manter um esquema estável.
                expected = {
                    "upac": ["upac_installations", "upac_capacity_kw"],
                    "pes": ["active_cpes"],
                    "clients": ["contracts_by_power_band"],
                    "contracted_power": ["contracted_power", "power_contracts"],
                }[kind]
                for col in expected:
                    result[col] = pd.NA
                continue
            feature = _aggregate_feature(path, kind)
            if verbose:
                print(f"      Agregação concluída: {len(feature):,} chaves mensais.", flush=True)
            result = result.merge(
                feature, on=["date", "territory_code"], how="left",
                validate="many_to_one",
            )
            if verbose:
                print(f"      Integração concluída; linhas na base: {len(result):,}.", flush=True)

    result = result.sort_values(["date", "territory_code", "voltage_level"]).reset_index(drop=True)
    if output_path is not None:
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        result.to_csv(destination, sep=";", index=False, encoding="utf-8-sig")
        if verbose:
            print(f"      Resultado guardado em: {destination}", flush=True)
    if verbose:
        print(f"[Concluído] Dataset integrado: {len(result):,} linhas × {len(result.columns)} colunas.", flush=True)
    return result


def build_quarterly_ev_features(path: str | Path) -> pd.DataFrame:
    """
    Prepara separadamente os postos de carregamento (trimestral).
    Não faz merge automático com a tabela mensal.
    """
    raw = _read_csv(Path(path))
    quarter_col = _find_column(raw, ["Trimestre"])
    code_col = _find_column(raw, ["CodDistritoConcelhoFreguesia"])
    power_col = _find_column(raw, ["Potência Máxima Admissível (kW)"])
    points_col = _find_column(raw, ["Pontos de ligação para instalações de PCVE"])
    raw["_quarter"] = raw[quarter_col].astype("string").str.strip()
    raw["_code"] = raw[code_col].astype("string").str.strip().str.upper()
    raw["_power"] = _to_numeric(raw[power_col])
    raw["_points"] = _to_numeric(raw[points_col])
    return raw.groupby(["_quarter", "_code"], as_index=False).agg(
        ev_max_admissible_power_kw=("_power", "sum"),
        ev_connection_points=("_points", "sum"),
    ).rename(columns={"_quarter": "quarter", "_code": "territory_code"})
