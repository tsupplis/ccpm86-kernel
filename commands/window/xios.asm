; C interface to the same Concurrent 3.1 XIOS gateway used by WINDOW/WMENU.
; All public entries preserve the Aztec C ABI (BP, SI, DI, DS, ES).
; xcall(function,bx,cx,dx): far call system:0C03h with DS=system,
; ES=current process's XIOS context. Return full AX, including key type.
; XDATA is the SYSTEM DATA segment: pointers returned by function 16
; address structures there, not in the process's XIOS context segment.
; Far-memory helpers deliberately live here, outside the portable C logic.
        public XINIT_, XCALL_, FARWORD_, FARBYTE_, FARPUT_, BDOS_, DATASEG_
dataseg segment word public 'data'
        extrn XDATA_:word
system  dw 0
context dw 0
gateway dw 0c03h,0
dataseg ends
codeseg segment para public 'code'
        assume cs:codeseg,ds:dataseg
XINIT_:
        push bp
        push si
        push di
        push es
        mov cl,154
        int 0e0h
        mov system,es
        mov gateway+2,es
        mov XDATA_,es
        mov cl,156
        int 0e0h
        mov ax,es:[bx+10h]
        mov context,ax
        pop es
        pop di
        pop si
        pop bp
        ret
XCALL_:
        push bp
        mov bp,sp
        push si
        push di
        push es
        mov ax,[bp+4]
        mov bx,[bp+6]
        mov cx,[bp+8]
        mov dx,[bp+10]
        mov es,context
        push word ptr gateway+2
        push word ptr gateway
        mov si,sp
        push ds
        mov ds,system
        call dword ptr ss:[si]
        pop ds
        add sp,4
        pop es
        pop di
        pop si
        pop bp
        ret
FARWORD_:
        push bp
        mov bp,sp
        push es
        mov es,[bp+4]
        mov bx,[bp+6]
        mov ax,es:[bx]
        pop es
        pop bp
        ret
FARBYTE_:
        push bp
        mov bp,sp
        push es
        mov es,[bp+4]
        mov bx,[bp+6]
        xor ax,ax
        mov al,es:[bx]
        pop es
        pop bp
        ret
FARPUT_:
        push bp
        mov bp,sp
        push es
        mov es,[bp+4]
        mov bx,[bp+6]
        mov ax,[bp+8]
        mov es:[bx],ax
        pop es
        pop bp
        ret
BDOS_:
        push bp
        mov bp,sp
        push si
        push di
        push es
        mov cx,[bp+4]
        mov dx,[bp+6]
        int 0e0h
        pop es
        pop di
        pop si
        pop bp
        ret
DATASEG_:
        mov ax,ds
        ret
; Repaint the 24x80 virtual console exactly as OEM WINDOW does. Only
; attribute bytes change; characters, cursor and the status line survive.
; The per-console mutex at VS+52 protects the image against console output.
        public RECOLOR_
RECOLOR_:
        push bp
        mov bp,sp
        push di
        push es
        mov es,[bp+4]
        mov bx,[bp+6]
recolor_lock:
        mov al,0ffh
        xchg al,es:[bx+52]
        cmp al,0ffh
        je recolor_lock
        push es
        mov es,es:[bx+22]
        mov di,1
        mov cx,24*80
        mov ax,[bp+8]
recolor_cell:
        mov es:[di],al
        add di,2
        loop recolor_cell
        pop es
        mov al,0
        xchg al,es:[bx+52]
        pop es
        pop di
        pop bp
        xor ax,ax
        ret
codeseg ends
        end
