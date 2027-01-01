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

        # Ctrl-C at the prompt echoes ^C, discards the line and prompts again.
        guest.type_command(';abc')
        guest.key('+Ctrl c -Ctrl')
        guest.wait_for(lambda t: body(t).endswith('B>;abc^CB>'))
        print(name, 'PASS Ctrl-C cancels the prompt line', flush=True)

        def cells(*keys):
            """Press keys; return the cells where the cursor was then seen."""
            for key in keys:
                guest.send('key ' + key)
            seen = []
            for _ in range(200):
                guest.send('c 3000')
                cell = guest.cursor()
                if cell is not None and cell not in seen[-1:]:
                    seen.append(cell)
            return seen

        # A repaint or a move of several cells happens with the cursor off.
        # It shows where the key found it and where the key leaves it. One
        # more cell allows for a sample between the two position registers.
        line = ';' + 'a' * 99
        guest.type_command(line)
        guest.wait_for(lambda t: body(t).endswith('B>' + line))
        end = guest.cursor()
        home = end - len(line)
        for case, keys, after in (('Home', ['Home'], home), ('insert', ['x'], home + 1),
                                  ('Backspace', ['Backspace'], home), ('End', ['End'], end),
                                  ('kill', ['+Ctrl x -Ctrl'], home)):
            seen = cells(*keys)
            assert seen[-1] == after and len(seen) <= 3, (name, case, seen, after)
        guest.wait_for(lambda t: body(t).endswith('B>'))
        print(name, 'PASS hidden repaint, Home, End and kill', flush=True)


if __name__ == '__main__':
    second = Path(__file__).parent / 'work/con.img'
    for image in ('os-native.img', 'os.img'):
        check(image, second)
