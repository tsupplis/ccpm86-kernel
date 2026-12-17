# PUTGET — local command build.
# all builds the declared tools; check validates them; clean removes generated files.

CMDINFO=cmdinfo
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

TOOLS=put.cmd get.cmd rdr.cmd

.PHONY: all check clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# The trailing command buffer and both stacks have no H86 payload.
# Each command's messages place STACKTOP at a different DATA offset.
STACK_TOP = $(shell awk -F '[[:space:]]+' '{for (i=2; i<=NF; i++) if ($$i=="STACKTOP") {print $$(i-1); exit}}' $*.sym)
DATA_MIN = $(shell printf '%x' $$(((0x$(STACK_TOP)+15)/16)))

%.cmd: %.h86 Makefile
	@test -n "$(STACK_TOP)" || { echo "$*: missing STACKTOP in $*.sym"; exit 1; }
	$(GENCMD) $< 'data[m$(DATA_MIN)]'
	$(CMDINFO) $@

%.h86: %.a86 putget.def putget.lib putget.dat Makefile
	$(ASM86) $<

clean:
	rm -f *.sys *.cmd *.obj *.h86 *.sym *.lst *.prn *.loc *.lnk *.mp?

# Structural validation; byte comparisons or runtime checks are separate where available.
check: all
	@set -e; for file in $(TOOLS); do $(CMDINFO) $$file; done
