"""Execução em lote da validação territorial e postal sobre data/raw/eredes/."""
from __future__ import annotations
import argparse
import re
import unicodedata
from collections import Counter
from pathlib import Path
import pandas as pd

from .normalization import validate_postal_value
from .territorial_validation import load_caop_references, validate_territorial_row
from .normalization import load_postal_reference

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

def run(input_dir: str, output_dir: str, reference_dir: str, postal_reference: str, chunksize: int = 100_000):
    input_path, output_path = Path(input_dir), Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    references = load_caop_references(reference_dir)
    full_codes, prefixes4 = load_postal_reference(postal_reference)

    territorial_counts = Counter()
    postal_counts = Counter()
    files = sorted(input_path.glob("*.csv"))
    for file_path in files:
        header = pd.read_csv(file_path, sep=";", encoding="utf-8-sig", nrows=0)
        code_col = _find_column(header.columns, CODE_ALIASES)
        name_col = _find_column(header.columns, NAME_ALIASES)
        postal_col = _find_column(header.columns, POSTAL_ALIASES)

        for chunk in pd.read_csv(file_path, sep=";", encoding="utf-8-sig", dtype=str,
                                 chunksize=chunksize, low_memory=False):
            if code_col and name_col:
                for code, name in zip(chunk[code_col], chunk[name_col]):
                    result = validate_territorial_row(code, name, references)
                    key = (file_path.name, result["code"] or "", result["name"] or "",
                           result["status"], ";".join(result["matched_versions"]),
                           ";".join(result["reference_name_candidates"]))
                    territorial_counts[key] += 1
            if postal_col:
                for value in chunk[postal_col]:
                    result = validate_postal_value(value, full_codes, prefixes4)
                    key = (file_path.name, str(value) if value is not None else "",
                           result["value"] or "", result["status"])
                    postal_counts[key] += 1

    territorial_rows = [
        {"dataset": k[0], "codigo_freguesia": k[1], "designacao_dataset": k[2],
         "resultado": k[3], "versoes_correspondentes": k[4],
         "designacoes_referencia": k[5], "ocorrencias": count}
        for k, count in territorial_counts.items()
    ]
    postal_rows = [
        {"dataset": k[0], "valor_original": k[1], "valor_normalizado": k[2],
         "resultado": k[3], "ocorrencias": count}
        for k, count in postal_counts.items()
    ]
    if territorial_rows:
        pd.DataFrame(territorial_rows).sort_values("ocorrencias", ascending=False).to_csv(
            output_path / "validacao_codigo_designacao.csv", sep=";", index=False, encoding="utf-8-sig")
    if postal_rows:
        pd.DataFrame(postal_rows).sort_values("ocorrencias", ascending=False).to_csv(
            output_path / "validacao_codigos_postais.csv", sep=";", index=False, encoding="utf-8-sig")
    return {"datasets": len(files), "territorial_groups": len(territorial_rows),
            "postal_groups": len(postal_rows), "output_dir": str(output_path)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", default="data/raw/eredes")
    parser.add_argument("--output-dir", default="reports/normalization")
    parser.add_argument("--reference-dir", default="data/reference/caop/referencias")
    parser.add_argument("--postal-reference", default="data/reference/codigos_postais/codigos_postais_referencia.csv")
    parser.add_argument("--chunksize", type=int, default=100_000)
    args = parser.parse_args()
    result = run(args.input_dir, args.output_dir, args.reference_dir, args.postal_reference, args.chunksize)
    print(result)

if __name__ == "__main__":
    main()
