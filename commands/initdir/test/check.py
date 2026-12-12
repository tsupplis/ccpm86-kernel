#!/usr/bin/env python3
"""Exercise a supplied CMD on disposable 320 KiB CCP/M images."""
import json
import argparse
from records import protected_files
from pathlib import Path
import select
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
MEDIA = ROOT / 'media'


def run(*args):
    return subprocess.run(args, cwd=MEDIA, check=True, capture_output=True)


def twist(action, source, target):
    run('python3', str(ROOT / 'tools/pack_floppy_order.py'), action, str(source), str(target))


def check(boot_image, target_image, binary, case, result_dir):
    with tempfile.TemporaryDirectory(prefix='initdir-boot-') as td:
        folder = Path(td)
        logical, boot, target = (folder / name for name in ('logical.img', 'boot.img', 'target.img'))
        video = folder / 'video.bin'
        twist('untwist', boot_image, logical)
        run('cpmrm', '-f', 'ccpm86-320', str(logical), '0:help.hlp')
        run('cpmcp', '-f', 'ccpm86-320', str(logical), str(binary), '0:')
        twist('twist', logical, boot)
        twist('untwist', target_image, logical)
        before = bytearray(logical.read_bytes())
        for pos in range(4096, 6144, 32):
            if before[pos] == 33:
                before[pos] = 0xe5
            elif before[pos] == 32:
                before[pos + 12] &= 0x81
        if case in ('multi', 'legacy', 'legacy-open'):
            rows = protected_files(reverse=True)
            before[4096:6144] = b''.join(rows + [bytes([0xe5])+bytes(31)]*(64-len(rows)))
        elif case == 'clear':
            # Pre-existing timestamps on a disk with no XFCBs.
            for i in range(64):
                pos = 4096 + 32*i
                before[pos:pos+32] = bytes([0xe5])+bytes(31)
                if i % 4 == 3:
                    before[pos:pos+32] = bytes([33])+bytes(range(1,32))
            before[4096:4128] = bytes([0])+b'CLEAR   TXT'+bytes(20)
        elif case not in ('normal','backend','readonly'):
            # 64 slots, of which 48 can coexist with timestamps. Leave holes
            # before the last live entry so an exact-fit conversion must compact.
            for i in range(64):
                pos = 4096 + 32*i
                before[pos:pos+32] = bytes([0xe5])+bytes(31)
            count = 47 if case == 'full' else 46
            for i in range(count):
                pos = 4096 + 32*(i + i//4)
                before[pos:pos+32] = bytes([0])+f'F{i:07d}TXT'.encode()+bytes(20)
            # Password XFCB for the first file plus a password-protected label.
            x = bytes([16])+b'F0000000TXT'+bytes([0x80])+bytes(11)+bytes(range(1,9))
            if case == 'attribute':
                # Set the read-only attribute on the file, leaving its XFCB
                # name unchanged. PL/I compares all eleven bytes literally.
                before[4096+9] |= 0x80
            before[6080:6112] = x
            label = bytearray(32)
            label[:13] = bytes([32])+b'TEST       '+bytes([0x81])
            password = b'CHECK   '
            label[13] = sum(password) & 255
            label[16:24] = bytes(c ^ label[13] for c in password[::-1])
            before[6112:6144] = label
        before = bytes(before)
        logical.write_bytes(before)
        twist('twist', logical, target)

        def extents(data):
            return sorted(data[i:i + 32] for i in range(4096, 6144, 32) if data[i] < 16)

        def disk(stamped=None, name=None):
            twist('untwist', target, logical)
            data = logical.read_bytes()
            assert data[:4096] == before[:4096] and data[6144:] == before[6144:], 'non-directory data changed'
            assert extents(data) == extents(before), 'file extents changed'
            if name and result_dir:
                (result_dir / (case+'-'+name+'.img')).write_bytes(data)
            if stamped is None:
                assert data == before, 'cancellation modified disk'
            elif stamped:
                assert all(data[i] == 33 for i in range(4192, 6144, 128)), 'missing stamp entries'
            else:
                assert all(data[i] != 33 for i in range(4096, 6144, 32)), 'stamp entries remain'

        args = ['qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16',
                '-display', 'none', '-serial', 'none', '-monitor', 'none', '-qmp', 'stdio',
                '-net', 'none', '-boot', 'a', '-no-fd-bootchk', '-no-reboot']
        # Both images are temporary copies: writes must persist for validation.
        for index, path in enumerate((boot, target)):
            protection = ',readonly=on' if case == 'readonly' and index == 1 else ''
            args += ['-drive', f'file={path},format=raw,if=floppy,index={index}{protection}']
        process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, bufsize=0)

        def receive():
            assert select.select([process.stdout], [], [], 10)[0], 'QMP timeout'
            return json.loads(process.stdout.readline())

        def command(name, arguments=None):
            process.stdin.write((json.dumps({'execute': name, 'arguments': arguments or {}}) + '\n').encode())
            while True:
                reply = receive()
                if 'error' in reply:
                    raise RuntimeError(reply['error'])
                if 'return' in reply:
                    return reply['return']

        def hmp(text):
            return command('human-monitor-command', {'command-line': text})

        def screen():
            result = hmp(f'pmemsave 0xb8000 4000 "{video}"')
            assert not result, result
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
                time.sleep(.2)
            raise AssertionError(screen())

        def prompt(text):
            lines = [line.strip() for line in text.splitlines()[:24] if line.strip()]
            return bool(lines) and lines[-1] == 'A>'

        def type_command(text):
            keys = {'\n': 'ret', ':': 'shift-semicolon', ' ': 'spc', '[': 'bracket_left', ']': 'bracket_right'}
            for char in text:
                hmp('sendkey ' + keys.get(char, char) + ' 50')
                time.sleep(.12)

        def last_line(text):
            return [line.strip() for line in text.splitlines()[:24] if line.strip()][-1]

        def invoke(option=''):
            type_command(binary.stem.lower() + ' b:' + option + '\n')
            text = wait(lambda t: 'directory on drive: B' in last_line(t) and last_line(t).endswith('?'))
            lines = [' '.join(line.split()) for line in text.splitlines()[:24] if line.strip()]
            assert lines[-2:] == [
                'INITDIR WILL ACTIVATE TIME STAMPS FOR SPECIFIED DRIVE.',
                'Do you want to re-format the directory on drive: B (Y/N)?',
            ], lines[-2:]
            type_command('y\n')

        def recover():
            text = wait(lambda t: 'recover time/date' in last_line(t) and last_line(t).endswith('?'))
            lines = [' '.join(line.split()) for line in text.splitlines()[:24] if line.strip()]
            assert lines[-2:] == [
                'Directory already re-formatted.',
                'Do you want to recover time/date directory space (Y/N)?',
            ], lines[-2:]

        try:
            receive()
            command('qmp_capabilities')
            wait(prompt)
            if case == 'readonly':
                invoke()
                text = wait(prompt)
                assert 'Directory write failed.' in text and 'INITDIR TERMINATED.' in text, text
                assert 'Directory may be partially converted.' in text, text
                disk()
                print('PASS: write-protected floppy reports failure and preserves the whole image')
                return
            if case == 'backend':
                scenarios = {'p':'password overflow bell and hidden editing',
                             'u':'older BDOS and other OS families rejected before system access',
                             't':'DOS pseudo-label refused before locking',
                             'e':'media search error restores DMA and drive',
                             'x':'DOS extended DPB refused after a CP/M-like search',
                             'v':'logical write protection set during lock acquisition',
                             'q':'busy queue', 'o':'open files', 'b':'background console',
                             'm':'empty media search and direct sector I/O', 'r':'XIOS read failure',
                             'w':'track rollover, fixed DMA and write failure',
                             'l':'failed queue release skips dependent disk calls',
                             'd':'reset and drive restoration errors preserved',
                             'k':'pre-existing KEEP and NOSWITCH flags'}
                for key, description in scenarios.items():
                    type_command('backend '+key+'\n')
                    text = wait(lambda t: prompt(t) and
                                ('BACKEND PASS '+key.upper() in t or 'BACKEND FAIL' in t))
                    assert 'BACKEND PASS '+key.upper() in text, text
                    print('PASS:', description)
                disk()
                return
            if case in ('multi', 'legacy', 'legacy-open'):
                option = {'multi':'', 'legacy':' [legacy]', 'legacy-open':'[legacy'}[case]
                if option:
                    type_command(binary.stem.lower()+' [help]\n')
                    assert 'appear unprotected' in wait(prompt)
                    disk()
                invoke(option)
                wait(prompt)
                disk(True, 'enable')
                image = logical.read_bytes()
                stamps = image[4193:4223]
                # With reversed XFCBs the PL/I binary omits the first user's
                # dates. The C command preserves both independent associations.
                expected = (bytes(range(1,9)) + bytes([0x80,0])
                            + bytes(range(21,29)) + bytes([0x40,0]) + bytes(10))
                if option:
                    expected = bytes(10) + expected[10:]
                assert stamps == expected, stamps.hex()
                assert [image[i:i+32] for i in (4096,4128,4160,4224,4256)] == rows
                print('PASS:', case, 'reversed-XFCB stamps and intact file entries')
                if option:
                    # Clear once under the default policy, then under LEGACY.
                    # Both conversions must derive the fields from the XFCBs.
                    for argument in ('', option):
                        invoke(argument)
                        recover()
                        type_command('n\n')
                        wait(lambda t: 'stamps cleared' in last_line(t))
                        type_command('y\n')
                        wait(prompt)
                        disk(True, 'clear' if argument else None)
                        dates = logical.read_bytes()[4193:4202]
                        assert dates == (bytes(9) if argument else bytes(range(1,9))+bytes([0x80]))
                    print('PASS: clearing stamps honors the selected lookup policy')
                return
            if case == 'clear':
                invoke()
                recover()
                type_command('n\n')
                wait(lambda t: 'stamps cleared' in last_line(t))
                type_command('y\n')
                wait(prompt)
                disk(True, 'clear')
                expected = bytearray(before)
                for pos in range(4192, 6144, 128):
                    expected[pos+1:pos+32] = bytes(31)
                assert logical.read_bytes() == expected
                print('PASS: clear zeros timestamps and preserves every other byte')
                return
            if case != 'normal':
                def password(value):
                    wait(lambda t: 'assword' in last_line(t))
                    type_command(value+'\n')
                invoke()
                password('wrong')
                assert 'Wrong password' in wait(prompt)
                disk()
                print('PASS: incorrect password preserves entire disk')
                invoke()
                password('check')
                text = wait(prompt)
                if case == 'full':
                    assert 'Not enough room' in text
                    disk()
                    print('PASS: over-capacity directory refused without writes')
                    return
                disk(True, 'enable')
                stamped = logical.read_bytes()
                entries = [stamped[i:i+32] for i in range(4096,6144,32)]
                assert entries[0] == before[4096:4128]
                if case == 'attribute':
                    assert entries[3][1:10] == bytes(9), entries[3][1:10].hex()
                    assert x in entries and bytes(label) in entries
                    print('PASS: differing attribute bit keeps XFCB metadata out of the stamp')
                    return
                assert entries[3][1:10] == bytes(range(1,9))+bytes([0x80])
                assert x in entries and bytes(label) in entries
                print('PASS: exact fit, compaction, password and timestamp metadata')
                invoke()
                recover()
                type_command('n\n')
                wait(lambda t: 'stamps cleared' in last_line(t))
                type_command('y\n')
                password('check')
                wait(prompt)
                disk(True, 'clear')
                assert logical.read_bytes() == stamped
                print('PASS: clear preserves XFCB-derived dates and mode')
                return

            type_command(binary.stem.lower() + ' b\n')
            wait(lambda t: 'Enter Drive:' in last_line(t))
            type_command('b\n')
            wait(lambda t: 'directory on drive: B' in last_line(t))
            type_command('n\n')
            wait(prompt)
            disk()
            print('PASS: bare command-line letter prompts for the drive')
            type_command(binary.stem.lower() + '\n')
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
            disk(True, "enable")
            print('PASS: enable timestamps; file extents and non-directory bytes preserved')
            invoke()
            recover()
            type_command('y\n')
            wait(prompt)
            disk(False, "remove")
            print('PASS: remove timestamps; files preserved and locks released')
            invoke()
            wait(prompt)
            disk(True)
            print('PASS: enable again; repeated access and cleanup')
        finally:
            process.terminate()
            process.wait(timeout=5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", type=Path, default=MEDIA / "ccpm86.img")
    parser.add_argument("--target", type=Path, default=MEDIA / "ccpmtools.img")
    parser.add_argument("--binary", type=Path, default=Path(__file__).resolve().parents[1] / "initdir.cmd")
    cases = ["normal", "compact", "full", "clear", "attribute", "multi", "legacy", "legacy-open", "readonly"]
    parser.add_argument("--case", choices=cases+["all"], default="all")
    parser.add_argument("--result-dir", type=Path)
    args = parser.parse_args()
    for case in (cases if args.case == "all" else [args.case]):
        check(args.boot.resolve(), args.target.resolve(), args.binary.resolve(), case, args.result_dir)
