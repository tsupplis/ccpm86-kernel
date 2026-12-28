"""Verify the published XIOS against the linker's files and the fixed ABI."""
import json
from pathlib import Path
import re
import sys

con, sym, mapping = map(Path, sys.argv[1:])
work = Path(".xios") / con.stem


def require(condition, message):
    if not condition:
        raise SystemExit(f"{con}: {message}")


# The CMD header has nine-byte group descriptors. Only the CODE group
# is present. CMDMOD may clear bit 5 of byte 127 and change nothing else.
raw = (work / "linked.con").read_bytes()
image = con.read_bytes()
require(len(raw) >= 128 and raw[0] == 1 and raw[9] == 0 and raw[127] == 0x20,
        "unexpected LINK86 group layout or flags")
require(image == raw[:127] + b"\0" + raw[128:], "incorrect CMDMOD output")
for path in (sym, mapping):
    require(path.read_bytes() == (work / ("linked" + path.suffix)).read_bytes(),
            f"{path} differs from LINK86 output")

# CODE length is measured in 16-byte paragraphs. Exclude file padding.
loaded = int.from_bytes(image[1:3], "little") * 16
code = image[128:128 + loaded]
require(len(code) == loaded and loaded >= 0xC06, "invalid CODE length")
symbols = {
    name: int(value, 16)
    for value, name in re.findall(r"\b([0-9A-F]{4})\s+([A-Z][A-Z0-9]*)", sym.read_text())
}
for name, offset in json.loads(Path("xios/abi.json").read_text()).items():
    require(symbols.get(name) == offset,
            f"{sym}: {name} expected {offset:04X}h, got {symbols.get(name)!r}")

# E9 displacements are relative to the next instruction, with 16-bit IP.
for slot, name in ((0xC00, "INIT"), (0xC03, "ENTRY")):
    displacement = int.from_bytes(code[slot + 1:slot + 3], "little", signed=True)
    target = (slot + 3 + displacement) & 0xFFFF
    require(code[slot] == 0xE9 and target == symbols.get(name),
            f"invalid jump to {name} at {slot:04X}h")

# Preserve the diagnostic report for the checked build. Use factors are
# RASM86 percentages per module, independent of the loaded byte length.
usage = {}
for module in ("core", "console", "devices"):
    log = work / (module + ".log")
    match = re.search(r"Use factor:\s*(\d+)%", log.read_text(encoding="latin1"))
    require(match, f"{log}: missing use factor")
    usage[module] = int(match[1])
report = dict(variant=con.stem, use_factor=usage, file_bytes=len(image), loaded_bytes=loaded)
(work / "result.json").write_text(json.dumps(report, indent=2) + "\n")
print(f"PASS {con}: ABI, entry jumps, link outputs, {loaded} loaded bytes")
