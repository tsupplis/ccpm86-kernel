#!/usr/bin/env python3
"""Boot INITDIR in PCE on disposable images; never modify user disks.

Run after make all. Exercises drive prompts, cancellation, timestamp creation
and removal, repeated use, file extents and bytes outside the directory.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
MEDIA = ROOT / 'media'


def run(*args):
    return subprocess.run(args, cwd=MEDIA, check=True, capture_output=True)


def twist(action, source, target):
    run('python3', str(ROOT / 'tools/pack_floppy_order.py'), action, str(source), str(target))


def check():
    with tempfile.TemporaryDirectory(prefix='initdir-boot-') as td:
        folder = Path(td)
        logical, boot, target = (folder / name for name in ('logical.img', 'ccpm86.img', 'ccpmtools.img'))
        video = folder / 'video.bin'
        twist('untwist', ROOT / 'kernel/tests/work/os.img', logical)
        run('cpmcp', '-f', 'ccpm86-320', str(logical), str(Path(__file__).resolve().parents[1] / 'initdir.cmd'), '0:')
        twist('twist', logical, boot)
        logical.write_bytes((ROOT / 'kernel/tests/work/blank.raw').read_bytes())
        run('cpmcp', '-f', 'ccpm86-320', str(logical), str(Path(__file__).resolve().parents[1] / 'initdir.cmd'), '0:SAMPLE.CMD')
        before = bytearray(logical.read_bytes())
        for pos in range(4096, 6144, 32):
            if before[pos] == 33:
                before[pos] = 0xe5
            elif before[pos] == 32:
                before[pos + 12] &= 0x81
        before = bytes(before)
        logical.write_bytes(before)
        twist('twist', logical, target)

        def extents(data):
            return sorted(data[i:i + 32] for i in range(4096, 6144, 32) if data[i] < 16)

        def disk(stamped=None):
            # Synchronize with PCE before reading the guest's modified floppy.
            send('m disk.commit 1')
            screen()
            twist('untwist', target, logical)
            data = logical.read_bytes()
            assert data[:4096] == before[:4096] and data[6144:] == before[6144:], 'non-directory data changed'
            assert extents(data) == extents(before), 'file extents changed'
            if stamped is None:
                assert data == before, 'cancellation modified disk'
            elif stamped:
                assert all(data[i] == 33 for i in range(4192, 6144, 128)), 'missing stamp entries'
            else:
                assert all(data[i] != 33 for i in range(4096, 6144, 32)), 'stamp entries remain'

        config = (MEDIA / 'ccpm86.cfg').read_text().replace('"rom"', f'"{MEDIA / "rom"}"')
        (folder / 'test.cfg').write_text(config.replace('sdl:lowpass=5000', 'null'))
        process = subprocess.Popen(
            ['pce-ibmpc', '-c', 'test.cfg', '-t', 'null', '-g', 'vga'], cwd=folder,
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            text=True, env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy'))

        def send(command):
            process.stdin.write(command + '\n')
            process.stdin.flush()

        def screen():
            video.unlink(missing_ok=True)
            send(f'c 300000\nsave "{video.name}" bin b800:0 fa0')
            deadline = time.monotonic() + 10
            while not video.exists() or video.stat().st_size != 4000:
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError('PCE failed to capture the guest screen')
                time.sleep(.01)
            data = video.read_bytes()
            return '\n'.join(''.join(chr(c) if 32 <= c < 127 else ' '
                                     for c in data[row * 160:row * 160 + 160:2])
                             for row in range(25))

        def wait(predicate):
            end = time.monotonic() + 30
            while time.monotonic() < end:
                text = screen()
                if predicate(text):
                    return text
                assert 'Interrupt from' not in text and 'Disk Error' not in text, text
            raise AssertionError(screen())

        def prompt(text):
            lines = [line.strip() for line in text.splitlines()[:24] if line.strip()]
            return bool(lines) and lines[-1] == 'A>'

        def type_command(text):
            keys = {'\n': 'Return', ':': '+Shift Semicolon -Shift', ' ': 'Space'}
            for char in text:
                send('key ' + keys.get(char, char) + '\nc 28000')

        def invoke():
            type_command('initdir b:\n')
            wait(lambda t: 'INITDIR' in t.splitlines()[-1])
            type_command('y\n')

        try:
            wait(prompt)
            type_command('initdir\n')
            text = wait(lambda t: 'Enter Drive:' in t)
            assert 'ERROR:' in text and 'Unrecognized drive.' in text, text
            type_command('b\n')
            wait(lambda t: 'Do you want to re-format the directory on drive: B' in t)
            type_command('n\n')
            wait(prompt)
            disk()
            print('PASS: drive prompt and cancellation without writes')
            invoke()
            wait(prompt)
            disk(True)
            print('PASS: enable timestamps; file extents and non-directory bytes preserved')
            invoke()
            wait(lambda t: 'Do you want to recover time/date directory space' in t)
            type_command('y\n')
            wait(prompt)
            disk(False)
            print('PASS: remove timestamps; files preserved and locks released')
            invoke()
            wait(prompt)
            disk(True)
            print('PASS: enable again; repeated access and cleanup')
        finally:
            process.kill()
            process.wait(timeout=5)


if __name__ == '__main__':
    check()
