"""Exercise CP/M-80 and personality-specific lookup on private CCP/M images."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from test_816 import DISKS, WORK, HERE, MEDIA, ROOT, Monitor, assemble, make_guest, run, switch_console, write_config


def fixture(work, name, source):
    (work / (name + ".asm")).write_bytes(source.replace("\n", "\r\n").encode() + b"\x1a")
    run(work, "cpm_asm80", name)
    run(work, "hexcom", name + ".hex")


def prepare(work, application, pcmode):
    shutil.copy(MEDIA / "diskdefs", work)
    twist = ROOT / "tools/pack_floppy_order.py"
    kernel = DISKS / ("os.img" if pcmode else "os-native.img")
    run(work, "python3", twist, "untwist", kernel, "boot.raw")
    # TMP loads RUN80 from A:. The PC-MODE tests explicitly use B:RUN80.
    run(work, "cpmcp", "-f", "ccpm86-320", "boot.raw", ROOT / "commands/setdef/setdef.cmd", "0:")
    if not pcmode:
        run(work, "cpmcp", "-f", "ccpm86-320", "boot.raw", ROOT / "commands/run80/run80.cmd", "0:")
    run(work, "python3", twist, "twist", "boot.raw", "ccpm86.img")
    shutil.copyfile(DISKS / "blank.raw", work / "logical")
    if pcmode:
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", ROOT / "commands/run80/run80.cmd", "0:")
        # DOS int 21h/09 prints DS:0109h, then DOS 1.x INT 20h exits.
        (work / "dosok.com").write_bytes(bytes.fromhex("ba 09 01 b4 09 cd 21 cd 20")
                                         + b"DOS COM OK\r\n$")
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", "dosok.com", "0:dosok.com")
        run(work, "nasm", "-f", "bin", HERE / "dosvec.asm", "-o", "dosvec.com")
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", "dosvec.com", "0:dosvec.com")
    for tag in "ABC":
        (work / (tag.lower() + ".com")).write_bytes(make_guest(tag))
    fixture(work, "fileio", (HERE / "fileio.asm").read_text())
    fixture(work, "hwspin", (HERE / "hwspin.asm").read_text())
    fixture(work, "args", (HERE / "args.asm").read_text())
    fixture(work, "count", (HERE / "count.asm").read_text())
    fixture(work, "biosio", (HERE / "biosio.asm").read_text())
    for name in ("memhold", "chain80", "chnfail", "conowner", "longtail", "chn87"):
        shutil.copy(HERE / (name + ".a86"), work)
        assemble(work, name)
    caller = work / "chn87.cmd"
    shutil.copyfile(caller, work / "chnend.cmd")  # ordinary child, shorter UDA
    header_and_code = bytearray(caller.read_bytes())
    header_and_code[0x7f] |= 0x40  # optional 8087 in the caller's CMD header
    caller.write_bytes(header_and_code)
    (work / "empty.com").touch()
    (work / "large.com").write_bytes(bytes(65536))
    for name in ("a.com", "b.com", "c.com", "fileio.com", "hwspin.com", "empty.com", "large.com",
                 "args.com", "memhold.cmd", "chain80.cmd", "chnfail.cmd", "longtail.cmd",
                 "count.com", "biosio.com", "conowner.cmd", "chn87.cmd", "chnend.cmd"):
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", name, "0:" + name)
    run(work, "cpmcp", "-f", "ccpm86-320", "logical", ROOT / "commands/date/date.cmd", "0:c.cmd")
    if application:
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", application, "0:vtl2.com")
    for user in (0, 1):
        (work / "input.dat").write_bytes(bytes((n + user * 43) % 256 for n in range(128)))
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", "input.dat", f"{user}:input.dat")
    run(work, "cpmcp", "-f", "ccpm86-320", "logical", "fileio.com", "1:fileio.com")
    if not pcmode:
        # Only the program is shared. Its input and output belong to user 2.
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", "fileio.com", "0:public.com")
        run(work, "cpmchattr", "-f", "ccpm86-320", "logical", "s", "0:public.com")
        (work / "input.dat").write_bytes(bytes((n + 86) % 256 for n in range(128)))
        run(work, "cpmcp", "-f", "ccpm86-320", "logical", "input.dat", "2:input.dat")
    run(work, "python3", twist, "twist", "logical", "ccpmtools.img")


def native_user0_launch(m):
    m.command("user 2")
    m.wait("2B>", prompt="2B>")
    m.command("public")
    m.wait("2B>public\nRECORD READY")
    m.send("key x")
    m.wait("RECORD CLOSED", prompt="2B>")
    m.command("user 0")
    m.wait("User Number = 0", prompt="B>")


def hold_memory(m):
    # Split the reservation across consoles 1 and 3 to stay below MMP.
    # Console 2 must still be able to start CHAIN80 or RUN80.
    m.command("b:memhold")
    m.wait("MEMORY HELD")
    switch_console(m, 3)
    m.wait("A>", prompt="A>")
    m.command("b:memhold")
    m.wait("MEMORY HELD")
    switch_console(m, 2)
    m.wait("A>", prompt="A>")


def release_memory(m, first_prompt):
    for console, prompt in ((1, first_prompt), (3, "A>")):
        switch_console(m, console)
        m.wait("MEMORY HELD")
        m.send("key x")
        m.wait("MEMORY HELD", prompt=prompt)
    switch_console(m, 2)
    m.wait("Not enough memory", prompt="A>")


def memory_recovery(m):
    # A remains blocked in BDOS on console 0 while a third console tries
    # to start a new guest under pressure. Release memory only after A exits.
    switch_console(m, 1)
    m.wait("A>", prompt="A>")
    m.command("b:")
    m.wait("B>", prompt=True)
    hold_memory(m)
    m.command("b:args.com a:one.txt b:two.bin")
    m.wait("Not enough memory", prompt="A>")
    m.command("b:chain80")
    result = m.wait("CHAIN STARTED", prompt="A>").rsplit("CHAIN STARTED", 1)[1]
    assert "CHAIN RETURNED" not in result and "BASE PAGE OK" not in result, result
    switch_console(m, 0)
    m.send("key a")
    m.wait("A RESUMED", prompt=True)
    release_memory(m, "B>")
    m.command("b:args.com a:one.txt b:two.bin")
    m.wait("BASE PAGE OK", prompt="A>")
    switch_console(m, 1)
    m.command("chain80")
    m.wait("BASE PAGE OK", prompt=True)
    switch_console(m, 0)


def banners(m, cpu, pcmode):
    # Stop at the end of the XIOS equipment list, before TMP repaints it.
    con = "xios" if pcmode else "xiosnat"
    system = "ccpm.sys" if pcmode else "ccpm-native.sys"
    binary = (ROOT / "kernel/sysgen" / system).read_bytes()
    data = 128 + int.from_bytes(binary[1:3], "little") * 16
    segment = int.from_bytes(binary[data + 0x2a:data + 0x2c], "little")
    symbols = (ROOT / f"kernel/con/{con}.sym").read_text()
    offset = re.search(r"\b([0-9A-F]{4}) SIGNONDONE\b", symbols).group(1)
    m.send(f"gb {segment:x}:{offset}")
    video = m.memory("b800:0", 4000, advance=False)
    text = video[::2].decode("cp437")
    guest = cpu != "8088"
    title = "Concurrent CP/M-816" if guest else "Concurrent CP/M"
    assert title + " for the IBM PC and PC XT" in text, text
    assert ("8080 Emulation : V20/V30" in text) == guest, text
    shell = m.wait("A>", prompt="A>")
    expected = "Concurrent CP/M-816 3.1" if guest else "Concurrent CP/M-86 3.1"
    assert expected in shell, shell
    print(f"PASS XIOS and shell banners: {expected}", flush=True)


def launcher(m, cpu, pcmode):
    command = "b:run80" if pcmode else "run80"
    for line, message in ((command, "Usage: RUN80"), (command + " b:c.cmd", "Usage: RUN80"),
                          (command + " b:?.com", "Usage: RUN80"),
                          (command + " b:missing", "program not found")):
        m.command(line)
        screen = m.wait(message, prompt="A>")
        assert message in screen.rsplit("A>" + line + "\n", 1)[-1], screen
    m.command(command + " b:args a:one.txt b:two.bin")
    if cpu == "8088":
        m.wait("require a NEC V20 or V30", prompt="A>")
        return
    m.wait("BASE PAGE OK", prompt="A>")
    m.command(command + " b:biosio")
    m.wait("BIOS INPUT READY")
    m.send("key k")
    result = m.wait("X BIOS OK", prompt="A>").rsplit("BIOS INPUT READY", 1)[-1]
    assert result.startswith("\nX BIOS OK"), result  # raw CONIN has no echo
    m.command("b:longtail")
    m.wait("LONG TAIL OK", prompt="A>")
    m.command(command + " b:empty.com")
    m.wait("Empty or oversized", prompt="A>")
    if pcmode:
        m.command(command + " b:a.com")
        m.wait("A ENTERED")
        m.send("key +Ctrl +Alt 2 -Alt -Ctrl")
        m.wait("A>", prompt="A>")
        m.command("b:dosvec")
        m.wait("VECTORS RESERVED", prompt="A>")
        m.command("b:dosok.com")
        m.wait("DOS COM OK", prompt="A>")
        m.command(command + " b:b")
        m.wait("B ENTERED")
        m.send("key b")
        m.wait("B RESUMED", prompt="A>")
        m.send("key +Ctrl +Alt 1 -Alt -Ctrl")
        m.wait("A ENTERED")
        m.send("key a")
        m.wait("A RESUMED", prompt="A>")
        # Exercise preemption while executing 8080 instructions between BDOS calls.
        m.command(command + " b:hwspin")
        m.wait("SPIN RUNNING")
        m.send("key +Ctrl +Alt 2 -Alt -Ctrl")
        m.wait("B RESUMED", prompt="A>")
        m.command("b:dosok")
        m.wait("A>b:dosok\nDOS COM OK", prompt="A>")
        m.send("key +Ctrl +Alt 1 -Alt -Ctrl")
        assert "SPIN PASSED" not in m.wait("SPIN RUNNING")
        m.wait("SPIN PASSED", prompt="A>")
        # Keep the first guest alive across the failed launch and retry.
        m.command(command + " b:c.com")
        m.wait("C ENTERED")
        m.send("key +Ctrl +Alt 2 -Alt -Ctrl")
        m.wait("DOS COM OK", prompt="A>")
        hold_memory(m)
        m.command(command + " b:args a:one.txt b:two.bin")
        # A shell failure to load RUN80 would say "Command error: ...".
        m.wait("\nNot enough memory\n", prompt="A>")
        release_memory(m, "A>")
        m.command(command + " b:args a:one.txt b:two.bin")
        m.wait("BASE PAGE OK", prompt="A>")
        m.send("key +Ctrl +Alt 1 -Alt -Ctrl")
        m.wait("C ENTERED")
        m.send("key c")
        m.wait("C RESUMED", prompt="A>")


def check_chain_uda(m, pcmode, npx):
    # Inspect the suspended VM on each side of the production CHAIN handoff.
    # Both extended UDA formats end with padding untouched by the dispatcher.
    def word(seg, off):
        return int.from_bytes(m.memory(f"{seg:x}:{off:x}", 2, advance=False), "little")

    def symbol(module, name):
        symbols = (ROOT / f"kernel/con/{module}.sym").read_text()
        return int(re.search(rf"\b([0-9A-F]{{4}}) {name}\b", symbols).group(1), 16)

    sup = word(0, 0xe0 * 4 + 2)
    sd = word(sup, 6)
    rtm = word(sd, 0x0a)
    module = "sup" if pcmode else "supnat"
    m.command("b:chn87")
    m.send(f"gb {sup:x}:{symbol(module, 'CLOADENT'):x}")
    pd = word(sd, 0x68)
    old = word(sd, pd + 0x10)
    if npx:
        assert word(sd, pd + 6) & 0x8000, "hardware 8087 path was not selected"
        size = 352
    else:
        assert word(sd, pd + 0x26) & 2, "8087 emulator path was not selected"
        size = 320
    m.send(f"e {old:x}:{size-2:x} 5a a5")
    m.send(f"gb {sup:x}:{symbol(module, 'GCIFO'):x}")
    new = word(sd, pd + 0x10)
    assert word(sd, 0x68) == pd and new != old, "did not observe the caller's CHAIN handoff"
    start = sd * 16 + symbol(module, "INITTOS")
    end = sd * 16 + symbol(module, "DSPTCHTOS")
    assert new * 16 + size <= start or new * 16 >= end, "CHAIN UDA overlaps dispatcher stack"
    assert word(new, size - 2) == 0xa55a, "caller extension lost during CHAIN"
    # RTM reaches DCONT1 after saving the outgoing process's context.
    saved = symbol("rtm", "DCONT1")
    for _ in range(64):
        m.send(f"gb {rtm:x}:{saved:x}")
        if word(sd, 0x68) == pd:
            break
    else:
        raise AssertionError("CHAIN caller did not switch out on its resident UDA")
    assert word(sd, pd + 0x10) == new and word(new, size - 2) == 0xa55a
    m.wait("CHAIN87 CHILD OK", prompt="A>")


def test(m, cpu, application, pcmode, npx):
    banners(m, cpu, pcmode)
    check_chain_uda(m, pcmode, npx)
    m.send("key +Ctrl +Alt 2 -Alt -Ctrl")
    m.wait("A>", prompt="A>")
    m.send("key +Ctrl +Alt 1 -Alt -Ctrl")
    m.wait("A>", prompt="A>")
    m.command("b:conowner")
    m.wait("CONSOLE BUSY REJECTED", prompt="A>")
    launcher(m, cpu, pcmode)
    if pcmode:
        m.command("b:dosvec")
        m.wait("VECTORS AVAILABLE", prompt="A>")
        m.command("a:setdef")
        m.wait("CMD, DOS", prompt="A>")
        m.command("b:dosok.com")
        m.wait("DOS COM OK", prompt="A>")
        return
    m.command("b:")
    m.wait("B>", prompt=True)
    m.command("chnfail")
    m.wait("CHAIN CALLER INTACT", prompt=True)
    m.command("a.com")
    if cpu == "8088":
        m.wait("require a NEC V20 or V30", prompt=True)
        m.command("a:setdef [order=(cmd,com)]")
        m.wait("CMD, COM", prompt=True)
        m.command("b")
        result = m.wait("Command = b\n", prompt=True).rsplit("B>b\n", 1)[-1]
        assert "CP/M-80 programs require a NEC V20 or V30" in result, result
        # Both C.CMD (DATE) and C.COM exist. CMD wins on the same drive.
        m.command("c")
        result = m.wait("B>c", prompt=True).rsplit("B>c", 1)[-1]
        assert re.search(r"\d+/\d+/\d+.*\d+:\d+", result), result
        return
    m.wait("A ENTERED")
    memory_recovery(m)
    m.command("a.com")
    m.wait("B>a.com\nA ENTERED")
    switch_console(m, 1)
    m.command("b.com")
    m.wait("B ENTERED")
    m.send("key b")
    m.wait("B RESUMED", prompt=True)
    m.command("abort a 0")
    m.wait("B>abort a 0", prompt=True)
    switch_console(m, 0)
    m.wait("A ENTERED", prompt=True)
    m.command("a:setdef [order=(cmd,com)]")
    m.wait("CMD, COM", prompt=True)
    m.command("c")
    text = m.wait("B>c", prompt=True)
    if not re.search(r"\d+/\d+/\d+.*\d+:\d+", text.rsplit("B>c", 1)[-1]):
        raise AssertionError(text)
    m.command("b")
    m.wait("B ENTERED")
    m.send("key b")
    m.wait("B RESUMED", prompt=True)
    m.command("empty.com")
    m.wait("Empty or oversized", prompt=True)
    m.command("large.com")
    assert "Empty or oversized" in m.wait("Command = large.com", prompt=True).rsplit("B>large.com", 1)[1]
    m.command("hwspin.com")
    m.wait("SPIN RUNNING")
    switch_console(m, 1)
    m.command("c.com")
    m.wait("C ENTERED")
    m.send("key c")
    m.wait("C RESUMED", prompt=True)
    switch_console(m, 0)
    if "SPIN PASSED" in m.wait("SPIN RUNNING"):
        raise AssertionError("Guest finished before the overlap test")
    m.wait("SPIN PASSED", prompt=True)
    for user in (0, 1):
        if user:
            switch_console(m, 1)
            m.command("user 1")
            m.wait("1B>", prompt=True)
        m.command("fileio.com")
        m.wait("RECORD READY")
    for user in (1, 0):
        if not user:
            switch_console(m, 0)
        m.send("key x")
        m.wait("RECORD CLOSED", prompt=True)
    native_user0_launch(m)
    if application:
        m.command("vtl2.com")
        m.wait("OK")
        m.command("?=6*7")
        m.wait("42")
    m.send("q")
    m.process.wait(timeout=10)
    work = m.dump.parent
    run(work, "python3", ROOT / "tools/pack_floppy_order.py", "untwist", "ccpmtools.img", "result")
    for user in (0, 1, 2):
        run(work, "cpmcp", "-f", "ccpm86-320", "result", f"{user}:output.dat", "readback")
        assert (work / "readback").read_bytes() == bytes((n + user * 43) % 256 for n in range(128))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pce", default="pce-ibmpc")
    parser.add_argument("--cpu", choices=("v20", "v30", "8088"), default="v20")
    parser.add_argument("--vtl2", type=Path)
    parser.add_argument("--pcmode", action="store_true", help="check the PC-MODE banners and DOS COM loader")
    parser.add_argument("--npx", action="store_true", help="exercise the hardware UDA with a PCE 8087")
    parser.add_argument("--hardware-media", action="store_true",
                        help="save fresh A: and B: images under tests/work/816-hardware/production after a NEC run")
    args = parser.parse_args()
    if args.hardware_media and (args.cpu == "8088" or args.pcmode):
        parser.error("--hardware-media requires a V20 or V30 run")
    WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        work = Path(tmp)
        prepare(work, args.vtl2.resolve() if args.vtl2 else None, args.pcmode)
        if args.hardware_media:
            shutil.copyfile(work / "ccpmtools.img", work / "816tests.img")
        write_config(work, args.cpu)
        if args.npx:
            with (work / "test.cfg").open("a") as cfg:
                cfg.write('\nnpx { model = "8087" }\n')
        with subprocess.Popen([args.pce, "-c", "test.cfg", "-t", "null", "-g", "vga"],
                              cwd=work, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, text=True,
                              env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")) as proc:
            try:
                m = Monitor(proc, work)
                test(m, args.cpu, args.vtl2, args.pcmode, args.npx)
            finally:
                proc.kill()
        if args.hardware_media:
            output = ROOT / "tests/work/816-hardware/production"
            output.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(work / "ccpm86.img", output / "ccpmnative.img")
            shutil.copyfile(work / "816tests.img", output / "816tests.img")
            print(f"Hardware media: {output}")
    print(f"PASS {'PC-MODE' if args.pcmode else 'native TMP'} production image on {args.cpu}")


if __name__ == "__main__":
    main()
