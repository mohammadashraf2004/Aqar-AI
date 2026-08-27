"""Back-compat shim. Canonical config now lives in ``core.config`` (D10)."""
from core.config import Settings, get_settings

__all__ = ["Settings", "get_settings"]
