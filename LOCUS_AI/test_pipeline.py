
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
