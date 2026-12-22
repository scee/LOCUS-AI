from pathlib import Path
import traceback

from pipeline.characterization import (
    profile_csv,
    build_quality_alerts,
    save_profile_reports,
)

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw" / "eredes"
OUTPUT_DIR = BASE_DIR / "reports" / "profiling"

CHUNK_SIZE = 100_000
SEPARATOR = ";"
ENCODING = "utf-8-sig"


def main():
    if not DATA_DIR.exists():
        raise FileNotFoundError(
            f"Pasta de dados não encontrada: {DATA_DIR}"
        )

    files = sorted(DATA_DIR.glob("*.csv"))
    if not files:
        raise FileNotFoundError(
            f"Não foram encontrados CSV em: {DATA_DIR}"
        )

    summaries = []
    all_columns = []
    all_alerts = []
    errors = []

    print(f"Datasets encontrados: {len(files)}")

    for index, file_path in enumerate(files, start=1):
        print(f"\n[{index}/{len(files)}] A analisar: {file_path.name}")

        try:
            summary, columns = profile_csv(
                file_path=file_path,
                separator=SEPARATOR,
                encoding=ENCODING,
                chunksize=CHUNK_SIZE,
            )
            summaries.append(summary)
            all_columns.extend(columns)
            all_alerts.extend(build_quality_alerts(summary, columns))

            print(
                f"Concluído: {summary['rows']:,} registos | "
                f"{summary['columns']} colunas"
            )

        except Exception as exc:
            errors.append({
                "dataset": file_path.name,
                "error": str(exc),
                "traceback": traceback.format_exc(),
            })
            print(f"ERRO: {exc}")

    save_profile_reports(
        file_summaries=summaries,
        column_profiles=all_columns,
        alerts=all_alerts,
        output_dir=OUTPUT_DIR,
    )

    if errors:
        import json
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_DIR / "profiling_erros.json", "w", encoding="utf-8") as f:
            json.dump(errors, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("PROFILING TERMINADO")
    print(f"Datasets concluídos: {len(summaries)}")
    print(f"Datasets com erro: {len(errors)}")
    print(f"Alertas gerados: {len(all_alerts)}")
    print(f"Relatórios: {OUTPUT_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    main()
