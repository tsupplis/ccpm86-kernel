"""Check both CCP/M-86 system images against the DR C binary trailer format."""
from pathlib import Path
import sys


def check(path):
    image = path.read_bytes()
    if len(image) < 128 or image[0] != 1 or image[9] != 2:
        raise ValueError(f"{path}: missing CODE or DATA group")
    code = int.from_bytes(image[1:3], "little") * 16
    data = int.from_bytes(image[10:12], "little") * 16
    start = 128 + code
    end = start + data
    # DR C rounded EOF to records when the final SYSDAT write filled a record.
    gap = (-end) % 128 if (start + 0x210) % 128 == 0 else 0
    trailer = bytes(gap) + b"GENCCPM  v3.1  [2/7/84]\n"
    if image[end:] != trailer + bytes(-(end + len(trailer)) % 128):
        raise ValueError(f"{path}: incorrect GENCCPM trailer or final record padding")
    print(f"{path}: system image trailer verified")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        check(Path(name))
