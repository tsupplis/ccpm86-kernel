#!/usr/bin/env python3
"""Exercise optional paging in the built commands and resident DIR in PCE.

All fixtures and disk writes are confined to temporary image copies.
"""
from pathlib import Path
import subprocess
import tempfile
import time

from test_ccpm86_boot import boot as boot_pce

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / 'media'
PAUSE = 'Press any key to continue...'


def run(*args):
    return subprocess.run(args, cwd=MEDIA, check=True, capture_output=True)


def check():
    with tempfile.TemporaryDirectory(prefix='ccpm-paging-') as td:
        folder = Path(td)
        logical, boot, target = (folder / name for name in ('logical.img', 'boot.img', 'target.img'))
        twist = str(ROOT / 'tools/pack_floppy_order.py')
        run('python3', twist, 'untwist', str(MEDIA / 'ccpm86.img'), str(logical))
        run('cpmrm', '-f', 'ccpm86-320', str(logical), '0:help.hlp')
        run('cpmcp', '-f', 'ccpm86-320', str(logical), str(ROOT / 'commands/dir/dir.cmd'), '0:')
        run('python3', twist, 'twist', str(logical), str(boot))
        run('python3', twist, 'untwist', str(MEDIA / 'ccpm86base.img'), str(logical))
        data = bytearray(logical.read_bytes())
        data[4096:6144] = b'\xe5' * 2048
        logical.write_bytes(data)
        empty = folder / 'empty'
        empty.write_bytes(b'\x1a')
        for number in range(60):
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(empty), f'0:f{number:03}.txt')
        for name, content in [
            ('long.txt', b''.join(f'page line {n:02}\r\n'.encode() for n in range(1, 51)) + b'\x1a'),
            ('short.txt', b'short file\r\nsecond line\r\n\x1a'),
            ('exact.txt', b'exact page\r\n' * 23 + b'\x1a'),
            ('wrap.txt', b'wrapped text ' * 160 + b'\r\nwrap end\r\n\x1a')]:
            source = folder / name
            source.write_bytes(content)
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(source), '0:' + name)
        run('python3', twist, 'twist', str(logical), str(target))
        with boot_pce(boot, target) as console:
            type_command = console.type_command

            def screen():
                return '\n'.join(console.display()[0].splitlines()[:24])

            def prompt(text):
                lines = [line.strip() for line in text.splitlines() if line.strip()]
                return bool(lines) and lines[-1] == 'A>'

            def paused(text):
                lines = [line.rstrip() for line in text.splitlines() if line.strip()]
                return bool(lines) and lines[-1].endswith(PAUSE)

            def wait(predicate):
                end = time.monotonic() + 25
                while time.monotonic() < end:
                    text = screen()
                    if predicate(text):
                        return text
                    assert 'Interrupt from' not in text and 'Disk Error' not in text, text
                raise AssertionError(screen())

            def pages(text, expected=None, abort=False):
                type_command(text + '\n')
                count = 0
                while True:
                    display = wait(lambda s: prompt(s) or paused(s))
                    if prompt(display):
                        break
                    count += 1
                    assert count <= 6, (text, 'too many pauses', display)
                    # No further page may appear before a key is supplied.
                    # Each screen read advances PCE before taking the sample.
                    assert screen() == display, (text, 'output did not pause')
                    console.key('+Ctrl c -Ctrl' if abort else 'Space')
                    if abort:
                        display = wait(prompt)
                        break
                if expected is not None:
                    assert count == expected, (text, count, expected, display)
                else:
                    assert count > 0, (text, 'did not page', display)
                assert 'Invalid' not in display and 'not found' not in display.lower(), (text, display)
                return display

            wait(prompt)
            # Compare the utility message with the actual resident shell PAUSE.
            type_command('pause\n')
            wait(paused)
            console.key('Space')
            wait(prompt)
            pages('type b:long.txt [page]', 2)
            pages('type b:short.txt [page]', 0)
            pages('type b:exact.txt [page]', 0)
            pages('type b:wrap.txt [page]')
            pages('type b:long.txt [page]', 1, abort=True)
            pages('type b:long.txt', 0)
            pages('type b:long.txt [p10]', 4)
            pages('type b:long.txt [p23]', 2)
            pages('type b:short.txt [p01]', 1)
            pages('type b:short.txt [p02]', 0)
            pages('type b:long.txt [p10]', 1, abort=True)
            pages('sdir b: [page]')
            pages('sdir b: [page]', 1, abort=True)
            pages('sdir b: [page nopage]', 0)
            pages('sdir b:', 0)
            pages('dir b: b: [p]')
            pages('dir b: b: [p]', 1, abort=True)
            pages('dir b: b:', 0)  # resident state must reset after abort
            pages('dir.cmd b: b: [p]')
            pages('dir.cmd b: b: [p]', 1, abort=True)
            pages('dir.cmd b: b:', 0)
            for option in ('p', 'p10', '[p]', '[p00]', '[p24]', '[p99]', '[p1]', '[paa]'):
                type_command('cls\n')
                wait(prompt)
                type_command('type b:short.txt ' + option + '\n')
                display = wait(prompt)
                assert 'Invalid option' in display, (option, display)
            print('PASS: native PAUSE text; TYPE/SDIR/DIR.RSP/DIR.CMD paging, resume, Ctrl-C, default-off and state reset; TYPE PAGE/P01..P23, short/exact/wrapped pages and rejection of old/out-of-range syntax')


if __name__ == '__main__':
    check()
