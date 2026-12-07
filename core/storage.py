import os
from pathlib import Path


def get_app_data_dir():
    explicit = os.getenv("HUSS_DATA_DIR")

    if explicit:
        path = Path(explicit).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path

    project_root = Path(__file__).resolve().parent.parent
    path = project_root / "data"
    path.mkdir(parents=True, exist_ok=True)

    return path


def get_database_path():
    return get_app_data_dir() / "huss.db"