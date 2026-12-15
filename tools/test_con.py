"""Check SUP, MEM and CIO through the public CCP/M interfaces on both PCE images."""
from pathlib import Path
import re
import subprocess
import tempfile

from pack_floppy_order import convert
from test_ccpm86_boot import MEDIA, boot


def fixture(folder):
    for source, stem in [('concheck.a86', 't'), ('field.a86', 'field')]:
        data = Path(__file__).with_name(source).read_text()
        (folder / (stem + '.a86')).write_bytes(data.replace('\n', '\r\n').encode('ascii') + b'\x1a')
        subprocess.run(['cpm86_asm86', stem + '.a86'], cwd=folder, check=True)
        if not re.search(rb'NUMBER OF ERRORS:\s+0\.', (folder / (stem + '.lst')).read_bytes()):
            raise RuntimeError('ASM86 failed to assemble ' + source)
        subprocess.run(['cpm86_gencmd', stem], cwd=folder, check=True)
    image = folder / 'test.img'
    image.write_bytes(convert((MEDIA / 'ccpmtools.img').read_bytes(), True))
    subprocess.run(['cpmrm', '-f', 'ccpm86-320', image, '0:*'], cwd=MEDIA, check=True)
    subprocess.run(['cpmcp', '-f', 'ccpm86-320', image, folder / 't.cmd', folder / 'field.cmd', '0:'], cwd=MEDIA, check=True)
    image.write_bytes(convert(image.read_bytes(), False))
    return image


def check(name, second):
    with boot(MEDIA / name, second) as guest:
        guest.wait('Console=0', prompt='A>')

        def body(text):
            # Join rows wrapped at column 80, excluding the status line.
            return ''.join(row.rstrip() for row in text.splitlines()[:24])

        def command(line, prompt='A>'):
            guest.type_command(line + '\n')
            text, _ = guest.wait_for(lambda t: body(t).endswith(prompt))
            _, found, response = body(text)[:-len(prompt)].rpartition('>' + line)
            assert found, text
            return response

        for size in (127, 128):
            line = 'echo ' + 'x' * (size - 9) + 'abcd'
            response = command(line)
            assert response == line[4:], (name, size, response)
        print(name, 'PASS exact ECHO tails at 127 and 128 characters', flush=True)

        command('b:', 'B>')
        response = command('t ' + 'x' * 125 + 'z', 'B>')
        assert response == 'CMD TAIL PASS', (name, response)
        print(name, 'PASS full CMD tail and first data byte', flush=True)
        response = command('t', 'B>')
        assert response == 'MEM PASS', (name, response)
        print(name, 'PASS MEM active parent rejection and caller allocation/free', flush=True)

        for case in ('append', 'insert'):
            guest.type_command('field\n')
            guest.wait_for(lambda t: body(t).endswith('FIELD READY'))
            if case == 'insert':
                guest.type_command('abd')
                guest.key('Left')
                guest.key('c')
            else:
                guest.type_command('abcd')
            guest.wait_for(lambda t: body(t).endswith('FIELD ABCD'), seconds=5)
            guest.key('x')
            guest.wait_for(lambda t: body(t).endswith('NEXT XB>'))
            print(name, 'PASS Function 10 full field and next key', case, flush=True)

        # A full shell command remains editable until an explicit Return.
        prefix = ';' + 'a' * 123
        guest.type_command(prefix + 'abd')
        guest.key('Left')
        guest.key('c')
        guest.wait_for(lambda t: body(t).endswith(prefix + 'abcd'))
        guest.key('Backspace')
        guest.key('z')
        guest.wait_for(lambda t: body(t).endswith(prefix + 'abzd'))
        guest.key('Return')
        guest.wait_for(lambda t: body(t).endswith('B>'))
        print(name, 'PASS full prompt remains editable after insertion', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='ccpm-con-') as tmp:
        second = fixture(Path(tmp))
        for image in ('ccpmnative.img', 'ccpm86.img'):
            check(image, second)
