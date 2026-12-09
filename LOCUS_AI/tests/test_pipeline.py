from pipeline.acquisition import list_datasets
from pipeline.characterization import (
    profile_file,
    print_report
)

DATA_DIR = "data/raw/eredes"

# Listar datasets
datasets = list_datasets(DATA_DIR)

print(f"Datasets encontrados: {len(datasets)}")

for dataset in datasets:
    print(dataset.name)

# Testar apenas o primeiro dataset
if datasets:
    df, report = profile_file(datasets[0])

    print_report(report)

    """
    print("\n--- PRIMEIRAS OBSERVAÇÕES ---")
    print(df.head(10).to_string())

    print("\n--- NOMES DAS COLUNAS ---")
    print(df.columns.tolist())

    print("\n--- VALORES DE ENERGIA ATIVA ---")
    print(df["Energia Ativa"].head(10))

    print("\n--- SEGUNDA COLUNA DE ENERGIA ---")
    print(df["Energia Ativa.1"].head(10))

    print("\n--- CÓDIGOS POSTAIS ESPECIAIS ---")
    print(df["Código Postal"].value_counts().head(15))

    print("\n--- DATAS ---")
    print(df["Data"].head(10))
    """