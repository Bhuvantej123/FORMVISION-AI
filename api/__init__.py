"""HTTP API over the FORMVISION core. Thin routes only: all logic stays in formvision/."""

from .app import create_app

__all__ = ["create_app"]
