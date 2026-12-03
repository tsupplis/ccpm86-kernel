"""Exercise RUNZ80 on a single disposable CCP/M Native TMP boot (8088)."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
COMMAND = HERE.parent
ROOT = COMMAND.parents[1]
sys.path.insert(0, str(ROOT / "tools/816"))
from check import MEDIA, Monitor, run, write_config
from native import fixture


def exercise(work, pce, prelim, assembler):
    shutil.copy(MEDIA / "ccpmnative.img", work / "ccpm86.img")
    shutil.copy(MEDIA / "diskdefs", work)
    twist = ROOT / "tools/cpm86twist.py"
    run(work, sys.executable, twist, "untwist", MEDIA / "ccpmtools.img", "logical")
    run(work, "cpmrm", "-f", "ccpm86-320", "logical", "0:*")
    source = COMMAND / "runz80.cmd"
    shutil.copy(source, work)
    fixture(work, "smoke", (HERE / "smoke.asm").read_text())
    fixture(work, "page", (HERE / "page.asm").read_text())
    fixture(work, "search", (HERE / "search.asm").read_text())
    fixture(work, "random", (HERE / "random.asm").read_text())
    fixture(work, "args", (ROOT / "tools/816/args.asm").read_text())
    fixture(work, "fileio", (ROOT / "tools/816/fileio.asm").read_text())
    expected = bytes(range(128))
    (work / "input.dat").write_bytes(expected)
    prefix = b"".join(bytes([n]) * 128 for n in range(256))
    last_record_data = b"\xa5" + expected[1:]
    (work / "random.dat").write_bytes(prefix + last_record_data)
    for name in ("find1.key", "find2.key"):
        (work / name).touch()
    # Start with JP to the very last record. CP/M binary input must also
    # preserve embedded 1Ah bytes before that record.
    limit = 62 * 1024
    image = bytearray([0x1a]) * limit
    image[:3] = bytes.fromhex("c3 80 f8")
    code = bytes.fromhex("0e 09 11 8b f8 cd 05 00 c3 00 00")
    last_record = code + b"LIMIT OK$"
    image[limit - 128:limit - 128 + len(last_record)] = last_record
    (work / "limit.com").write_bytes(image)
    (work / "large.com").write_bytes(image + bytes(128))
    (work / "empty.com").touch()
    names = [source.name, "smoke.com", "fileio.com", "args.com", "page.com", "input.dat", "limit.com", "large.com", "empty.com"]
    names.extend(["search.com", "find1.key", "find2.key", "random.com", "random.dat"])
    if prelim:
        shutil.copy(prelim, work / "prelim.com")
        names.append("prelim.com")
    if assembler:
        shutil.copy(assembler, work / "asm.com")
        (work / "hello.asm").write_bytes(
            b"        org 100h\r\n        mvi a,42h\r\n        ret\r\n        end\r\n\x1a"
        )
        # A successful assembly must replace this longer, pre-existing file.
        (work / "hello.hex").write_bytes(b"X" * 512)
        names.extend(["asm.com", "hello.asm", "hello.hex"])
    for name in names:
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", name, "0:")
    run(work, sys.executable, twist, "twist", "logical", "ccpmtools.img")
    write_config(work, "8088")
    with subprocess.Popen([pce, "-c", "test.cfg", "-t", "null", "-g", "vga"],
                          cwd=work, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.STDOUT, text=True,
                          env=dict(os.environ, SDL_AUDIODRIVER="dummy")) as proc:
        try:
            m = Monitor(proc, work)
            m.wait("A>", prompt="A>")
            m.command("b:")
            m.wait("B>", prompt=True)
            m.command("runz80 search find?.key")
            m.wait("DIRECTORY SEARCH OK", prompt=True)
            m.command("runz80 random")
            m.wait("RANDOM I/O OK", prompt=True)
            for name, marker in (("smoke", "Z80 SMOKE OK"), ("empty", "Empty program"),
                                 ("large", "Program exceeds 62 KiB TPA"), ("limit", "LIMIT OK")):
                m.command("runz80 " + name)
                m.wait(marker, prompt=True)
            m.command("runz80 args a:one.txt b:two.bin")
            m.wait("BASE PAGE OK", prompt=True)
            m.command("runz80 page")
            m.wait("EMPTY PAGE SAVED", prompt=True)
            m.command("runz80 page a:*.tx?   b:data.* more")
            m.wait("ARG PAGE SAVED", prompt=True)
            if prelim:
                m.command("runz80 prelim")
                m.wait("Preliminary tests complete", prompt=True)
            if assembler:
                m.command("runz80 asm hello")
                m.wait("END OF ASSEMBLY", prompt=True, polls=480)
            m.command("runz80 fileio")
            m.wait("RECORD READY")
            m.send("key x")
            m.wait("RECORD CLOSED", prompt=True)
            m.send("q")
            assert proc.wait(timeout=10) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
    run(work, sys.executable, twist, "untwist", "ccpmtools.img", "after")
    run(work, "cpmcp", "-f", "ccpm86-320", "after", "0:output.dat", "result")
    assert (work / "result").read_bytes() == expected
    modified = b"\x5a" + last_record_data[1:]
    for name, contents in (("random.dat", prefix + modified),
                           ("filled.dat", bytes(256) + modified)):
        run(work, "cpmcp", "-f", "ccpm86-320", "after", "0:" + name, name + ".out")
        assert (work / (name + ".out")).read_bytes() == contents, name
    if assembler:
        run(work, "cpmcp", "-f", "ccpm86-320", "after", "0:hello.hex", "hello.out")
        record = (work / "hello.out").read_bytes()
        assert len(record) == 128
        assert record.split(b"\x1a", 1)[0] == b":030100003E42C9B3\r\n:0000000000\r\n"
        print("PASS ASM 2.0 replaced HELLO.HEX with the expected object code")
    for filename, tail, first, second in (
        ("page0.dat", b"", b"\0" + b" " * 11, b"\0" + b" " * 11),
        ("page1.dat", b" A:*.TX?   B:DATA.* MORE", b"\1????????TX?", b"\2DATA    ???"),
    ):
        run(work, "cpmcp", "-f", "ccpm86-320", "after", "0:" + filename, filename)
        page = (work / filename).read_bytes()
        assert len(page) == 256
        assert page[0x5c:0x6c] == first + bytes(4)
        assert page[0x6c:0x7c] == second + bytes(4)
        assert page[0x80:0x81 + len(tail)] == bytes([len(tail)]) + tail
    print("PASS default FCBs and counted tails verified from page-zero dumps")
    print("PASS Native TMP, 8088: output record verified byte for byte", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pce", default="pce-ibmpc")
    parser.add_argument("--prelim", type=Path, help="optional upstream prelim.com exerciser")
    parser.add_argument("--assembler", type=Path, help="optional Digital Research ASM 2.0 COM")
    args = parser.parse_args()
    scratch = ROOT / "local"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        exercise(Path(tmp), args.pce, args.prelim, args.assembler)
