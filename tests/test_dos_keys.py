#!/usr/bin/env python3
"""Type real keys at a DOS program under PC-MODE and check what it reads.

Expected INT 16h words are the IBM PC/XT BIOS keyboard table: AH=scan code,
AL=ASCII, AL=0 for keys without a character. DOS functions 07h return such
a key as 00 followed by the scan code. Function keys expand only for native
programs, so the shell and the other consoles keep their programmed keys.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from pack_floppy_order import convert
from test_ccpm86_boot import MEDIA, boot

HERE = Path(__file__).resolve().parent
KEYS = [
    ('a', 0x1e61), ('+Shift a -Shift', 0x1e41), ('1', 0x0231), ('Space', 0x3920),
    ('Esc', 0x011b), ('Return', 0x1c0d), ('Backspace', 0x0e08), ('Tab', 0x0f09),
    ('+Shift Tab -Shift', 0x0f00), ('+Ctrl s -Ctrl', 0x1f13), ('+Ctrl 2 -Ctrl', 0x0300),
    ('+Ctrl Backspace -Ctrl', 0x0e7f), ('+Ctrl Return -Ctrl', 0x1c0a),
    ('+Alt r -Alt', 0x1300), ('+Alt 1 -Alt', 0x7800),
    ('F1', 0x3b00), ('F10', 0x4400), ('+Shift F1 -Shift', 0x5400),
    ('+Ctrl F1 -Ctrl', 0x5e00), ('+Alt F1 -Alt', 0x6800),
    ('Up', 0x4800), ('Down', 0x5000), ('Left', 0x4b00), ('Right', 0x4d00),
    ('Home', 0x4700), ('End', 0x4f00), ('PageUp', 0x4900), ('PageDown', 0x5100),
    ('Insert', 0x5200), ('Delete', 0x5300),
    ('KP_Star', 0x372a), ('KP_Minus', 0x4a2d), ('KP_Plus', 0x4e2b),
    ('KP_8', 0x4800), ('NumLock', None), ('KP_8', 0x4838), ('NumLock', None),
]
BYTES = [('Up', '00 48'), ('F1', '00 3B'), ('a', '61'), ('+Alt r -Alt', '00 13')]


def data_disk(folder, data):
    """Add the probe to a private copy of the data disk."""
    probe = folder / 'keys.com'
    subprocess.run(['nasm', '-f', 'bin', HERE.parent / 'kernel/rsp3/tests/keys.asm',
                    '-o', probe], check=True)
    logical = folder / 'logical.img'
    logical.write_bytes(convert(data.read_bytes(), True))
    subprocess.run(['cpmcp', '-f', 'ccpm86-320', logical, probe, '0:'], cwd=MEDIA, check=True)
    image = folder / 'keys.img'
    image.write_bytes(convert(logical.read_bytes(), False))
    return image


def check(guest):
    key, wait_for = guest.key, guest.wait_for

    def section(text, start, end):
        return text[text.rindex(start) + len(start):text.rindex(end)].split()

    def shell_is_native():
        """Status line back, F1 expands to its programmed command, Up recalls it."""
        wait_for(lambda t: 'Console=0 ' in t and re.search(r'^A>\s*$', t, re.M))
        key('F1')
        listed = lambda t: re.search(r'A>DIR A:[\s\S]*^A>\s*$', '\n'.join(t.splitlines()[:24]), re.M)
        wait_for(listed)
        key('Up')
        wait_for(lambda t: [s for s in t.splitlines()[:24] if s.strip()][-1].rstrip() == 'A>DIR A:')
        key('+Ctrl x -Ctrl')
        guest.type_command('\n')

    def launch():
        guest.type_command('cls\n')                # no text from an earlier run may match
        wait_for(lambda t: [s.rstrip() for s in t.splitlines()[:24] if s.strip()] == ['A>'])
        guest.type_command('b:keys\n')
        wait_for(lambda t: 'K16:' in t)

    wait_for(lambda t: 'Console=0 ' in t and re.search(r'^A>\s*$', t, re.M))
    launch()
    # Another console keeps native keys while this one runs a DOS program.
    key('+Ctrl +Alt 2 -Alt -Ctrl')
    wait_for(lambda t: 'Console=1 ' in t)
    key('F1')
    wait_for(lambda t: 'DIR A:' in t)
    key('+Ctrl +Alt 1 -Alt -Ctrl')
    wait_for(lambda t: 'K16:' in t and 'Console=' not in t)

    for name, _ in KEYS:
        key(name)
    key('q')
    text, _ = wait_for(lambda t: 'K07:' in t)
    expected = [f'{word:04X}' for _, word in KEYS if word is not None] + ['1071']
    assert section(text, 'K16:', 'K07:') == expected, text
    print(f'PASS: INT 16h AH=00h/01h: {len(expected)} keys return IBM scan code and ASCII', flush=True)

    for title, following in (('K07:', 'K0B:'), ('K0B:', 'KEYS END')):
        for name, _ in BYTES:
            key(name)
        key('q')
        text, _ = wait_for(lambda t: following in t)
        assert ' '.join(section(text, title, following)) == ' '.join(b for _, b in BYTES) + ' 71', text
    print('PASS: DOS 07h, alone and after 0Bh, returns 00 and the scan code', flush=True)
    shell_is_native()
    print('PASS: after normal exit the shell and console 1 use programmed keys and line recall', flush=True)

    launch()
    key('q')
    key('q')
    wait_for(lambda t: 'K0B:' in t)
    key('+Ctrl c -Ctrl')
    shell_is_native()
    print('PASS: after a Ctrl-C exit the shell uses programmed keys and line recall', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, default=HERE / 'work/os.img')
    parser.add_argument('--data', type=Path, default=HERE / 'work/data.img')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='dos-keys-') as temporary:
        with boot(args.image, data_disk(Path(temporary), args.data)) as guest:
            check(guest)
