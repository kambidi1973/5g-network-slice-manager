"""
Application configuration loader.

Reads settings from YAML configuration files and environment variables.
"""

import os
from pathlib import Path
from typing import Any, Dict

import yaml


CONFIG_DIR = Path(__file__).resolve().parent.parent.parent / "config"


def load_config(config_file: str = "app_config.yaml") -> Dict[str, Any]:
    """Load application configuration from YAML file."""
    config_path = CONFIG_DIR / config_file
    if not config_path.exists():
        return _default_config()
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def _default_config() -> Dict[str, Any]:
    return {
        "app": {"name": "5G Network Slice Manager", "version": "1.0.0"},
        "server": {"host": os.getenv("APP_HOST", "0.0.0.0"), "port": int(os.getenv("APP_PORT", "8000"))},
        "database": {"url": os.getenv("DATABASE_URL", "sqlite:///./slice_manager.db")},
        "monitoring": {"kpi_interval_sec": 10, "sla_check_interval_sec": 30},
    }


def get_database_url() -> str:
    config = load_config()
    return config.get("database", {}).get("url", "sqlite:///./slice_manager.db")
