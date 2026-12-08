"""Local packaged disks and PCE drive names for RUNZ80 guest tests."""
from pathlib import Path

MEDIA = Path(__file__).resolve().parents[1] / "media"
CONFIG = MEDIA / "ccpm86.cfg"
BOOT = MEDIA / "ccpmnative.img"
DATA = MEDIA / "ccpmtools.img"
BOOT_SLOT = "ccpm86.img"
DATA_SLOT = "ccpmtools.img"
HELP_DRIVE = "A"
HELP_PROMPT = 'HELP>'
HELP_EXIT = 'Return'
