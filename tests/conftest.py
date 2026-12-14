"""Make pytest-homeassistant-custom-component find this repo's integration."""
from pathlib import Path

import custom_components

ROOT = Path(__file__).resolve().parent.parent
_path = str(ROOT / "custom_components")
if _path not in custom_components.__path__:
    custom_components.__path__.append(_path)
