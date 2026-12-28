"""Check SUP, MEM and CIO through the public CCP/M interfaces on both PCE images."""
from pathlib import Path
from test_ccpm86_boot import boot


def check(name, second):
    with boot(Path(__file__).parent / 'work' / name, second) as guest:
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
    second = Path(__file__).parent / 'work/con.img'
    for image in ('os-native.img', 'os.img'):
        check(image, second)
