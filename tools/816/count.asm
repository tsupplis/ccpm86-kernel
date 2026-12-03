; A 127-character command with a 7-character target leaves 120 tail bytes.
        org     100h
        lda     0080h
        cpi     120
        jnz     failed
        lda     00f8h
        cpi     'Z'
        jnz     failed
        lxi     d,ok
report: mvi     c,9
        call    5
        jmp     0
failed: lxi     d,bad
        jmp     report
ok:     db      'LONG TAIL OK',13,10,'$'
bad:    db      'LONG TAIL ERROR',13,10,'$'
        end
