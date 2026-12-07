"""Boot the diagnostic native CCP/M kernel and run two 8080 .COM files."""
import argparse
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MEDIA = ROOT / "media"


def run(directory, *args, **kwargs):
    result = subprocess.run(args, cwd=directory, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{args}: {result.stdout.decode(errors='replace')}")


def replace_once(directory, name, old, new):
    path = directory / name
    data = path.read_bytes()
    if data.count(old) != 1:
        raise ValueError(f"{name}: expected exactly one hook for {old!r}")
    path.write_bytes(data.replace(old, new))


def assemble(directory, module, *options):
    run(directory, "cpm86_asm86", module + ".a86")
    # ASM86 can emit an intermediate object even on assembly errors.
    listing = (directory / (module + ".lst")).read_bytes().lower()
    if not re.search(rb"end of assembly\.  number of errors:\s+0\.", listing):
        raise RuntimeError(f"{module}: ASM86 failed")
    run(directory, "cpm86_gencmd", module, *options)


def build(directory, cleanup_probe, file_probe):
    for source in (ROOT / "kernel/con").iterdir():
        if source.suffix in {".def", ".fmt", ".lib", ".dat", ".rtm", ".sup", ".cod", ".bdo"} or source.name in {"rtm.a86", "sup.a86"}:
            shutil.copy(source, directory)
    for source in (ROOT / "kernel/sysgen/native").iterdir():
        if source.suffix in {".con", ".rsp"}:
            shutil.copy(source, directory)
    # This diagnostic supplies its own entry, interrupt gates and abort frame.
    for module in ("sup.a86", "rtm.a86"):
        replace_once(directory, module, b"guest816 equ 1", b"guest816 equ 0")
    shutil.copy(HERE / "gate.sup", directory)
    # XIOS initializes the interrupt table during boot. The supervisor owns
    # final vector installation immediately after control returns from XIOS.
    shutil.copy(HERE / "abort.sup", directory)
    mode = b"1" if cleanup_probe else b"0"
    files = b"1" if file_probe else b"0"
    replace_once(directory, "sup.a86", b"include patch.cod",
                 b"abtprobe equ " + mode + b"\r\nfileprobe equ " + files + b"\r\n\tinclude gate.sup\r\n" +
                 (b"\tinclude abort.sup\r\n" if cleanup_probe else b"") + b"\tinclude patch.cod")
    replace_once(directory, "init.sup", b"nxio:\r\n", b"nxio:\r\n\tcall gate_init\r\n")
    replace_once(directory, "proc.rtm", b"4[di],0200h", b"4[di],8200h")
    if cleanup_probe:
        replace_once(directory, "abort.rtm", b"xor ax,ax\t\t; on exit from dispatcher",
                     b"mov ax,8000h\t\t; diagnostic native abort frame")
        replace_once(directory, "abort.rtm", b"mov sp,ulen", b"mov sp,ulen\r\n\tint 084h")
    for module in ("rtm", "sup"):
        assemble(directory, module)
        (directory / (module + ".cmd")).replace(directory / (module + ".con"))
    with (ROOT / "kernel/sysgen/genccpm-native.in").open("rb") as answers:
        run(directory, "emu2", ROOT / "commands/genccpm/genccpm.cmd", stdin=answers, timeout=30)
    shutil.copy(HERE / "run80.a86", directory)
    assemble(directory, "run80", "extra[m1000]")


def make_guest(tag):
    # LXI D,message / MVI C,9 / CALL 5. Keep all labels segment-relative.
    code = bytearray()
    strings = []

    def say(message):
        strings.append((len(code) + 1, (tag + " " + message + "\r\n$").encode()))
        code.extend(bytes.fromhex("11 00 00 0e 09 cd 05 00"))

    say("ENTERED")
    code.extend(bytes.fromhex("0e 01 cd 05 00"))  # BDOS 1 blocks on this console
    code.extend((0xfe, ord(tag.lower()), 0xc2, 0, 0))  # CPI / JNZ wrong_key
    branch = len(code) - 2
    say("RESUMED")
    code.extend(bytes.fromhex("c3 00 00"))
    code[branch:branch + 2] = (0x100 + len(code)).to_bytes(2, "little")
    say("WRONG KEY")
    code.extend(bytes.fromhex("c3 00 00"))
    for offset, string in strings:
        code[offset:offset + 2] = (0x100 + len(code)).to_bytes(2, "little")
        code.extend(string)
    return code


def spinning_guest():
    # The monitor releases the loop by writing the byte at E002h. The loop
    # publishes an incrementing word without making any system calls.
    code = bytearray()

    def address():
        return (0x100 + len(code)).to_bytes(2, "little")

    def say(text):
        start = 0x100 + len(code)
        string = (text + "\r\n$").encode()
        code.extend(b"\x11" + (start + 11).to_bytes(2, "little"))
        code.extend(bytes.fromhex("0e 09 cd 05 00 c3"))
        code.extend((start + 11 + len(string)).to_bytes(2, "little") + string)

    say("SPIN ENTERED")
    code.extend(bytes.fromhex("01 35 71 11 46 82 d5 21 00 00"))
    loop = address()
    code.extend(bytes.fromhex("23 22 00 e0 3a 02 e0 b7 ca") + loop)
    checks = []
    # Check BC, DE, the stack (POP HL), and the counter (reloaded from RAM).
    for test in ("7a fe 82", "7b fe 46", "78 fe 71", "79 fe 35",
                 "3a 00 e0 bd", "3a 01 e0 bc", "e1 7c fe 82", "7d fe 46"):
        code.extend(bytes.fromhex(test))
        code.append(0xc2)
        checks.append(len(code))
        code.extend(b"\0\0")
    say("SPIN RESUMED")
    code.extend(bytes.fromhex("c3 00 00"))
    for pos in checks:
        code[pos:pos + 2] = address()
    say("SPIN CORRUPT")
    code.extend(bytes.fromhex("c3 00 00"))
    return code


def media(directory, cpu, file_probe):
    shutil.copy(MEDIA / "diskdefs", directory)
    twist = ROOT / "tools/cpm86twist.py"
    for image, output, files in [
        ("ccpmnative.img", "ccpm86.img", ["ccpm.sys"]),
        ("ccpmtools.img", "ccpmtools.img", ["run80.cmd", "a.com", "b.com", "c.com", "d.com", "spin.com"]),
    ]:
        logical = directory / "logical"
        run(directory, "python3", twist, "untwist", MEDIA / image, logical)
        # Only the probe payload belongs on this disposable data disk.
        if output == "ccpmtools.img":
            run(directory, "cpmrm", "-f", "ccpm86-320", logical, "0:*")
        for name in files:
            if name == "ccpm.sys":
                run(directory, "cpmrm", "-f", "ccpm86-320", logical, "0:" + name)
            run(directory, "cpmcp", "-f", "ccpm86-320", logical, name, "0:" + name)
        if file_probe and output == "ccpmtools.img":
            for user in (0, 1):
                payload = bytes((n + 43 * user) % 256 for n in range(128))
                (directory / "input.dat").write_bytes(payload)
                names = ["fileio.com", "input.dat"]
                if user:
                    names.append("run80.cmd")
                for name in names:
                    run(directory, "cpmcp", "-f", "ccpm86-320", logical, name, f"{user}:{name}")
        run(directory, "python3", twist, "twist", logical, output)
        logical.unlink()
    write_config(directory, cpu)


def write_config(directory, cpu, speed=None):
    config = (MEDIA / "ccpm86.cfg").read_text()
    config = config.replace('"rom"', f'"{MEDIA / "rom"}"')
    config, matched = re.subn(r'(\bcpu\s*\{\s*model\s*=\s*)"[^"]+"', rf'\g<1>"{cpu}"', config)
    if matched != 1:
        raise ValueError("Expected one CPU model in the PCE configuration")
    if speed is not None:
        config, matched = re.subn(r'(\bcpu\s*\{[^}]*?\bspeed\s*=\s*)\d+', rf'\g<1>{speed}', config)
        if matched != 1:
            raise ValueError("Expected one CPU speed in the PCE configuration")
    (directory / "test.cfg").write_text(config.replace("sdl:lowpass=5000", "null"))


class Monitor:
    def __init__(self, process, directory):
        self.process = process
        self.dump = directory / "screen"

    def send(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def memory(self, address, count, advance=True):
        self.dump.unlink(missing_ok=True)
        if advance:
            self.send("c 300000")
        self.send(f'save "screen" bin {address} {count:x}')
        deadline = time.monotonic() + 10
        while not self.dump.exists() or self.dump.stat().st_size != count:
            if self.process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("PCE did not deliver the memory dump")
            time.sleep(.01)
        return self.dump.read_bytes()

    def screen(self):
        data = self.memory("b800:0", 4000)
        return "\n".join(data[i:i+160:2].decode("cp437").rstrip() for i in range(0, 4000, 160))

    def wait(self, marker, prompt=False, polls=80):
        suffix = "B>" if prompt is True else prompt
        for _ in range(polls):
            screen = self.screen()
            body = screen.splitlines()[:-1]  # exclude status bar
            if marker in screen and (not suffix or "\n".join(body).rstrip().endswith(suffix)):
                print(marker, flush=True)
                return screen
        raise AssertionError(f"Missing {marker!r}\n{screen}")

    def command(self, command):
        keys = {" ": "Space", ":": "+Shift Semicolon -Shift", ".": "Period", "[": "LeftBracket", "]": "RightBracket",
                ",": "Comma", "=": "Equal", "(": "+Shift 9 -Shift", ")": "+Shift 0 -Shift",
                "*": "+Shift 8 -Shift", "?": "+Shift Slash -Shift"}
        for char in command:
            self.send("key " + keys.get(char, char) + "\nc 18000")
        self.send("key Return")


def scenario(monitor):
    def select(index):
        monitor.send(f"key +Ctrl +Alt {index} -Alt -Ctrl")
        monitor.wait(f"Console={index - 1} ")

    def launch(tag, first_visit):
        if first_visit:
            monitor.wait("A>")
            monitor.command("b:")
        monitor.wait("B>", prompt=True)
        monitor.command(f"run80 {tag.lower()}.com")
        monitor.wait(tag + " ENTERED")

    def finish(tag):
        monitor.send("key " + tag.lower())
        monitor.wait(tag + " RESUMED")
        monitor.wait("RUN80 returned", prompt=True)

    for index, (first, second) in enumerate([("A", "B"), ("C", "D")]):
        launch(first, first_visit=index == 0)
        select(2)
        launch(second, first_visit=index == 0)
        if index == 0:
            finish(second)
            select(1)
            monitor.wait(first + " ENTERED")
            finish(first)
        else:
            select(1)
            monitor.wait(first + " ENTERED")
            finish(first)
            select(2)
            monitor.wait(second + " ENTERED")
            finish(second)


def switch_console(monitor, number):
    monitor.send(f"key +Ctrl +Alt {number + 1} -Alt -Ctrl")
    monitor.wait(f"Console={number} ")


def preemption(monitor):
    monitor.wait("A>")
    monitor.command("b:")
    monitor.wait("B>", prompt=True)
    monitor.command("run80 spin.com")
    monitor.wait("SPIN ENTERED")
    vector = monitor.memory("0:200", 4)
    segment = int.from_bytes(vector[2:], "little")
    assert vector[:2] == bytes.fromhex("00 ff") and segment
    counter = f"{segment:x}:e000"
    before = monitor.memory(counter, 2)
    switch_console(monitor, 1)
    monitor.wait("A>")
    monitor.command("b:")
    monitor.wait("B>", prompt=True)
    monitor.command("a:date")
    text = monitor.wait("B>a:date", prompt=True).split("B>a:date")[-1]
    if not re.search(r"\d+/\d+/\d+.*\d+:\d+", text):
        raise AssertionError(f"DATE did not return a date and time: {text}")
    monitor.command("run80 b.com")
    monitor.wait("B ENTERED")
    monitor.send("key b")
    monitor.wait("B RESUMED")
    monitor.wait("RUN80 returned", prompt=True)
    after = monitor.memory(counter, 2)
    assert before != after, "CPU-bound guest did not advance"
    switch_console(monitor, 0)
    monitor.send(f"e {segment:x}:e002 01")
    monitor.wait("SPIN RESUMED")
    monitor.wait("RUN80 returned", prompt=True)


def tpa_is_free(monitor, supervisor, tpa):
    # GENCCPM places SYSDAT at SUP:0006. Resolve allocator symbols from the
    # diagnostic assembly. Inspect the free list with the emulator stopped.
    symbols = (monitor.dump.parent / "sup.sym").read_bytes()
    def symbol(name):
        return int(re.search(rb"([0-9A-F]+) " + name + rb"\b", symbols).group(1), 16)

    sysdat = int.from_bytes(monitor.memory(f"{supervisor:x}:6", 2, False), "little")
    link = int.from_bytes(monitor.memory(f"{sysdat:x}:{symbol(b'MFL'):x}", 2, False), "little")
    seen = set()
    ranges = []
    while link:
        if link in seen:
            raise AssertionError("cycle in memory free list")
        seen.add(link)
        desc = monitor.memory(f"{sysdat:x}:{link:x}", 6, False)
        link = int.from_bytes(desc[:2], "little")
        start = int.from_bytes(desc[2:4], "little")
        ranges.append((start, start + int.from_bytes(desc[4:], "little")))
    covered = tpa
    for start, end in sorted(ranges):
        if start <= covered < end:
            covered = end
    return covered >= tpa + 0x1000


def forced_abort(monitor, pair=False, victim=0):
    monitor.wait("A>")
    monitor.command("b:")
    monitor.wait("B>", prompt=True)
    monitor.command("run80 a.com")
    monitor.wait("A ENTERED")
    vector = monitor.memory("0:20c", 4)
    entry = int.from_bytes(vector[:2], "little")
    segment = int.from_bytes(vector[2:], "little")
    tpa = int.from_bytes(monitor.memory("0:202", 2), "little")
    assert not tpa_is_free(monitor, segment, tpa)
    state = f"{segment:x}:{entry - 5:x}"  # live_guests + gate signature
    assert monitor.memory(state, 5) == b"\x01R80G"
    switch_console(monitor, 1)
    monitor.wait("A>")
    if pair:
        monitor.command("b:")
        monitor.wait("B>", prompt=True)
        monitor.command("run80 b.com")
        monitor.wait("B ENTERED")
        switch_console(monitor, 2)
        monitor.wait("A>")
    monitor.command(f"abort run80 {victim}")
    for _ in range(60):
        status = monitor.memory(state, 5)
        if status[0] == int(pair):
            break
    screen = monitor.screen()
    if "Abort Failed" in screen:
        raise AssertionError(screen)
    if status != bytes([int(pair)]) + b"R80G":
        raise AssertionError(f"After ABORT, live_guests={status[0]}\n{screen}")
    switch_console(monitor, victim)
    monitor.wait("B>", prompt=True)
    if victim == 0:
        assert tpa_is_free(monitor, segment, tpa), "aborted guest TPA is still allocated"
    if pair:
        survivor = "A" if victim else "B"
        switch_console(monitor, 1 - victim)
        monitor.wait(survivor + " ENTERED")
        monitor.send("key " + survivor.lower())
        monitor.wait(survivor + " RESUMED")
        monitor.wait("RUN80 returned", prompt=True)
        if monitor.memory(state, 5) != b"\0R80G":
            raise AssertionError("Surviving guest failed to close the session")
        switch_console(monitor, victim)
    monitor.command("run80 c.com")
    monitor.wait("C ENTERED")
    monitor.send("key c")
    monitor.wait("C RESUMED")
    monitor.wait("RUN80 returned", prompt=True)


def file_io(monitor):
    for user in (0, 1):
        if user:
            switch_console(monitor, 1)
        monitor.wait("A>")
        monitor.command("b:")
        monitor.wait("B>", prompt=True)
        if user:
            monitor.command("user 1")
            monitor.wait("1B>", prompt=True)
        monitor.command("run80 fileio.com")
        monitor.wait("RECORD READY")
    for user in (1, 0):
        if not user:
            switch_console(monitor, 0)
        monitor.send("key x")
        monitor.wait("RECORD CLOSED")
        monitor.wait("RUN80 returned", prompt=True)
    monitor.send("q")
    monitor.process.wait(timeout=10)
    directory = monitor.dump.parent
    run(directory, "python3", ROOT / "tools/cpm86twist.py", "untwist", "ccpmtools.img", "result.img")
    for user in (0, 1):
        result = directory / f"result{user}.dat"
        run(directory, "cpmcp", "-f", "ccpm86-320", "result.img", f"{user}:output.dat", result)
        assert result.read_bytes() == bytes((n + 43 * user) % 256 for n in range(128))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pce", default="pce-ibmpc")
    parser.add_argument("--cpu", choices=("v20", "v30"), default="v20")
    parser.add_argument("--case", choices=("normal", "preempt", "abort", "cleanup", "survivor", "survivor2", "file"), default="normal")
    args = parser.parse_args()
    scratch = ROOT / "local"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch, prefix="run80-") as work:
        directory = Path(work)
        file_probe = args.case == "file"
        build(directory, args.case in ("cleanup", "survivor", "survivor2"), file_probe)
        if file_probe:
            source = (HERE / "fileio.asm").read_text().replace("\n", "\r\n")
            (directory / "fileio.asm").write_bytes(source.encode("ascii") + b"\x1a")
            run(directory, "cpm_asm80", "fileio")
            run(directory, "hexcom", "fileio.hex")
            if b"RECORD READY" not in (directory / "fileio.com").read_bytes():
                raise RuntimeError("ASM80/HEXCOM did not produce the file probe")
        for tag in "ABCD":
            (directory / (tag.lower() + ".com")).write_bytes(make_guest(tag))
        (directory / "spin.com").write_bytes(spinning_guest())
        media(directory, args.cpu, file_probe)
        with subprocess.Popen([args.pce, "-c", "test.cfg", "-t", "null", "-g", "vga"],
                              cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, text=True,
                              env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")) as process:
            try:
                checks = {"normal": scenario, "file": file_io, "preempt": preemption, "abort": forced_abort,
                          "cleanup": forced_abort, "survivor": lambda m: forced_abort(m, pair=True),
                          "survivor2": lambda m: forced_abort(m, pair=True, victim=1)}
                checks[args.case](Monitor(process, directory))
            finally:
                process.kill()
    print(f"PASS: {args.cpu} native CCP/M, {args.case}")


if __name__ == "__main__":
    main()
