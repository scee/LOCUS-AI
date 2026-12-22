"""Carregamento de referências CAOP e validação de linhas territoriais."""
from __future__ import annotations
from pathlib import Path
import pandas as pd
from pipeline.normalization import compare_territorial_code_name

def load_caop_references(reference_dir: str | Path) -> dict:
    """
    Carrega CSVs exportados de CAOP 2012.1, 2013 e 2025.
    O diretório deve conter:
      ca op_freguesias_2012_1.csv, ca op_freguesias_2013.csv e ca op_freguesias_2025.csv (substituir "ca op" por "caop" nos nomes reais)
    """
    folder = Path(reference_dir)
    references = {}
    files = {
        "2012.1": "caop_freguesias_2012_1.csv",
        "2013": "caop_freguesias_2013.csv",
        "2025": "caop_freguesias_2025.csv",
    }
    for version, filename in files.items():
        path = folder / filename
        if not path.exists():
            continue
        df = pd.read_csv(path, dtype=str).fillna("")
        by_code = {}
        for row in df.to_dict("records"):
            by_code[row["code"]] = {
                "official_name": row.get("official_name", ""),
                "simplified_name": row.get("simplified_name", ""),
                "municipality": row.get("municipality", ""),
            }
        references[version] = by_code
    if not references:
        raise FileNotFoundError(f"Não foram encontradas referências CAOP em {folder}")
    return references

def validate_territorial_row(code: object, name: object, references: dict) -> dict:
    return compare_territorial_code_name(code, name, references)
