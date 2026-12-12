; CCP/M-86 XIOS runs with DS=SYSDAT and ES=UDA. Its read/write
; interface takes a five-word I/O parameter block (IOPB) on the caller's stack.
; Aztec passes near-call arguments at SS:BP+4 onward and expects AX as
; the result. Preserve SI, DI and the caller's segment registers across the
; far call through the XIOS entry vector at SYSDAT:0028h.
code segment word public 'code'
        assume cs:code
        public xselect_, xsector_
; Select the already BDOS-selected drive, CL=drive, DX=0 (subsequent
; select). BX returns the DPH offset in the system segment, or zero.
xselect_ proc near
        push bp
        mov bp,sp
        push si
        push di
        push es
        push ds
        mov ds,[bp+4]
        mov es,[bp+6]
        mov cx,[bp+8]
        xor dx,dx
        mov ax,9
        call dword ptr ds:[28h]
        mov ax,bx
        pop ds
        pop es
        pop di
        pop si
        pop bp
        ret
xselect_ endp

; Arguments: sys, uda, op (10=read, 11=write), drive, track, physical
; sector, DMA segment, DMA offset. Push drive/count first, DMA offset last.
; XIOS can consequently address the caller's sector buffer directly.
; BL is the transfer status. The caller owns all five stack words.
xsector_ proc near
        push bp
        mov bp,sp
        push si
        push di
        push es
        push ds
        mov ds,[bp+4]
        mov es,[bp+6]
        ; UDA+10h holds the process disk-error mode. In interactive mode
        ; Ignore returns success even for a failed transfer. Request the
        ; error in BL. Save the UDA segment and old mode below the IOPB:
        ; the driver can use BP for its own stack parameters.
        push es
        mov al,es:[10h]
        push ax
        mov byte ptr es:[10h],0feh
        mov ax,[bp+10]
        mov ah,1                 ; one sector per request, drive in AL
        push ax
        push word ptr [bp+12]
        push word ptr [bp+14]
        push word ptr [bp+16]
        push word ptr [bp+18]
        mov ax,[bp+8]
        call dword ptr ds:[28h]
        add sp,10
        pop ax
        pop es
        mov es:[10h],al
        xor ax,ax
        mov al,bl
        pop ds
        pop es
        pop di
        pop si
        pop bp
        ret
xsector_ endp
code ends
        end
