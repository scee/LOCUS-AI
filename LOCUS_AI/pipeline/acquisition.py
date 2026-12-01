from pathlib import Path
import pandas as pd


SUPPORTED_FORMATS = {
    ".csv",
    ".xlsx",
    ".xls",
    ".parquet"
}


def load_dataset(
    file_path,
    separator=";",
    encoding="utf-8-sig"
):
    """
    Carrega um dataset suportado.

    Parameters
    ----------
    file_path : str | Path
        Caminho do ficheiro.
    separator : str
        Delimitador dos ficheiros CSV.
    encoding : str
        Codificacao dos ficheiros CSV.

    Returns
    -------
    pd.DataFrame
        Dataset carregado.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Ficheiro nao encontrado: {path}"
        )

    extension = path.suffix.lower()

    if extension not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Formato nao suportado: {extension}"
        )

    if extension == ".csv":
        df = pd.read_csv(
            path,
            sep=separator,
            encoding=encoding,
            low_memory=False
        )

    elif extension in [".xlsx", ".xls"]:
        df = pd.read_excel(path)

    elif extension == ".parquet":
        df = pd.read_parquet(path)

    return df


def list_datasets(directory):
    """
    Lista os datasets disponiveis numa pasta.
    """

    directory = Path(directory)

    if not directory.exists():
        raise FileNotFoundError(directory)

    files = []

    for file in directory.iterdir():

        if file.is_file():
            if file.suffix.lower() in SUPPORTED_FORMATS:
                files.append(file)

    return sorted(files)


def get_dataset_info(file_path):
    """
    Obtem informacao basica sobre um ficheiro
    sem carregar o dataset completo.
    """

    path = Path(file_path)

    return {
        "name": path.name,
        "format": path.suffix.lower(),
        "size_mb": round(
            path.stat().st_size / (1024 ** 2), 2
        ),
        "path": str(path)
    }