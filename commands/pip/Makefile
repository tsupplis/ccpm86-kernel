# PIP — Intel PL/M compilation, link/locate, then GENCMD packaging.
# all builds the declared tools; test validates them; clean removes generated files.

CMDINFO=cmdinfo
INTEL_PLM86=intel_plm86
INTEL_ASM86=intel_asm86
INTEL_LOC86=intel_loc86
INTEL_LINK86=intel_link86
INTEL_OH86=intel_oh86
GENCMD=cpm86_gencmd

TOOLS=pip4.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# BBB and MMM for gencmd's data[bBBB,mMMM,xfff], derived from pip4.mp2:
#   BBB = start of dats segment / 16 (e.g. 1000)
#   MMM = static paragraphs + two buffers of two 128-byte records each.
# MAXB is the last byte, so MAXB - .MEMORY needs one extra paragraph.
PIP4_WORK = 21
PARA = sub(/H$$/,"",s); sub(/.$$/,"",s); sub(/^0+/,"",s); print tolower(s); exit
PIP4_BASE = $(shell awk '/DATS +DATA/{s=$$1; $(PARA)}' pip4.mp2)
PIP4_MEM  = $(shell awk '/MEMORY +MEMORY/{s=$$1; $(PARA)}' pip4.mp2)
PIP4_MIN  = $(shell printf '%x' $$((0x$(PIP4_MEM)-0x$(PIP4_BASE)+0x$(PIP4_WORK))))

pip4.cmd: pip4.h86 pip4.mp2 Makefile
	@test -n "$(PIP4_BASE)" -a -n "$(PIP4_MEM)" || \
	  { echo "pip: cannot derive DATS/MEMORY from pip4.mp2"; exit 1; }
	$(GENCMD) $< 'data[b$(PIP4_BASE) m$(PIP4_MIN) xfff]'
	$(CMDINFO) $@

pip4.lnk: pip4.obj inpout.obj scd1.obj Makefile
	$(INTEL_LINK86) scd1.obj, inpout.obj, pip4.obj to $@

%.loc %.mp2: %.lnk Makefile
	$(INTEL_LOC86) $< 'od(sm(code,dats,data,stack,const))' \
		'ad(sm(code(0),dats(10000h)))' 'ss(stack(+32))'  to $*.loc

$(TOOLS:.cmd=.h86): %.h86: %.loc %.mp2 Makefile
	$(INTEL_OH86) $<
	mv $*.hex $@

%.obj: %.a86 Makefile
	$(INTEL_ASM86) $<

%.obj: %.plm Makefile $(wildcard *.lit *.def *.equ *.lib *.h *.dcl *.inc)
	$(INTEL_PLM86) $< debug 'optimize(3)' xref

clean:
	rm -f *.sys *.loc *.cmd *.obj *.h86 *.sym *.lin *.lst *.prn
	rm -f *.loc *.mp? *.lnk

# Compare the ordered group types with the command’s expected memory layout.
test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done
