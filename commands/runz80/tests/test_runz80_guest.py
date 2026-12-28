"""Local disposable disks and PCE drive names for RUNZ80 guest tests."""
from pathlib import Path

MEDIA = Path(__file__).resolve().parents[3] / "media"
CONFIG = MEDIA / "ccpm86.cfg"
BOOT = Path(__file__).resolve().parent / "work/boot.img"
DATA = Path(__file__).resolve().parent / "work/data.img"
BOOT_SLOT = "ccpm86.img"
DATA_SLOT = "ccpmtools.img"
HELP_DRIVE = "A"
HELP_PROMPT = 'HELP>'
HELP_EXIT = 'Return'
