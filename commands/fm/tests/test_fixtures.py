"""Create a single CP/M record and a 40 KiB file spanning multiple extents."""
from pathlib import Path

Path("work/file.dat").write_bytes(b"INDEPENDENT FM TEST\r\n".ljust(128, b"\x1a"))
Path("work/large.dat").write_bytes(bytes(range(256)) * 160)
