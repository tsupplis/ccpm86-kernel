"""Launch the GLASS guest and wait for its result and the returning prompt."""
from pathlib import Path
import re
import sys
from test_ccpm86_boot import boot

with boot(Path(sys.argv[1]), Path("work/guest.img")) as guest:
    guest.wait_for(lambda text: re.search(r"^A>\s*$", text, re.M))
    guest.type_command("b:livetest\n")
    guest.wait_for(lambda text: "PASS: GLASS layout, colors and TOP" in text
                   and re.search(r"^A>\s*$", text, re.M))
    print("GLASS layout, colors, TOP and return to prompt passed")
