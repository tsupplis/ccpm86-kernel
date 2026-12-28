; DOS AH=25h has no return value. Read back the IVT to distinguish an
; installed hook from a reserved vector. Each temporary hook chains to its
; original handler and is removed before the process exits.
        bits 16
        cpu 8086
        org 100h
        mov al,0e8h
        call try_hook
        mov [first],bl
        mov al,0e9h
        call try_hook
        mov dx,inconsistent
        cmp bl,[first]
        jne report
        cmp bl,2
        je report
        mov dx,reserved
        test bl,bl
        jz report
        mov dx,available
report: mov ah,09h
        int 21h
        int 20h

try_hook:
        xor ah,ah
        mov [number],al
        mov si,ax
        shl si,1
        shl si,1
        xor bx,bx
        mov es,bx
        mov bx,[es:si]
        mov [old],bx
        mov bx,[es:si+2]
        mov [old+2],bx
        mov dx,hook
        mov ah,25h
        int 21h
        xor bx,bx
        mov es,bx
        cmp word [es:si],hook
        jne unchanged
        mov ax,cs
        cmp [es:si+2],ax
        jne unchanged
        inc bx
        jmp restore
unchanged:
        mov ax,[old]
        cmp ax,[es:si]
        jne unexpected
        mov ax,[old+2]
        cmp ax,[es:si+2]
        je restore
unexpected:
        mov bl,2
restore:
        push bx
        mov al,[number]
        mov ah,25h
        push ds
        lds dx,[old]
        int 21h
        pop ds
        pop bx
        ret
hook:   jmp far [cs:old]
old:    dw 0,0
number: db 0
first:  db 0
reserved: db 'VECTORS RESERVED',13,10,'$'
available: db 'VECTORS AVAILABLE',13,10,'$'
inconsistent: db 'VECTOR MISMATCH',13,10,'$'
