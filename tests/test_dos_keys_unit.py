#!/usr/bin/env python3
"""Run the built PCTMP DOS key readers against a scripted native keyboard.

Native BDOS 6 and the Ctrl-C unwind are stubbed; everything else is the
production PCTMP code and DATA template. Keys are IBM BIOS words: AH=scan,
AL=ASCII, and AL=0 for an extended key. DOS returns an extended key as 00
followed by its scan code. Only AL is compared with Ctrl-C/S/Q.
"""
from pathlib import Path
import re
import subprocess
import tempfile

RSP = Path(__file__).resolve().parent.parent / 'kernel/rsp3'
SYMBOLS = {n: int(v, 16) for v, n in
           re.findall(r'\b([0-9A-F]{4})\s+([A-Z][A-Z0-9]*)', (RSP / 'pctmp.sym').read_text())}
S = lambda name: SYMBOLS[name.replace('_', '').upper()]
raw = (RSP / 'pctmp.rsp').read_bytes()
assert raw[0] == 1 and raw[9] == 2, 'expected CODE then DATA groups'
CODE_LEN = int.from_bytes(raw[1:3], 'little') * 16
DATA_LEN = int.from_bytes(raw[10:12], 'little') * 16
CODE = raw[128:128 + CODE_LEN]
DATA = raw[128 + CODE_LEN:128 + CODE_LEN + DATA_LEN]

# Scratch in the DATA segment, clear of the template and the caller stack.
KEY_NEXT, OUT_NEXT, KEY_END, KEYS, OUTPUT, LINE = 0xbff0, 0xbff2, 0xbff4, 0xc000, 0xd000, 0xe000
BLOCKED, BREAK = 2, 3          # exit codes: read with no key left, Ctrl-C unwind
ROUTINES = {'status': 'dos_fn_console_status', 'raw': 'dos_fn_raw_input',
            'checked': 'dos_fn_checked_input', 'line': 'dos_fn_buffered_input',
            'cleanup': 'service_cleanup'}

BDOS = f'''cmp cl,6
 jne none
 cmp dl,0fdh
 jb output
 push si
 mov si,[{KEY_NEXT}]
 cmp si,[{KEY_END}]
 je empty
 cmp dl,0feh
 je ready
 mov ax,[si]
 add si,2
 mov [{KEY_NEXT}],si
 pop si
 mov bx,ax
 ret
ready: pop si
 mov ax,0ffh
 mov bx,ax
 ret
empty: pop si
 cmp dl,0fdh
 jne none
 mov ax,{0x4c00 + BLOCKED}
 int 21h
output: push si
 mov si,[{OUT_NEXT}]
 mov [si],dl
 inc si
 mov [{OUT_NEXT}],si
 pop si
none: xor ax,ax
 mov bx,ax
 ret
'''


def assemble(source, folder, name, origin):
    (folder / (name + '.asm')).write_text(f'bits 16\ncpu 8086\norg {origin}\n' + source)
    subprocess.run(['nasm', '-f', 'bin', name + '.asm', '-o', name + '.bin'],
                   cwd=folder, check=True, capture_output=True)
    return (folder / (name + '.bin')).read_bytes()


def run(keys, steps, *, left=0, line=None, output=None, setup='', checks='', exit_code=0):
    """steps: (routine, expected AL or None), or ('int16', AX expected from
    INT 16h AH=00h). left: unread keys at the end."""
    with tempfile.TemporaryDirectory(prefix='dos-keys-') as temp:
        folder = Path(temp)
        code = bytearray(CODE)
        for name, stub in (('loader_bdos_call', BDOS), ('select_console_data', 'cld\nret\n'),
                           ('unwind_dos_break', f'mov ax,{0x4c00 + BREAK}\nint 21h\n')):
            dest = len(code)
            code += assemble(stub, folder, 'stub', dest)
            at = S(name)
            code[at:at + 3] = b'\xe9' + ((dest - at - 3) & 65535).to_bytes(2, 'little')
        entries = {}
        for short, name in ROUTINES.items():
            entries[short] = len(code)
            code += assemble(f'call {S(name)}\nretf\n', folder, 'entry', len(code))
        (folder / 'code.bin').write_bytes(code)
        (folder / 'data.bin').write_bytes(DATA)
        body = f'''mov ax,cs
 add ax,(code-$$+100h)/16
 mov [target+2],ax
 mov ax,cs
 add ax,(data-$$+100h)/16
 mov ds,ax
 mov es,ax
 mov word [{KEY_NEXT}],{KEYS}
 mov word [{KEY_END}],{KEYS + 2 * len(keys)}
 mov word [{OUT_NEXT}],{OUTPUT}
 mov byte [{LINE}],10
'''
        for index, key in enumerate(keys):
            body += f'mov word [{KEYS + 2 * index}],{key}\n'
        body += setup
        for routine, expected in steps:
            if routine == 'int16':
                body += f'''mov word [cs:target],{S('bios_keyboard_handler')}
 mov ah,0
 pushf
 call far [cs:target]
 cmp ax,{expected}
 jne failed
'''
                continue
            # Each INT 21h entry builds its own register frame; DX is the line buffer.
            body += f'''mov word [cs:target],{entries[routine]}
 mov word [{S('bios_frame_dx')}],{LINE}
 push ds
 pop es
 call far [cs:target]
'''
            if expected is not None:
                body += f'cmp byte [{S("dos_saved_ax")}],{expected}\njne failed\n'
        body += f'cmp word [{KEY_NEXT}],{KEYS + 2 * (len(keys) - left)}\njne failed\n'
        for base, expected in ((LINE + 1, line), (OUTPUT, output)):
            for index, value in enumerate(expected or b''):
                body += f'cmp byte [{base + index}],{value}\njne failed\n'
        if output is not None:
            body += f'cmp word [{OUT_NEXT}],{OUTPUT + len(output)}\njne failed\n'
        body += checks + '''mov ax,4c00h
 int 21h
failed: mov ax,4c01h
 int 21h
target: dw 0,0
align 16,db 0
code: incbin "code.bin"
align 16,db 0
data: incbin "data.bin"
'''
        assemble(body, folder, 'case', 0x100)
        result = subprocess.run(['emu2', 'case.bin'], cwd=folder, capture_output=True, timeout=5)
        return result.returncode == exit_code


UP, F1, ALT_R, ALT_W, CTRL_2 = 0x4800, 0x3b00, 0x1300, 0x1100, 0x0300
A, B, ENTER, CTRL_C, CTRL_S, CTRL_Q = 0x1e61, 0x3062, 0x1c0d, 0x2e03, 0x1f13, 0x1011
failures = 0


def group(title, *results):
    global failures
    failed = [index for index, passed in enumerate(results) if not passed]
    failures += len(failed)
    print(f'FAIL: {title}: cases {failed}' if failed else f'PASS: {title}', flush=True)


group('ordinary and extended reads, status, Ctrl-S/Ctrl-Q pause and Ctrl-C break',
      run([], [('status', 0)]),
      run([A], [('status', 0xff), ('raw', 0x61), ('status', 0)]),
      run([UP], [('raw', 0), ('raw', 0x48)]),
      run([CTRL_C], [('status', None)], exit_code=BREAK),
      run([CTRL_S, CTRL_C], [('status', None)], exit_code=BREAK),
      run([CTRL_S, CTRL_Q], [('status', 0), ('status', 0)]))

# A status call must not drop the 00 prefix of the key it found.
group('extended key found by a status call still returns 00 then its scan code',
      run([UP], [('status', 0xff), ('raw', 0), ('raw', 0x48), ('status', 0)]),
      run([F1], [('status', 0xff), ('checked', 0), ('checked', 0x3b)]),
      run([A, UP], [('raw', 0x61), ('status', 0xff), ('status', 0xff), ('raw', 0), ('raw', 0x48)]))

# A NUL character has no scan byte. It must not mark one as pending.
group('NUL key leaves later keys intact',
      run([0, A], [('raw', 0), ('status', 0xff), ('raw', 0x61)]))

# The scan byte is data: 13h, 11h and 03h are not Ctrl-S, Ctrl-Q and Ctrl-C.
group('scan bytes 13h/11h/03h neither pause, resume nor break',
      *(run([key], [('raw', 0), ('status', 0xff), ('raw', key >> 8), ('status', 0)])
        for key in (ALT_R, ALT_W, CTRL_2)),
      run([CTRL_S, ALT_W, CTRL_2, UP, CTRL_Q], [('status', 0), ('status', 0)]))

# Buffered input keeps text only; an extended key read here is dropped whole.
# A scan byte left over from an earlier single-byte read is ordinary input.
group('buffered input ignores extended keys',
      run([A, UP, F1, B, ENTER], [('line', None)], line=b'\x02ab\r', output=b'ab\r'),
      run([UP, ENTER], [('line', None)], line=b'\x00\r', output=b'\r'),
      run([UP, A, ENTER], [('raw', 0), ('line', None)], line=b'\x02Ha\r', output=b'Ha\r'))

# INT 16h may take the key whose 00 prefix DOS already delivered.
group('INT 16h read after a DOS prefix read leaves no scan byte owed',
      run([UP, A, ENTER], [('raw', 0), ('int16', UP), ('line', None)], line=b'\x01a\r', output=b'a\r'),
      run([UP, A], [('raw', 0), ('int16', UP), ('status', 0xff), ('raw', 0x61)]),
      run([A], [('int16', A), ('status', 0)]))

# Program exit between the two bytes must not leak into the next program.
group('session cleanup clears the buffered key and its scan flag',
      run([], [('cleanup', None)],
          setup=f'mov word [{S("bios_keyboard_pending")}],{UP}\nmov byte [{S("dos_scan_pending")}],0ffh\n',
          checks=f'cmp word [{S("bios_keyboard_pending")}],0\njne failed\n'
                 f'cmp byte [{S("dos_scan_pending")}],0\njne failed\n'))
raise SystemExit(1 if failures else 0)
