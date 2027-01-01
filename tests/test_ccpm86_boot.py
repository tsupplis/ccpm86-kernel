#!/usr/bin/env python3
"""Boot the three system images in PCE and exercise the console."""
from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent / '816'))
from test_816 import MEDIA, Monitor, write_config


class Console(Monitor):
    """Drive the XT keyboard and sample VGA text and attributes together."""

    def key(self, name):
        self.send('key ' + name + '\nc 28000')

    def type_command(self, text):
        keys = {'\n': 'Return', ' ': 'Space', '.': 'Period', ':': '+Shift Semicolon -Shift',
                ',': 'Comma', '(': '+Shift 9 -Shift', ')': '+Shift 0 -Shift', '=': 'Equal',
                '*': '+Shift 8 -Shift', ';': 'Semicolon', '?': '+Shift Slash -Shift',
                '\t': 'Tab', '[': 'LeftBracket', ']': 'RightBracket'}
        for char in text:
            self.key(keys.get(char, char))

    def display(self):
        data = self.memory('b800:0', 4000)
        text = '\n'.join(''.join(chr(c) if 32 <= c < 127 else ' '
                                 for c in data[row * 160:row * 160 + 160:2])
                         for row in range(25))
        return text, data

    def cursor(self):
        """Return the hardware cursor cell, or None while it is switched off."""
        report = self.dump.with_name('pce.out')
        reports = report.read_text().count('CRT=[')
        self.send('s video')
        deadline = time.monotonic() + 10
        while True:
            found = re.findall(r'CRT=\[([0-9A-F -]+)\]', report.read_text())
            if len(found) > reports:
                break
            if time.monotonic() > deadline:
                raise RuntimeError('PCE did not report the video state')
            self.memory('b800:0', 2, advance=False)   # PCE answers in order
        crt = [int(value, 16) for value in found[-1].replace('-', ' ').split()]
        cell = crt[14] << 8 | crt[15]
        return None if crt[10] & 0x20 or cell >= 2000 else cell

    def wait_for(self, predicate, seconds=25):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            text, data = self.display()
            if predicate(text):
                return text, data
            if 'Interrupt from' in text or 'Read Error' in text:
                raise RuntimeError(text)
        raise RuntimeError('Boot/command timed out:\n' + text)


@contextmanager
def boot(first, second):
    """Boot private copies on an XT with only A: and B: installed."""
    with tempfile.TemporaryDirectory(prefix='ccpm-pce-') as tmp:
        folder = Path(tmp)
        shutil.copyfile(first, folder / 'ccpm86.img')
        shutil.copyfile(second, folder / 'ccpmtools.img')
        write_config(folder, '8088')
        cfg = folder / 'test.cfg'
        cfg.write_text(re.sub(r'floppy_disk_drives\s*=\s*\d+', 'floppy_disk_drives = 2',
                              cfg.read_text()))
        with (folder / 'pce.out').open('w') as report, \
             subprocess.Popen(['pce-ibmpc', '-c', cfg.name, '-t', 'null', '-g', 'vga'],
                              cwd=folder, stdin=subprocess.PIPE, stdout=report,
                              stderr=subprocess.DEVNULL, text=True,
                              env=dict(os.environ, TZ='UTC', SDL_AUDIODRIVER='dummy',
                                       SDL_VIDEODRIVER='dummy')) as proc:
            try:
                monitor = Console(proc, folder)
                yield monitor
                monitor.send('q')
                if proc.wait(timeout=10):
                    raise RuntimeError('PCE failed on exit')
            finally:
                proc.kill()


def check_recall(type_command, key, wait_for, shortcut):
    """Exercise single-line recall through the real keyboard, CIO and TMP."""
    def current(expected):
        # The current input is the last nonblank line above the status row.
        def matches(text):
            lines = [line.rstrip() for line in text.splitlines()[:24] if line.strip()]
            return (''.join(lines).endswith('A>' + expected)
                    or bool(expected) and bool(lines) and lines[-1].lstrip() == expected)
        return wait_for(matches)

    # No saved line yet.  Comment commands avoid launching a program.
    key('+Ctrl w -Ctrl')
    current('')
    type_command(';recallone\n')
    current('')
    key('+Ctrl w -Ctrl')
    current(';recallone')
    key('+Ctrl w -Ctrl')
    current(';recallone')
    type_command('x')
    key('+Ctrl w -Ctrl')
    current(';recallonex')
    key('Backspace')
    type_command('y\n')
    current('')

    # A new accepted line replaces the only saved line.  Blank submission
    # and abandoning an edit with ^U retain it.
    type_command('\n')
    key('+Ctrl w -Ctrl')
    current(';recalloney')
    key('+Ctrl u -Ctrl')
    key('+Ctrl w -Ctrl')
    current(';recalloney')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')

    shortcut('+Ctrl +Alt 2 -Alt -Ctrl', 1)
    key('+Ctrl w -Ctrl')
    current('')
    type_command(';otherconsole\n')
    current('')
    key('+Ctrl w -Ctrl')
    current(';otherconsole')
    key('+Ctrl x -Ctrl')
    shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
    key('+Ctrl w -Ctrl')
    current(';recalloney')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')
    # A full prompt stays editable. Return submits it and enables recall.
    full = ';' + 'a' * 127
    type_command(full + 'z')
    current(full)
    type_command('\n')
    current('')
    key('+Ctrl w -Ctrl')
    current(full)
    type_command('z')
    current(full)
    key('Backspace')
    key('Backspace')
    type_command('x')
    current(full[:-2] + 'x')
    type_command('\n')
    current('')
    key('+Ctrl w -Ctrl')
    current(full[:-2] + 'x')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')
    print('single-line recall: replacement, editing, blank/^U, console isolation and full-buffer recall passed')



def check_editor(type_command, key, wait_for, shortcut):
    """Edit real Function 10 input using control keys and native navigation."""
    def current(expected):
        expanded = ('A>' + expected).expandtabs(8)
        def matches(text):
            lines = [line.rstrip() for line in text.splitlines()[:24] if line.strip()]
            return ''.join(lines).endswith(expanded)
        return wait_for(matches)

    key('Down')
    current('')
    type_command(';abcd')
    key('+Ctrl a -Ctrl')
    key('+Ctrl a -Ctrl')
    key('Down')
    type_command('x')
    current(';abxcd')
    key('+Ctrl f -Ctrl')
    key('+Ctrl g -Ctrl')
    current(';abxc')
    key('+Ctrl b -Ctrl')
    key('+Ctrl f -Ctrl')
    type_command('z')
    current(';zabxc')
    key('+Ctrl b -Ctrl')
    key('+Ctrl b -Ctrl')
    type_command('e\n')
    current('')
    key('Up')
    current(';zabxce')
    key('Home')
    key('Up')                   # Up is exactly ^W: nonempty means End.
    type_command('f')
    current(';zabxcef')
    key('Home')
    key('Right')
    type_command('q')
    current(';qzabxcef')
    key('End')
    key('Left')
    key('Delete')
    current(';qzabxce')
    key('Backspace')
    current(';qzabxc')
    key('Home')
    key('Right')
    key('+Ctrl k -Ctrl')
    type_command('fresh')
    current(';fresh')
    key('Home')
    key('+Ctrl x -Ctrl')               # Nothing to delete to the left of Home.
    current(';fresh')
    for _ in range(3):
        key('Right')
    key('+Ctrl x -Ctrl')
    # Prefix removal must retain the suffix in the actual returned buffer.
    key('Home')
    type_command(';')
    current(';esh')
    key('End')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')

    type_command(';a\tbc')
    key('Home')
    key('Right')
    key('Right')
    type_command('z')
    current(';az\tbc')
    key('Right')               # Cross the tab as one buffer character.
    key('Backspace')
    current(';azbc')
    key('End')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')

    # Retyping and physical newlines must preserve the logical cursor.
    type_command(';abc')
    key('Left')
    key('+Ctrl r -Ctrl')
    type_command('x\n')
    current('')
    key('Up')
    current(';abxc')
    key('Left')
    key('+Ctrl e -Ctrl')
    type_command('y\n')
    current('')
    key('Up')
    current(';abxyc')
    key('End')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')

    type_command(';a')
    key('+Ctrl d -Ctrl')               # Literal ^D displays in two screen cells.
    type_command('b')
    key('Home')
    for _ in range(3):
        key('Right')
    key('Left')
    key('Delete')
    current(';ab')
    key('End')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')

    wrapped = ';' + 'a' * 77 + 'bcd'
    type_command(wrapped)
    key('Home')
    key('End')
    for _ in range(3):
        key('Left')
    type_command('x')
    current(wrapped[:-3] + 'xbcd')
    # The cursor remains inside the line across a console switch.
    shortcut('+Ctrl +Alt 2 -Alt -Ctrl', 1)
    type_command(';side')
    key('Home')
    key('End')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
    type_command('y')
    current(wrapped[:-3] + 'xybcd')
    type_command('\n')          # Return from the middle accepts the suffix.
    current('')
    key('Up')
    current(wrapped[:-3] + 'xybcd')
    key('End')
    key('+Ctrl x -Ctrl')
    type_command('\n')
    current('')
    print('line editor: insertion/deletion, controls, arrows/Home/End, Up=^W, tabs, control widths, retype, wrapping and console switching passed')



def check_shell(type_command, wait_for):
    """Check TMP help aliases and diagnostics through actual console input."""
    def prompt(text):
        lines = [line.rstrip() for line in text.splitlines()[:24] if line.strip()]
        return bool(lines) and lines[-1] == 'A>'

    type_command('?\n')
    wait_for(lambda t: 'Common commands:' in t and '? topic opens HELP' in t and prompt(t))
    type_command('? pip [nopage]\n')
    wait_for(lambda t: 'HELP>' in t and 'PIP' in t)
    type_command('\n')
    wait_for(prompt)
    type_command('? pip [nopage]'.ljust(125) + '\n')
    wait_for(lambda t: 'HELP>' in t and 'PIP' in t)
    type_command('\n')
    wait_for(prompt)
    for tail, expected in (
            ('zzqx987', 'Command not found. Use ? for help'),
            ('toolongname', 'Invalid name (max 8 characters)'),
            ('dir.toolong', 'Invalid extension (max 3 characters)'),
            ('z:dir', 'Invalid drive (use A: through P:)'),
            ('c:dir', 'Drive unavailable: C:'),
            ('c:', 'Drive unavailable: C:'),
            ('? ' + 'a' * 124, 'Help request too long')):
        type_command('cls\n')
        wait_for(lambda t: 'Command error:' not in t and prompt(t))
        type_command(tail + '\n')
        wait_for(lambda t: expected in t and prompt(t))
    type_command('b:\n')
    wait_for(lambda t: any(line.rstrip() == 'B>' for line in t.splitlines()[:24]))
    type_command('a:\n')
    wait_for(prompt)
    # A failed drive change must not redirect the next command to that drive.
    type_command('dir\n')
    wait_for(lambda t: 'CCPM' in t and 'SYS' in t and prompt(t))
    print('shell: ? quick help/topic alias, missing commands, syntax, unavailable drives and alias bounds passed')


def search_fixtures(temporary, image, second):
    """Put distinguishable commands on disposable disks to test resolution."""
    shutil.copyfile(MEDIA / "diskdefs", Path(temporary) / "diskdefs")
    def run(*args):
        subprocess.run(args, check=True, cwd=temporary, stdout=subprocess.DEVNULL)
    for letter in ('A', 'B'):
        source = Path(temporary) / ('probe' + letter.lower() + '.a86')
        source.write_text("""cseg
org 0
    mov cl,9 ! mov dx,offset message ! int 0e0h
    mov cl,25 ! int 0e0h
    mov dl,al ! add dl,'A' ! mov cl,2 ! int 0e0h
    mov cl,9 ! mov dx,offset ending ! int 0e0h
    mov cl,0 ! int 0e0h
 dseg
org 100h
message db 'PATH %s DEFAULT $'
ending db 13,10,'$'
end
""" % letter)
        run('cpm86_asm86', source.name)
        run('cpm86_gencmd', source.with_suffix('.h86').name)
    script = Path(temporary) / 'search.sub'
    script.write_bytes(b'SDPTEST\r\nSDONLY\r\n\x1a')
    profile = Path(temporary) / 'profile.sub'
    profile.write_bytes(b'A:SETDEF B:\r\nSDPTEST\r\nA:SETDEF C:,B:\r\n\x1a')
    disks = []
    for letter, original in zip(('A', 'B'), (image, second)):
        logical = Path(temporary) / (letter + '.logical')
        disk = Path(temporary) / (letter + '.img')
        run('python3', str(MEDIA.parent / 'tools/pack_floppy_order.py'),
            'untwist', str(original), str(logical))
        # Additional SUB fixtures use space only in these disposable copies.
        unused = ('ED.CMD', 'SET.CMD', 'SHOW.CMD') if letter == 'A' else ('FM.CMD',)
        for name in unused:
            run('cpmrm', '-f', 'ccpm86-320', str(logical), '0:' + name)
        probe = str(Path(temporary) / ('probe' + letter.lower() + '.cmd'))
        for name in ('SDPTEST', 'SYSFALL') + (('SDONLY',) if letter == 'B' else ()):
            run('cpmcp', '-f', 'ccpm86-320', str(logical), probe, '0:' + name + '.CMD')
        scripts = {'ONLYSUB': 'ECHO SCRIPT ' + letter + ' $1 $2'}
        if letter == 'A':
            scripts['SYSBATCH'] = 'ECHO SYSTEM SCRIPT A'
            scripts['USERTEST'] = (';user-zero record padding\r\n' * 6 + 'ECHO USER ZERO A')
            run('cpmcp', '-f', 'ccpm86-320', str(logical), probe, '0:EARLY.CMD')
            run('cpmchattr', '-f', 'ccpm86-320', str(logical), 's', '0:SUBMIT.CMD')
        else:
            scripts.update({'SDPTEST': 'ECHO WRONG SUB SHADOW',
                            'EARLY': 'ECHO EARLY SUB B',
                            'INNER': 'ECHO INNER $1',
                            'NEST': 'ECHO NEST START\r\nINNER ARG\r\nECHO NEST END',
                            'INCLUDE': '$INCLUDE B:INNER ARG\r\nECHO INCLUDE END',
                            'PIPIN': 'B:COPY.TXT=B:NEST.SUB[F]\r\nCON:=B:COPY.TXT\r\n',
                            'BADCMD': 'ECHO WRONG BAD CMD FALLBACK',
                            'SUBMIT': 'ECHO WRONG INTERPRETER RECURSION'})
        if letter == 'B':
            empty = Path(temporary) / 'empty.cmd'
            empty.write_bytes(b'')
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(empty), '0:BADCMD.CMD')
        for name, content in scripts.items():
            source = Path(temporary) / (name + '.sub')
            source.write_bytes(content.encode() + b'\r\n\x1a')
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(source), '0:' + name + '.SUB')
        if letter == 'A':
            run('cpmchattr', '-f', 'ccpm86-320', str(logical), 's',
                '0:SYSBATCH.SUB', '0:USERTEST.SUB')
            source = Path(temporary) / 'userone.sub'
            source.write_bytes(b'ECHO WRONG USER ONE\r\n\x1a')
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(source), '1:USERTEST.SUB')
        run('cpmchattr', '-f', 'ccpm86-320', str(logical), 's', '0:SYSFALL.CMD')
        if letter == 'A':
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(script), '0:SEARCH.SUB')
            run('cpmcp', '-f', 'ccpm86-320', str(logical), str(profile), '0:PROFILE.SUB')
        run('python3', str(MEDIA.parent / 'tools/pack_floppy_order.py'),
            'twist', str(logical), str(disk))
        disks.append(disk)
    return disks


def search_display_matches(text, expected):
    """Compare all displayed search entries and exact order, ignoring padding."""
    if isinstance(expected, tuple):
        if 'Drive Search Path:' not in text:
            return False
        text = text.rsplit('Drive Search Path:', 1)[1]
        field, value = expected
        if field == 'path':
            rows = re.findall(r'^[1-4](?:st|nd|rd|th) Drive +-[ ]+(Default|[A-P]:)[ ]*$',
                              text, re.M)
            fixed = re.findall(r'^([2-5])(?:nd|rd|th) Drive +-[ ]+Sys Disk \([A-P]:\)[ ]*$', text, re.M)
            return (','.join('*' if row == 'Default' else row for row in rows) == value
                    and fixed == [str(len(rows) + 1)])
        order = re.search(r'^Search Order +-[ ]+([A-Z, ]+?)[ ]*$', text, re.M)
        return bool(order) and order.group(1).replace(' ', '') == value
    return expected in text


def check_setdef(type_command, wait_for, shortcut):
    def prompt(t, drive='A'):
        lines = [line.rstrip() for line in t.splitlines()[:24] if line.strip()]
        return bool(lines) and lines[-1] == drive + '>'

    def command(tail, expected, drive='A'):
        type_command('cls\n')
        wait_for(lambda t: not search_display_matches(t, expected) and prompt(t, drive))
        type_command(tail + '\n')
        text, _ = wait_for(lambda t: search_display_matches(t, expected) and prompt(t, drive))
        assert 'BDOS Err' not in text, text
        return text

    command('setdef', ('path', '*'))
    command('setdef b:,a:', ('path', 'B:,A:'))
    command('sdptest', 'PATH B DEFAULT A')
    command('a:sdptest', 'PATH A DEFAULT A')
    command('a:setdef a:,b:', ('path', 'A:,B:'))
    command('sdptest', 'PATH A DEFAULT A')
    command('a:setdef c:,b:', ('path', 'C:,B:'))
    command('sdonly', 'PATH B DEFAULT A')
    command('sysfall', 'PATH B DEFAULT A')
    command('a:submit a:search', 'PATH B DEFAULT A')
    command('a:submit a:profile', ('path', 'C:,B:'))
    command('a:setdef', ('path', 'C:,B:'))
    command('a:setdef b:,b:,*,a:', ('path', 'B:,B:,*,A:'))
    command('sdptest', 'PATH B DEFAULT A')
    for bad in ('a:,,b:', 'a:,', 'q:', 'sys:', 'a', '*,a:,b:,c:,d:', '[order=(sub,cmd)]'):
        command('a:setdef ' + bad, 'Usage: SETDEF')
        command('a:setdef', ('path', 'B:,B:,*,A:'))
    command('a:setdef \t b: , a: \t', ('path', 'B:,A:'))
    shortcut('+Ctrl +Alt 2 -Alt -Ctrl', 1)
    command('setdef', ('path', '*'))
    command('sdptest', 'PATH A DEFAULT A')
    command('setdef a:', ('path', 'A:'))
    shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
    command('a:setdef', ('path', 'B:,A:'))
    command('a:setdef c:', ('path', 'C:'))
    command('sysfall', 'PATH A DEFAULT A')
    command('sysdisk b:', 'System disk is B:')
    text = command('a:setdef', ('path', 'C:'))
    assert 'Sys Disk (B:)' in text, text
    command('sysfall', 'PATH B DEFAULT A')
    command('sdonly', 'Command not found. Use ? for help')
    command('sysdisk a:', 'System disk is A:')
    command('a:setdef *', ('path', '*'))
    type_command('help setdef [nopage]\n')
    wait_for(lambda t: 'HELP>' in t and 'SETDEF does not allocate' in t)
    type_command('\n')
    wait_for(prompt)
    type_command('b:\n')
    wait_for(lambda t: prompt(t, 'B'))
    command('sdptest', 'PATH B DEFAULT B', 'B')
    command('a:setdef', ('path', '*'), 'B')
    type_command('a:\n')
    wait_for(prompt)
    shortcut('+Ctrl +Alt 2 -Alt -Ctrl', 1)
    command('setdef *', ('path', '*'))
    shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
    print('SETDEF: defaults, ordering, explicit drive, absent drive, duplicates, '
          'syntax atomicity, console isolation, working drive, SUBMIT/chain and fixed SYS fallback passed', flush=True)


def check_subsearch(type_command, wait_for, shortcut):
    def prompt(t):
        lines = [line.rstrip() for line in t.splitlines()[:24] if line.strip()]
        return bool(lines) and bool(re.fullmatch(r'(?:[0-9]+)?A>', lines[-1]))
    def command(tail, expected):
        type_command('cls\n')
        wait_for(lambda t: not search_display_matches(t, expected) and prompt(t))
        type_command(tail + '\n')
        text, _ = wait_for(lambda t: search_display_matches(t, expected) and prompt(t))
        assert 'WRONG' not in text, text
        return text
    command('a:setdef b:,a:', ('order', 'CMD,DOS'))
    command('onlysub', 'Command not found. Use ? for help')
    command('b:onlysub.sub first second', 'SCRIPT B FIRST SECOND')
    command('a:setdef [order=(cmd,sub)]', ('order', 'CMD,SUB'))
    command('a:setdef', ('path', 'B:,A:'))
    command('onlysub first second', 'SCRIPT B FIRST SECOND')
    command('sdptest', 'PATH B DEFAULT A')
    command('early', 'EARLY SUB B')
    command('badcmd', 'Invalid or empty CMD file')
    command('a:early.cmd', 'PATH A DEFAULT A')
    command('b:onlysub.cmd', 'Command not found. Use ? for help')
    command('onlysub.txt', 'Unsupported file type')
    command('nest', 'NEST END')
    command('include', 'INCLUDE END')
    command('a:setdef b:', ('order', 'CMD,SUB'))
    command('sysbatch', 'SYSTEM SCRIPT A')
    command('user 1', 'User Number = 1')
    command('usertest', 'USER ZERO A')
    command('user 0', 'User Number = 0')
    for invalid in ('[order=(sub)]', '[order=(sub,cmd)]', '[order=(cmd,cmd)]',
                    '[order=(cmd,sub,cmd)]', '[order=(cmd)] extra',
                    'a: [order=(sub)]', '[temporary=b:]', '[order=(cmd)'):
        command('a:setdef ' + invalid, 'Usage: SETDEF')
        text = command('a:setdef', ('order', 'CMD,SUB'))
        assert search_display_matches(text, ('path', 'B:')), text
    command('onlysub ' + 'x' * 112, 'SCRIPT B ' + 'X' * 12)
    command('onlysub ' + 'x' * 113, 'Command tail too long for SUBMIT')
    command('onlysub ' + 'x' * 119, 'Command tail too long for SUBMIT')
    shortcut('+Ctrl +Alt 2 -Alt -Ctrl', 1)
    command('a:setdef', ('order', 'CMD,DOS'))
    command('a:setdef b:,a: [order=(cmd,sub)]', ('order', 'CMD,SUB'))
    command('onlysub isolated', 'SCRIPT B ISOLATED')
    command('a:setdef [order=(cmd)]', ('order', 'CMD'))
    command('onlysub', 'Command not found. Use ? for help')
    command('a:setdef *', ('path', '*'))
    shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
    command('a:setdef', ('order', 'CMD,SUB'))
    command('sysdisk b:', 'System disk is B:')
    command('onlysub', 'SUBMIT.CMD not found')
    command('sysdisk a:', 'System disk is A:')
    command('a:setdef * [order=(cmd)]', ('order', 'CMD'))
    command('onlysub', 'Command not found. Use ? for help')
    print('SUB search: opt-in, explicit types, drive/type precedence, arguments, '
          'nested/include/chain, SYS user zero, overflow, invalid options and isolation passed', flush=True)


def check(image, second):
    with tempfile.TemporaryDirectory(prefix='ccpm-boot-') as temporary:
        disks = (search_fixtures(temporary, image, second)
                 if image.name == 'ccpm86.img' else (image, second))
        if image.name == 'ccpmtools.img':
            # The released tools disk is data-only. Give the smoke-test
            # copy a kernel and normal TOD startup before booting it.
            logical = Path(temporary) / 'tools.logical.img'
            bootable = Path(temporary) / 'tools.boot.img'
            twist = MEDIA.parent / 'tools/pack_floppy_order.py'
            subprocess.run(['python3', str(twist), 'untwist',
                            str(image), str(logical)], check=True)
            subprocess.run(['cpmrm', '-f', 'ccpm86-320', str(logical),
                            '0:asm86.cmd', '0:genccpm.cmd'], cwd=MEDIA, check=True)
            subprocess.run(['cpmcp', '-f', 'ccpm86-320', str(logical),
                            str(MEDIA.parent / 'commands/date/date.cmd'),
                            str(MEDIA.parent / 'kernel/sysgen/ccpm.sys'),
                            str(MEDIA / 'startup.0'),
                            '0:'],
                           cwd=MEDIA, check=True)
            subprocess.run(['python3', str(twist), 'twist',
                            str(logical), str(bootable)], check=True)
            disks = (bootable, second)
        # PCE takes its RTC from the host. Allow a UTC midnight during startup.
        start_date = datetime.now(timezone.utc).strftime('%m/%d/%y')
        with boot(*disks) as guest:
            key, type_command, wait_for = guest.key, guest.type_command, guest.wait_for
            text, data = wait_for(lambda t: re.search(r'^A>\s*$', t, re.M) and 'Console=0' in t)
            end_date = datetime.now(timezone.utc).strftime('%m/%d/%y')
            assert start_date in text or end_date in text, text
            assert 0x0e in data[3841:4000:2], 'status line is not bright yellow'
            def shortcut(keys, console):
                key(keys)
                wait_for(lambda t: 'Console=' + str(console) + ' ' in t)

            for digit, console in ((4, 3), (2, 1), (3, 2), (1, 0)):
                shortcut(f'+Ctrl +Alt {digit} -Alt -Ctrl', console)
            for console in (1, 2, 3, 0):
                shortcut('+Ctrl +Alt Tab -Alt -Ctrl', console)
            shortcut('+Ctrl KP_1 -Ctrl', 1)
            shortcut('+Ctrl KP_0 -Ctrl', 0)
            print(f'{image.name}: direct, round-robin and keypad console switching passed')
            if image.name == 'ccpm86.img':
                check_recall(type_command, key, wait_for, shortcut)
                check_editor(type_command, key, wait_for, shortcut)
                check_shell(type_command, wait_for)
                check_setdef(type_command, wait_for, shortcut)
                check_subsearch(type_command, wait_for, shortcut)
                # PIP polls for a keyboard interrupt on each line of the
                # first copy. The second command must still reach PIP intact.
                type_command('cls\n')
                wait_for(lambda t: 'NEST END' not in t and re.search(r'^A>\s*$', t, re.M))
                type_command('b:get [b:pipin.sub] a:pip.cmd\n')
                wait_for(lambda t: 'ECHO NEST END' in t and re.search(r'^A>\s*$', t, re.M))
                print('GET: both PIP commands completed', flush=True)
            type_command('dir\n')
            wait_for(lambda t: 'CCPM' in t and 'SYS' in t and 'PIP' in t)
            if image.name == 'ccpm86.img':
                wait_for(lambda t: re.search(r'^A>\s*$', t, re.M))
                for tail in ('sdir', 'sdir *.cmd', 'sdir [size]'):
                    type_command(tail + '\n')
                    text, _ = wait_for(lambda t: 'Files Found' in t
                                       and re.search(r'^A>\s*$', t, re.M))
                    assert 'Illegal command tail' not in text, text
                    assert 'SDIR' in text, text
                print(f'{image.name}: SDIR empty tail, wildcard and options passed')
                type_command('cls\n')
                text, _ = wait_for(lambda t: re.search(r'^A>\s*$', t, re.M) and 'Copyright' not in t and 'PCTmp0' in t)
                assert 'PCTmp0' in text, text
                type_command('sysdisk\n')
                wait_for(lambda t: 'System disk is A:' in t and re.search(r'^A>\s*$', t, re.M))
                type_command('sysdisk b:\n')
                wait_for(lambda t: 'System disk is B:' in t and re.search(r'^A>\s*$', t, re.M))
                type_command('sysdisk a:\n')
                wait_for(lambda t: 'System disk is A:' in t and re.search(r'^A>\s*$', t, re.M))
                type_command('sysdisk nonsense\n')
                wait_for(lambda t: 'Invalid drive code' in t and re.search(r'^A>\s*$', t, re.M))
                for tail, expected in (('sysdisk c:', 'Specified device does not exist'),
                                       ('sysdisk a: extra', 'Invalid drive code')):
                    type_command('cls\n')
                    wait_for(lambda t: re.search(r'^A>\s*$', t, re.M) and 'System disk is' not in t)
                    type_command(tail + '\n')
                    wait_for(lambda t: expected in t and re.search(r'^A>\s*$', t, re.M))
                shortcut('+Ctrl +Alt 2 -Alt -Ctrl', 1)
                type_command('cls\n')
                type_command('sysdisk\n')
                text, _ = wait_for(lambda t: 'System disk is A:' in t and re.search(r'^A>\s*$', t, re.M))
                assert 'PCTmp1' in text, text
                shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
                print(f'{image.name}: TMP built-in CLS and SYSDISK query, set and invalid syntax passed')

                for topic, expected in (('sysdisk examples', 'System disk is M:'),
                                        ('wmenu', 'Ctrl-Alt-1..4')):
                    type_command('help ' + topic + ' [nopage]\n')
                    wait_for(lambda t: 'HELP>' in t and expected in t)
                    type_command('\n')
                    wait_for(lambda t: re.search(r'^A>\s*$', t, re.M))
                print(f'{image.name}: restored HELP topics, including text beyond 64 KB, passed')

                type_command('b:dredix\n')
                type_command('hello\nworld')
                wait_for(lambda t: t.startswith('hello')
                         and t.splitlines()[1].startswith('world'))
                for name in ('Up', 'Home', 'Right', 'Delete', 'Backspace'):
                    key(name)
                type_command('e')
                text, _ = wait_for(lambda t: t.startswith('ello'))
                shortcut('+Ctrl +Alt Tab -Alt -Ctrl', 1)
                shortcut('+Ctrl +Alt 1 -Alt -Ctrl', 0)
                assert guest.display()[0].startswith('ello'), 'console switching changed editor text'

                key('+Alt x -Alt')
                text, _ = wait_for(lambda t: 'OK to lose changes' in t)
                assert text.startswith('ello'), 'quit prompt corrupted editor text'
                type_command('y\n')
                text, data = wait_for(lambda t: re.search(r'^A>\s*$', t, re.M))
                assert 0x0e in data[3841:4000:2], 'editor changed status line color'
                type_command('dir\n')
                wait_for(lambda t: 'CCPM' in t and 'SYS' in t and 'SYSDISK' in t)
                print(f'{image.name}: DREDIX editing, navigation, delete/backspace and exit passed')

            if image.name in ('ccpmtools.img', 'ccpmmaint.img'):
                type_command('? \t\n')
                wait_for(lambda t: 'Common commands:' in t
                         and '? topic opens HELP' in t
                         and re.search(r'^A>\s*$', t, re.M))
                print(f'{image.name}: built-in quick help without HELP.CMD passed')
            if image.name == 'ccpmtools.img':
                # This disk has no SYSDISK.CMD: exercise the TMP built-in.
                type_command('sysdisk\n')
                wait_for(lambda t: 'System disk is A:' in t and re.search(r'^A>\s*$', t, re.M))
                type_command('window view\n')
                wait_for(lambda t: 'FGColor' in t and 'BGColor' in t
                         and re.search(r'^\s*0\s+0*1\s+0*1\s+24\s+80\s', t, re.M)
                         and re.search(r'^\s*3\s+0*1\s+0*1\s+24\s+80\s', t, re.M)
                         and re.search(r'^A>\s*$', t, re.M))
                type_command('window ch n=1 prow=9,pcol=2,nrows=24,ncols=65\n')
                wait_for(lambda t: re.search(r'^A>\s*$', t, re.M)
                         and 'ncols=65' in t)
                type_command('window view\n')
                wait_for(lambda t: re.search(r'^\s*1\s+0*9\s+0*2\s+16\s+65\s', t, re.M)
                         and re.search(r'^A>\s*$', t, re.M))
                type_command('window ch n=1 pr=1,pc=1,nr=24,nc=80\n')
                wait_for(lambda t: re.search(r'^A>\s*$', t, re.M)
                         and 'nr=24,nc=80' in t)
                type_command('wmenu\n')
                wait_for(lambda t: 'Window Manager installed.' in t
                         and re.search(r'^A>\s*$', t, re.M))
                print(f'{image.name}: WINDOW VIEW and WMENU installation passed')
            print(f'{image.name}: PASS (two drives, A> prompt, RTC, yellow status, DIR)')


def check_system_tables(path):
    system = path.read_bytes()
    code_size = int.from_bytes(system[1:3], 'little') * 16
    data_size = int.from_bytes(system[10:12], 'little') * 16
    data_base = int.from_bytes(system[12:14], 'little')
    data = system[128 + code_size:128 + code_size + data_size]
    assert len(data) == data_size and len(data) >= 0x58, f'{path}: truncated system data'

    # GENCCPM appends separately segmented RSPs after the near-addressed
    # tables. RSP headers link backwards in allocation order (genc3.c).
    limit = data_size
    segment = int.from_bytes(data[0x42:0x44], 'little')
    assert segment, f'{path}: missing resident processes'
    while segment:
        start = (segment - data_base) * 16
        assert 0 < start and start + 16 <= limit, f'{path}: invalid RSP segment {segment:04X}'
        limit = start
        segment = int.from_bytes(data[start:start + 2], 'little')
    assert limit <= 65536, f'{path}: SYSDAT tables exceed one segment'
    flags = int.from_bytes(data[0x56:0x58], 'little')
    count = data[0x4a]
    assert count and flags + count * 3 <= limit, f'{path}: RTM flag table out of bounds'
    assert data[flags:flags + count * 3] == b'\xff' * (count * 3), \
        f'{path}: invalid initial RTM flags'


if __name__ == '__main__':
    for name in ('ccpm.sys', 'ccpm-native.sys'):
        check_system_tables(MEDIA.parent / 'kernel/sysgen' / name)
    check(MEDIA / 'ccpm86.img', MEDIA / 'ccpmext.img')
    check(MEDIA / 'ccpmtools.img', MEDIA / 'ccpm86.img')
    check(MEDIA / 'ccpmmaint.img', MEDIA / 'ccpm86.img')
