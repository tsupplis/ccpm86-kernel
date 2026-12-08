"""Build the single-floppy native TMP hardware diagnostic and rehearse it in PCE."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_816 import HERE, MEDIA, ROOT, Monitor, build, make_guest, run, switch_console, write_config


def build_floppy(work):
    build(work, cleanup_probe=True, file_probe=False)
    for tag in "ABC":
        (work / f"{tag.lower()}.com").write_bytes(make_guest(tag))
    source = (HERE / "hwspin.asm").read_text().replace("\n", "\r\n")
    (work / "hwspin.asm").write_bytes(source.encode("ascii") + b"\x1a")
    run(work, "cpm_asm80", "hwspin")
    run(work, "hexcom", "hwspin.hex")
    shutil.copy(MEDIA / "diskdefs", work)
    twist = ROOT / "tools/pack_floppy_order.py"
    run(work, "python3", twist, "untwist", MEDIA / "ccpmnative.img", "logical")
    run(work, "cpmrm", "-f", "ccpm86-320", "logical", "0:ccpm.sys")
    run(work, "cpmcp", "-f", "ccpm86-320", "logical", "ccpm.sys", "run80.cmd",
        "hwspin.com", "a.com", "b.com", "c.com", "0:")
    run(work, "python3", twist, "twist", "logical", "ccpm816.img")
    return work / "ccpm816.img"


def keyboard_test(monitor):
    monitor.wait("A>", prompt="A>")
    monitor.command("run80 hwspin.com")
    monitor.wait("SPIN RUNNING")
    switch_console(monitor, 1)
    monitor.wait("A>", prompt="A>")
    monitor.command("run80 b.com")
    monitor.wait("B ENTERED")
    monitor.send("key b")
    monitor.wait("B RESUMED")
    monitor.wait("RUN80 returned", prompt="A>")
    switch_console(monitor, 0)
    screen = monitor.wait("SPIN RUNNING")
    if "SPIN PASSED" in screen or "SPIN CORRUPT" in screen:
        raise AssertionError("Spin ended before console overlap could be confirmed")
    monitor.wait("SPIN PASSED")
    monitor.wait("RUN80 returned", prompt="A>")
    print("PASS preemption", flush=True)

    monitor.command("run80 a.com")
    monitor.wait("A ENTERED")
    switch_console(monitor, 1)
    monitor.command("abort run80 0")
    monitor.wait("A>abort run80 0", prompt="A>")
    switch_console(monitor, 0)
    monitor.wait("A ENTERED", prompt="A>")
    monitor.command("run80 c.com")
    monitor.wait("C ENTERED")
    monitor.send("key c")
    monitor.wait("C RESUMED")
    monitor.wait("RUN80 returned", prompt="A>")
    print("PASS last-guest abort and relaunch", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pce", default="pce-ibmpc")
    args = parser.parse_args()
    output = ROOT / "local/816-hardware"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        floppy = build_floppy(work)
        for cpu in ("v20", "v30"):
            run_dir = work / cpu
            run_dir.mkdir()
            shutil.copyfile(floppy, run_dir / "ccpm86.img")
            write_config(run_dir, cpu)
            print(f"Testing {cpu}", flush=True)
            with subprocess.Popen([args.pce, "-c", "test.cfg", "-t", "null", "-g", "vga"],
                                  cwd=run_dir, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, text=True,
                                  env=dict(os.environ, SDL_AUDIODRIVER="dummy",
                                           SDL_VIDEODRIVER="dummy")) as process:
                try:
                    keyboard_test(Monitor(process, run_dir))
                finally:
                    process.kill()
        result = output / floppy.name
        shutil.copyfile(floppy, result)
        print(f"{result}\nSHA-256 {hashlib.sha256(result.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
