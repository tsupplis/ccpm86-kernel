ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

.PHONY: all check clean
.DELETE_ON_ERROR:
all: run80.cmd

run80.cmd: run80.h86
	$(GENCMD) $<

run80.h86: run80.a86
	$(ASM86) $<
	@grep -iq 'end of assembly.  number of errors: *0\.' run80.lst

check: all
	cmdinfo run80.cmd

clean:
	rm -f run80.cmd run80.h86 run80.lst run80.sym
