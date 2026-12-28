# SETDEF — local command build.
# all builds the declared tools; test validates them; clean removes generated files.

CMDINFO=cmdinfo
TOOLS=setdef.cmd

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# The trailing RB stack has no H86 payload. Reserve DATA through STACKTOP.
STACK_TOP = $(shell awk -F '[[:space:]]+' '{for (i=2; i<=NF; i++) if ($$i=="STACKTOP") {print $$(i-1); exit}}' setdef.sym)
DATA_MIN = $(shell printf '%x' $$(((0x$(STACK_TOP)+15)/16)))

setdef.cmd: setdef.h86 setdef.sym Makefile
	@test -n "$(STACK_TOP)" || { echo "setdef: missing STACKTOP in setdef.sym"; exit 1; }
	$(GENCMD) $< 'data[m$(DATA_MIN)]'
	$(CMDINFO) $@

%.h86 %.sym: %.a86 Makefile
	$(ASM86) $<

clean:
	rm -f setdef.cmd setdef.h86 setdef.sym setdef.lst

# Compare the ordered group types with the command’s expected memory layout.
test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done
