"""Reserve linked static data and a 2 KiB stack for the heap-free window tools."""
import re
import subprocess
import sys

match = re.search(r"^Code:\s*[0-9a-f]+\s+Data:\s*([0-9a-f]+)\s+Udata:\s*([0-9a-f]+)\b",
                  sys.stdin.read(), re.IGNORECASE | re.MULTILINE)
if not match:
    sys.exit("Missing Aztec data sizes in link output")
size = (sum(int(field, 16) for field in match.groups()) + 2048 + 15) & ~15
if size > 65536:
    sys.exit("Window command data and stack exceed one segment")
subprocess.run(["cmdmod", "-n", f"{size:x}", "-m", f"{size:x}", sys.argv[1], "1"],
               check=True)
