import pandas as pd
from pathlib import Path

from pipeline.acquisition import load_dataset


def characterize_dataset(df, dataset_name="dataset"):
    """
    Caracteriza a estrutura e qualidade de um DataFrame.
    """

    report = {}

    # Identificacao
    report["dataset"] = dataset_name

    # Dimensoes
    report["rows"] = len(df)
    report["columns"] = len(df.columns)

    # Memoria
    report["memory_mb"] = round(
        df.memory_usage(deep=True).sum()
        / (1024 ** 2),
        2
    )

    # Tipos de dados
    report["data_types"] = (
        df.dtypes.astype(str).to_dict()
    )

    # Valores em falta
    report["missing_values"] = (
        df.isnull().sum().to_dict()
    )

    report["missing_percentage"] = (
        (df.isnull().mean() * 100)
        .round(2)
        .to_dict()
    )

    # Valores unicos
    report["unique_values"] = (
        df.nunique().to_dict()
    )

    # Duplicados
    report["duplicate_rows"] = int(
        df.duplicated().sum()
    )

    # Estatisticas numericas
    report["numeric_statistics"] = (
        df.describe().round(2).to_dict()
    )

    return report


def profile_file(file_path):
    """
    Carrega e caracteriza um ficheiro.
    """

    path = Path(file_path)

    df = load_dataset(path)

    report = characterize_dataset(
        df,
        dataset_name=path.name
    )

    return df, report


def print_report(report):
    """
    Apresenta o relatorio no terminal.
    """

    print("\n" + "=" * 50)
    print("DATASET:", report["dataset"])
    print("=" * 50)

    print(f"Linhas: {report['rows']}")
    print(f"Colunas: {report['columns']}")
    print(f"Memoria: {report['memory_mb']} MB")

    print("\nTIPOS DE DADOS")
    print(pd.Series(report["data_types"]))

    print("\nVALORES EM FALTA")
    print(pd.Series(report["missing_values"]))

    print("\nVALORES EM FALTA (%)")
    print(pd.Series(report["missing_percentage"]))

    print("\nVALORES UNICOS")
    print(pd.Series(report["unique_values"]))

    print("\nLINHAS DUPLICADAS")
    print(report["duplicate_rows"])

    print("\nESTATISTICAS NUMERICAS")
    print(pd.DataFrame(
        report["numeric_statistics"]
    ).T)   