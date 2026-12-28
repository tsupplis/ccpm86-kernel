# SYSDISK — local command build.
# all builds sysdisk.cmd.

CMDINFO=cmdinfo
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

TOOLS=sysdisk.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

sysdisk.cmd: sysdisk.h86 Makefile
	$(GENCMD) $<
	$(CMDINFO) $@

test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done

%.h86: %.a86 Makefile
	$(ASM86) $<

clean:
	rm -f *.sys *.loc *.cmd *.obj *.h86 *.sym *.lin *.lst *.prn ccpmtest.img
	rm -f *.loc *.mp? *.lnk
