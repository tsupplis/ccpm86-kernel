; DOS keyboard probe for tests/test_dos_keys.py. Each phase ends at 'q'.
;   K16: INT 16h AH=01h then AH=00h; prints AX, or peek/read when they differ
;   K07: INT 21h AH=07h; prints each byte
;   K0B: INT 21h AH=0Bh until a key waits, then AH=07h; prints each byte
        bits    16
        cpu     8086
        org     100h
        mov     dx,title16
        call    print
read16: mov     ah,1
        int     16h
        jz      read16
        mov     [peeked],ax
        mov     ah,0
        int     16h
        push    ax
        cmp     ax,[peeked]
        je      same
        mov     ax,[peeked]
        call    hex4
        mov     dl,'/'
        call    putc
same:   pop     ax
        push    ax
        call    hex4
        call    space
        pop     ax
        cmp     al,'q'
        jne     read16
        mov     dx,title07
        call    print
read07: mov     ah,7
        int     21h
        call    show
        jne     read07
        mov     dx,title0b
        call    print
poll0b: mov     ah,0bh
        int     21h
        or      al,al
        jz      poll0b
        mov     ah,7
        int     21h
        call    show
        jne     poll0b
        mov     dx,finish
        call    print
        int     20h
show:   push    ax
        call    hex2
        call    space
        pop     ax
        cmp     al,'q'
        ret
print:  mov     ah,9
        int     21h
        ret
space:  mov     dl,' '
putc:   push    ax
        mov     ah,2
        int     21h
        pop     ax
        ret
hex4:   push    ax
        mov     al,ah
        call    hex2
        pop     ax
hex2:   push    ax
        mov     cl,4
        shr     al,cl
        call    digit
        pop     ax
        and     al,15
digit:  add     al,'0'
        cmp     al,'9'
        jbe     digit1
        add     al,7
digit1: mov     dl,al
        jmp     putc
peeked  dw      0
title16 db      'K16: $'
title07 db      13,10,'K07: $'
title0b db      13,10,'K0B: $'
finish  db      13,10,'KEYS END',13,10,'$'
