from pathlib import Path
from typing import Any
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "vascout.db"


def _load_yaml(filename: str) -> dict[str, Any]:
    path = CONFIG_DIR / filename
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_schema() -> dict[str, Any]:
    return _load_yaml("schema.yaml")


def load_positions() -> dict[str, Any]:
    return _load_yaml("positions.yaml")["positions"]


def load_leagues_config() -> dict[str, Any]:
    return _load_yaml("leagues.yaml")


def get_all_metric_fields() -> dict[str, dict[str, Any]]:
    """Retorna um mapa plano {field_name: metadata} para todas as categorias."""
    schema = load_schema()
    flat: dict[str, dict[str, Any]] = {}
    for cat_key, cat_data in schema["categories"].items():
        for field_name, meta in cat_data["fields"].items():
            flat[field_name] = {**meta, "category": cat_key, "category_label": cat_data["label"]}
    return flat
