; Private test SYSDAT only. Install a far XIOS service in its vector and
; recover the diagnostic's data segment when the production gate calls it.
code segment word public 'code'
        assume cs:code
        public install_
        extrn service_:near
install_ proc near
        push bp
        mov bp,sp
        push es
        mov es,[bp+4]
        mov es:[24h],ds
        mov word ptr es:[28h],offset handler
        mov es:[2ah],cs
        pop es
        pop bp
        ret
install_ endp
handler proc far
        push bp
        mov bp,sp
        push ds
        cmp ax,9
        je selecting
        push word ptr [bp+6]   ; DMA offset after far return IP:CS
        push word ptr [bp+8]   ; DMA segment
        push word ptr [bp+10]  ; sector
        push word ptr [bp+12]  ; track
        push word ptr [bp+14]  ; count:drive
        jmp short dispatch
selecting:
        push dx                ; subsequent-select flag, expected zero
        push dx
        push dx
        push dx
        push cx
dispatch:
        push ax
        push es
        push ds
        mov ds,word ptr ds:[24h]
        call service_
        add sp,16
        pop ds
        mov bx,ax
        pop bp
        db 0cbh                 ; 8086 far return to XIOS caller
handler endp
code ends
        end
