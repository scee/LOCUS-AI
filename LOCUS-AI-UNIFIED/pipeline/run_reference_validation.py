"""Validação territorial e postal em lote, otimizada por valores distintos.\n\nInclui estados separados para nomes em falta e códigos agregados/placeholders.

Executar a partir da raiz do projeto:
    python -m pipeline.run_reference_validation
"""
from __future__ import annotations

import argparse
import math
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd

from pipeline.normalization import validate_postal_value, load_postal_reference
from pipeline.territorial_validation import load_caop_references, validate_territorial_row

try:
    from tqdm import tqdm
except ImportError:  # tqdm é opcional
    tqdm = None

CODE_ALIASES = {"codigofreguesia", "coddistritoconcelhofreguesia", "codfreguesia"}
NAME_ALIASES = {"freguesia", "nomefreguesia"}
POSTAL_ALIASES = {"codigopostal", "codpostal", "postalcode"}


def _header_key(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value).casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", value)


def _find_column(columns, aliases):
    keyed = {_header_key(c): c for c in columns}
    for alias in aliases:
        if alias in keyed:
            return keyed[alias]
    return None


def _progress(iterable, **kwargs):
    return tqdm(iterable, **kwargs) if tqdm is not None else iterable


def _postal_reference_path(requested: Path) -> Path:
    """Aceita o nome recomendado e faz fallback para o nome original antigo."""
    if requested.exists():
        return requested
    alternatives = [
        requested.with_name("codigos_postais.csv"),
        Path("data/reference/codigos_postais/codigos_postais.csv"),
    ]
    for candidate in alternatives:
        if candidate.exists():
            print(f"[INFO] Referência postal encontrada em: {candidate}")
            return candidate
    raise FileNotFoundError(
        f"Referência postal não encontrada: {requested}. "
        "Confirma o caminho ou usa --postal-reference."
    )


def run(
    input_dir: str = "data/raw/eredes",
    output_dir: str = "reports/normalization",
    reference_dir: str = "data/reference/caop/referencias",
    postal_reference: str = "data/reference/codigos_postais/codigos_postais_referencia.csv",
    chunksize: int = 100_000,
):
    input_path, output_path = Path(input_dir), Path(output_dir)
    if not input_path.exists():
        raise FileNotFoundError(f"Pasta de datasets não encontrada: {input_path.resolve()}")
    if chunksize <= 0:
        raise ValueError("chunksize tem de ser superior a zero.")

    files = sorted(input_path.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"Não foram encontrados CSV em {input_path.resolve()}")

    output_path.mkdir(parents=True, exist_ok=True)
    territorial_out = output_path / "validacao_codigo_designacao.csv"
    postal_out = output_path / "validacao_codigos_postais.csv"
    # Evita misturar resultados de execuções anteriores.
    for old in (territorial_out, postal_out):
        if old.exists():
            old.unlink()

    print("[INFO] A carregar referências CAOP...")
    references = load_caop_references(reference_dir)
    postal_path = _postal_reference_path(Path(postal_reference))
    print("[INFO] A carregar referência postal...")
    full_codes, prefixes4 = load_postal_reference(str(postal_path))
    print(f"[INFO] Referências carregadas: {len(references)} versões CAOP, "
          f"{len(full_codes):,} códigos postais completos e {len(prefixes4):,} prefixos.")

    # Counter conserva memória proporcional aos pares/valores distintos, não ao nº de linhas.
    territorial_counts = Counter()
    postal_counts = Counter()
    total_rows = 0
    start_all = time.perf_counter()

    for file_index, file_path in enumerate(files, start=1):
        print(f"\n[{file_index}/{len(files)}] {file_path.name}")
        start_file = time.perf_counter()
        header = pd.read_csv(file_path, sep=";", encoding="utf-8-sig", nrows=0)
        code_col = _find_column(header.columns, CODE_ALIASES)
        name_col = _find_column(header.columns, NAME_ALIASES)
        postal_col = _find_column(header.columns, POSTAL_ALIASES)
        usecols = list(dict.fromkeys(c for c in (code_col, name_col, postal_col) if c))
        if not usecols:
            print("  [SKIP] Não foram encontradas colunas territoriais ou postais reconhecidas.")
            continue
        print("  Colunas:", ", ".join(usecols))

        rows_file = 0
        reader = pd.read_csv(
            file_path, sep=";", encoding="utf-8-sig", dtype=str,
            usecols=usecols, chunksize=chunksize, low_memory=False,
        )
        chunks = _progress(reader, desc="  Blocos", unit="bloco", leave=True)
        for chunk in chunks:
            rows = len(chunk)
            rows_file += rows
            total_rows += rows

            # Territorial: agrupa primeiro por pares distintos no bloco.
            # Só chama a função Python uma vez por par código/designação distinto.
            if code_col and name_col:
                pairs = (chunk[[code_col, name_col]]
                         .fillna("")
                         .groupby([code_col, name_col], dropna=False, sort=False)
                         .size())
                for (code, name), count in pairs.items():
                    result = validate_territorial_row(code, name, references)
                    key = (
                        file_path.name, result["code"] or "", result["name"] or "",
                        result["status"], ";".join(result["matched_versions"]),
                        ";".join(result["reference_name_candidates"]),
                    )
                    territorial_counts[key] += int(count)

            # Postal: valida cada valor distinto no bloco, não cada linha.
            if postal_col:
                values = chunk[postal_col].fillna("").value_counts(dropna=False, sort=False)
                for value, count in values.items():
                    result = validate_postal_value(value, full_codes, prefixes4)
                    key = (file_path.name, str(value), result["value"] or "", result["status"])
                    postal_counts[key] += int(count)

            if tqdm is None and rows_file % (chunksize * 5) == 0:
                elapsed = time.perf_counter() - start_file
                print(f"  {rows_file:,} linhas processadas ({elapsed/60:.1f} min).")

        elapsed_file = time.perf_counter() - start_file
        print(f"  [OK] {rows_file:,} linhas em {elapsed_file/60:.1f} min.")

    if territorial_counts:
        rows = [
            {"dataset": k[0], "codigo_freguesia": k[1], "designacao_dataset": k[2],
             "resultado": k[3], "versoes_correspondentes": k[4],
             "designacoes_referencia": k[5], "ocorrencias": count}
            for k, count in territorial_counts.items()
        ]
        pd.DataFrame(rows).sort_values("ocorrencias", ascending=False).to_csv(
            territorial_out, sep=";", index=False, encoding="utf-8-sig")

    if postal_counts:
        rows = [
            {"dataset": k[0], "valor_original": k[1], "valor_normalizado": k[2],
             "resultado": k[3], "ocorrencias": count}
            for k, count in postal_counts.items()
        ]
        pd.DataFrame(rows).sort_values("ocorrencias", ascending=False).to_csv(
            postal_out, sep=";", index=False, encoding="utf-8-sig")

    elapsed_all = time.perf_counter() - start_all
    result = {
        "datasets": len(files), "linhas_processadas": total_rows,
        "territorial_groups": len(territorial_counts),
        "postal_groups": len(postal_counts), "output_dir": str(output_path),
        "elapsed_seconds": round(elapsed_all, 2),
    }
    print("\n[CONCLUÍDO]", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", default="data/raw/eredes")
    parser.add_argument("--output-dir", default="reports/normalization")
    parser.add_argument("--reference-dir", default="data/reference/caop/referencias")
    parser.add_argument("--postal-reference", default="data/reference/codigos_postais/codigos_postais_referencia.csv")
    parser.add_argument("--chunksize", type=int, default=100_000)
    args = parser.parse_args()
    run(args.input_dir, args.output_dir, args.reference_dir,
        args.postal_reference, args.chunksize)


if __name__ == "__main__":
    main()
