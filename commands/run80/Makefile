ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: run80.cmd

run80.cmd: run80.h86 Makefile
	$(GENCMD) $<

run80.h86: run80.a86 Makefile
	$(ASM86) $<
	@grep -iq 'end of assembly.  number of errors: *0\.' run80.lst

test: all tests/groups.txt
	@set -e; for file in run80.cmd; do \
	    echo "Checking $$file"; \
	    report=$$(cmdinfo "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done

clean:
	rm -f run80.cmd run80.h86 run80.lst run80.sym
