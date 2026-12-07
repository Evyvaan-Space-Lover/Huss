import os
from pathlib import Path


def get_app_data_dir():
    """Return the writable directory used by both source and desktop runs."""
    explicit = os.getenv("HUSS_DATA_DIR")
    if explicit:
        path = Path(explicit).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path

    base_dir = Path(__file__).resolve().parent
    path = base_dir / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_database_path():
    return get_app_data_dir() / "huss.db"
