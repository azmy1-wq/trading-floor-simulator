"""Imports every table so that Alembic compares the full schema."""

from app.modules.parameters.models import SystemParameter

__all__ = ["SystemParameter"]
