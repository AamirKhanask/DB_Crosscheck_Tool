"""Where the app keeps its files. Works from source and from a single-file .exe.

Single .exe: the built-in logic travels inside the .exe. On every start a "config" folder is created next to the .exe and
live_check.yaml is (re)written there from the .exe. Advanced users may put their own rules in config/live_check_user.yaml.
If the folder next to the .exe cannot be written (e.g. C:\\Program Files), %LOCALAPPDATA%\\MW Live Check is used.
"""
import json
import os
import shutil
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
EXE_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", EXE_DIR)) if FROZEN else EXE_DIR


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except Exception:
        return False


APP_DIR = EXE_DIR
if FROZEN and not _writable(EXE_DIR / "config"):
    APP_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "MW Live Check"

CONFIG_DIR = APP_DIR / "config"
LIVE_CHECK_DEFAULT = CONFIG_DIR / "live_check.yaml"
LIVE_CHECK_USER = CONFIG_DIR / "live_check_user.yaml"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
DEFAULT_OUTPUT_DIR = APP_DIR / "Results"


def prepare():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if FROZEN:
        src = BUNDLE_DIR / "default_config" / "live_check.yaml"
        try:
            if src.exists():
                shutil.copyfile(src, LIVE_CHECK_DEFAULT)
        except Exception:
            pass


def load_settings() -> dict:
    try:
        d = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_settings(d: dict):
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(d, indent=2), encoding="utf-8")
    except Exception:
        pass
