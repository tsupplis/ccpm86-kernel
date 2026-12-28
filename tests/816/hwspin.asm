; Native TMP hardware test. No BDOS calls between the two messages.
; Keep BC and DE live through timer interrupts and a second console's work.
        org     100h
        lxi     d,started
        mvi     c,9
        call    5
        lxi     b,7135h
        lxi     d,8246h
        push    d
        lxi     h,0
        mvi     a,32
again:  sta     rounds
count:  inx     h
        mov     a,h
        ora     l
        jnz     count
        lda     rounds
        dcr     a
        jnz     again

        mov     a,b
        cpi     71h
        jnz     bad
        mov     a,c
        cpi     35h
        jnz     bad
        mov     a,d
        cpi     82h
        jnz     bad
        mov     a,e
        cpi     46h
        jnz     bad
        pop     h
        mov     a,h
        cmp     d
        jnz     bad
        mov     a,l
        cmp     e
        jnz     bad
        lxi     d,passed
        jmp     report
bad:    lxi     d,failed
report: mvi     c,9
        call    5
        jmp     0
rounds: db      0
started:db      'SPIN RUNNING',13,10,'$'
passed: db      'SPIN PASSED',13,10,'$'
failed: db      'SPIN CORRUPT',13,10,'$'
        end
