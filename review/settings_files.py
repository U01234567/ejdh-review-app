"""The two files people edit: review.toml (journal and installation) and brand/brand.toml (colours)."""

import tomllib
from pathlib import Path

from django.conf import settings


def load_review() -> dict:
    """review.toml as a dict."""
    with (settings.BASE_DIR / "review.toml").open("rb") as file:
        return tomllib.load(file)


def load_brand() -> dict:
    """brand/brand.toml as a dict with the keys blue and gold."""
    with (settings.BASE_DIR / "brand" / "brand.toml").open("rb") as file:
        return tomllib.load(file)


def projects_dir() -> Path:
    """The folder that holds all projects, from review.toml (relative paths start at the app folder)."""
    return settings.BASE_DIR / load_review()["projects"]["path"]
