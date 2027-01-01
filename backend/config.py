from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PACKAGE_ROOT / "config" / "app.yaml"


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    load_dotenv(PACKAGE_ROOT / ".env")
    with CONFIG_PATH.open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    data = config["data"]
    package_root = Path(os.environ.get("PACKAGE_ROOT", data.get("package_root", ".")))
    if not package_root.is_absolute():
        package_root = (PACKAGE_ROOT / package_root).resolve()
    config["data"]["package_root"] = str(package_root)
    db_path = Path(os.environ.get("DB_PATH", data["db_path"]))
    if not db_path.is_absolute():
        db_path = package_root / db_path
    config["data"]["db_path"] = str(db_path)

    env_ai = os.environ.get("AI_ENABLED")
    config["ai"]["enabled"] = _as_bool(env_ai, bool(config["ai"].get("enabled", True)))
    config["ai"]["api_key"] = os.environ.get("GROQ_API_KEY", "").strip()
    if not config["ai"]["api_key"]:
        config["ai"]["enabled"] = False
    return config


def reload_config() -> dict[str, Any]:
    load_config.cache_clear()
    return load_config()


def db_path() -> Path:
    return Path(load_config()["data"]["db_path"])


def package_root() -> Path:
    return Path(load_config()["data"]["package_root"])
