# PUTGET — local command build.
# all builds the declared tools; test validates them; clean removes generated files.

CMDINFO=cmdinfo
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

TOOLS=put.cmd get.cmd rdr.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# The trailing command buffer and both stacks have no H86 payload.
# Each command's messages place STACKTOP at a different DATA offset.
STACK_TOP = $(shell awk -F '[[:space:]]+' '{for (i=2; i<=NF; i++) if ($$i=="STACKTOP") {print $$(i-1); exit}}' $*.sym)
DATA_MIN = $(shell printf '%x' $$(((0x$(STACK_TOP)+15)/16)))

$(TOOLS): %.cmd: %.h86 %.sym Makefile
	@test -n "$(STACK_TOP)" || { echo "$*: missing STACKTOP in $*.sym"; exit 1; }
	$(GENCMD) $< 'data[m$(DATA_MIN)]'
	$(CMDINFO) $@

%.h86 %.sym: %.a86 putget.def putget.lib putget.dat Makefile
	$(ASM86) $<

clean:
	rm -f *.sys *.cmd *.obj *.h86 *.sym *.lst *.prn *.loc *.lnk *.mp?

# Compare the ordered group types with the command’s expected memory layout.
test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done
