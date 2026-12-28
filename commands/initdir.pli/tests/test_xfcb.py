"""Exercise the linked PL/I GETXFCB at capacity, without opening a disk."""
from pathlib import Path
import re
import subprocess
import tempfile
import sys

rasm, link, emu = sys.argv[1:]

symbols = {name: int(value, 16) for value, name in re.findall(
    r'\b([0-9A-F]{4})\s+(\w+)', Path('initdir.sym').read_text(errors='replace'))}
image = bytearray(Path('initdir.cmd').read_bytes())

# Replace startup only in a temporary copy. GETXFCB expects BX to point
# to the address of the directory index and uses DS, ES and SS for DATA.
source = f"""
        cseg
        mov ax,ds
        mov es,ax
        mov ss,ax
        mov sp,5ffeh
        cld
        mov word ptr .{symbols['MAXSAVE']},12
        mov word ptr .{symbols['NXFCB']},11
        mov word ptr .{symbols['NOTSAVED']},0
        mov word ptr .{symbols['XPTR']},4800h
        mov word ptr .{symbols['DIRPTR']},4a00h
        mov byte ptr .{symbols['USERNUM']},17
        mov word ptr .4b00h,4b02h
        mov byte ptr .4b02h,0
; Fill 12 records and one guard record with a known value.
        mov di,4800h
        mov cx,273
        mov al,0a5h
        rep stosb
        call save_one
        cmp word ptr .{symbols['NXFCB']},12
        jne fail
        cmp byte ptr .48e7h,1   ; start of the twelfth 21-byte record
        jne fail
        cmp word ptr .{symbols['NOTSAVED']},0
        jne fail
        call save_one
        mov di,48fch            ; guard starts at 4800h + 12 * 21
        mov cx,21
        mov al,0a5h
        repe scasb
        jne fail
        cmp word ptr .{symbols['NXFCB']},12
        jne fail
        cmp word ptr .{symbols['NOTSAVED']},1
        jne fail
; moreXFCB starts the next pass with both counters reset.
        mov word ptr .{symbols['NXFCB']},0
        mov word ptr .{symbols['NOTSAVED']},0
        call save_one
        cmp word ptr .{symbols['NXFCB']},1
        jne fail
        cmp byte ptr .4800h,1
        jne fail
        jmps next
fail:   xor cx,cx
        int 224
; Same name, two users. Matching slot 1 must leave slot 2 searchable.
next:   mov byte ptr .{symbols['USERNUM']},18
        call save_one
        mov byte ptr .4a00h,1
        call match
        cmp byte ptr .4800h,99
        jne fail
        mov byte ptr .4a00h,2
        call match
        cmp byte ptr .4815h,99
        jne fail
        mov cl,2
        mov dl,'Y'
        int 224
        jmps fail
match:  mov bx,4b00h
        mov ax,{symbols['COMPARE']}
        call ax
        ret
save_one:
        mov bx,4b00h
        mov ax,{symbols['GETXFCB']}
        call ax
        ret
        end
"""
with tempfile.TemporaryDirectory() as work:
    folder = Path(work)
    (folder / 'probe.a86').write_bytes(source.replace('\n','\r\n').encode())
    result = subprocess.run([rasm, 'probe.a86'], cwd=folder, check=True, capture_output=True, timeout=10)
    assert re.search(rb'Number of errors:\s+0\.', result.stdout), result.stdout
    subprocess.run([link, 'probe=probe'], cwd=folder, check=True, capture_output=True, timeout=10)
    probe = (folder / 'probe.cmd').read_bytes()
    code = probe[128:128+int.from_bytes(probe[1:3],'little') * 16]
    assert 0 < len(code) < symbols['GETXFCB']
    image[128:128+len(code)] = code
    (folder / 'test.cmd').write_bytes(image)
    result = subprocess.run([emu, 'test.cmd'], cwd=folder, check=True, capture_output=True, timeout=5)
    assert result.stdout.strip() == b'Y', ('initdir.cmd: XFCB capacity or matching check failed', result.stdout, result.stderr)
    print('PASS: INITDIR saves slot 12, defers 13 without writing past the buffer and matches both records after reset')
