"""Exercise the packaged TMP and PCTMP through the PCE console."""
from pathlib import Path
import struct
import subprocess
import tempfile

from pack_floppy_order import convert
from test_ccpm86_boot import MEDIA, boot
from test_exe_header import FIXTURE


def fixtures(folder):
    """Create a temporary disk with CMD names matching built-ins and DOS test files."""
    logical = folder / 'logical.img'
    logical.write_bytes(convert((Path(__file__).parent / 'work/data.img').read_bytes(), True))

    def disk(tool, *args):
        subprocess.run([tool, '-f', 'ccpm86-320', logical, *args], cwd=MEDIA, check=True)

    ver = folder / 'ver.cmd'
    disk('cpmcp', '0:ver.cmd', ver)
    disk('cpmrm', '0:*')
    for name in ('user', 'printer'):
        disk('cpmcp', ver, '0:' + name + '.cmd')

    def assemble(name, *options):
        target = folder / name
        subprocess.run(['nasm', '-f', 'bin', FIXTURE, *options, '-o', target], check=True)
        return target

    # One relocation at 28, entry at 1:0, same format as the EXE header tests.
    exe = assemble('shared.exe', '-DTARGET_BYTES=337')
    header = struct.pack('<16H', 0x5a4d, 32 + 337, 1, 1, 2, 0x200, 0xffff,
                         0, 0x1800, 0, 0, 1, 28, 0, 0, 0)
    exe.write_bytes(header + exe.read_bytes())
    disk('cpmcp', exe, '0:shared.exe')
    disk('cpmcp', exe, '1:local.exe')
    exe.write_bytes(exe.read_bytes()[:64])
    disk('cpmcp', exe, '0:short.exe')
    disk('cpmchattr', 's', '0:shared.exe', '0:short.exe')

    # The final byte must be loaded. At DOSMEM 128 the PSP limit is FEF0h,
    # leaving 507 complete records starting at 0100h.
    for records in (383, 384, 385, 507, 508):
        name = f's{records}.com'
        com = assemble(name, '-DCOM', f'-DTARGET_BYTES={records * 128}')
        disk('cpmcp', com, '0:' + name)

    image = folder / 'rsp.img'
    image.write_bytes(convert(logical.read_bytes(), False))
    return image


def exercise(monitor, pcmode):
    def rows(screen):
        return [s.rstrip() for s in screen.splitlines()[:24] if s.strip()]

    monitor.wait('Console=0', prompt='A>')
    current = 'A>'

    def command(line, expected, prompt='A>'):
        nonlocal current
        # Match the complete echo and check only the response before the new prompt.
        echo = (current + line).expandtabs(8).rstrip()
        monitor.type_command(line + '\n')
        text = monitor.wait(echo, prompt=prompt)
        output = rows(text)
        assert output[-1] == prompt, text
        _, found, response = '\n'.join(output).rpartition(echo + '\n')
        assert found and expected in response, text
        current = prompt

    # Five spaces leave the previous line's sixth byte and "user 7" in memory.
    command('echo  user 7', 'user 7')
    monitor.command('     ')
    text = monitor.wait('A>\nA>', prompt='A>')
    assert rows(text)[-2:] == ['A>', 'A>'], text
    command('user', 'User Number = 0')
    command('  echo lead', ' lead')
    print('PASS whitespace and leading blanks', flush=True)

    command('b:', '', 'B>')
    for name in ('user', 'printer'):
        command(name + '.cmd', 'CP/M BDOS Version', 'B>')
        command(name, name.capitalize() + ' Number = 0', 'B>')
    command('a:', '')
    print('PASS explicit CMD and bare built-ins', flush=True)

    command('user   07', 'User Number = 7', '7A>')
    command('user\t6 \t', 'User Number = 6', '6A>')
    for n in (9, 10, 15):
        command(f'user {n}', f'User Number = {n}', f'{n}A>')
    for bad in ('16', '100', '10x', '1 0', '1.5', 'a:7', '7.', '4;abc'):
        command('user ' + bad, 'Invalid User Number', '15A>')
    command('user', 'User Number = 15', '15A>')
    command('user 0', 'User Number = 0')
    print('PASS USER validation and unchanged user on rejection', flush=True)
    if not pcmode:
        return

    command('user 1', 'User Number = 1', '1A>')
    command('b:shared.exe', 'EXE H00 PASS', '1A>')
    command('b:short.exe', 'Invalid or unreadable executable file', '1A>')
    command('b:local.exe', 'EXE H00 PASS', '1A>')
    command('user', 'User Number = 1', '1A>')
    command('user 0', 'User Number = 0')
    print('PASS SYS EXE launch, rejection and caller user restoration', flush=True)

    command('dosmem 128', 'DOS Memory = 128K')
    for records in (383, 384, 385, 507):
        command(f'b:s{records}.com', 'COM H00 PASS')
    command('b:s508.com', 'Not enough memory')
    command('b:s384.com', 'COM H00 PASS')
    print('PASS COM transfer boundaries, overflow rejection and recovery', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='ccpm-rsp-') as tmp:
        second = fixtures(Path(tmp))
        for name in ('os-native.img', 'os.img'):
            print(name, flush=True)
            with boot(Path(__file__).parent / 'work' / name, second) as monitor:
                exercise(monitor, name == 'os.img')
