# FUNCTION — annotated assembly reconstruction.

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
CMDINFO=pcdev_cmdinfo

TOOLS=function.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# The CCP/M loader scans all eight descriptors and skips unused slots.
# Keep GENCMD's native group order, including STACK in slot 3 when present.
%.cmd: %.h86 Makefile
	$(GENCMD) $<
	$(CMDINFO) $@

%.h86: %.a86 Makefile
	$(ASM86) $<

test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done

clean:
	rm -f *.cmd *.h86 *.lst *.sym *.obj *.log
