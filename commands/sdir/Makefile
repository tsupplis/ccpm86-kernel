# SDIR — Intel PL/M-86 / Intel ASM86 build.
# all builds local outputs; test validates them; clean removes generated files.

CMDINFO=cmdinfo
INTEL_PLM86=intel_plm86
INTEL_ASM86=intel_asm86
INTEL_LOC86=intel_loc86
INTEL_LINK86=intel_link86
INTEL_OH86=intel_oh86
GENCMD=cpm86_gencmd

TOOLS=sdir.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:

all: $(TOOLS)

# BBB and MMM for gencmd's data[bBBB,mMMM,x800], derived from sdir.mp2:
#   BBB = start of dats segment / 16 (e.g. 1000)
#   MMM = static paragraphs + space to sort 512 entries (see sdir.plm).
# 256-byte hash table + 512 * (25-byte FILEINFO + 2-byte sort index).
# MAXB is the last byte, so reserve one more paragraph.
SDIR_WORK = 371
PARA = sub(/H$$/,"",s); sub(/.$$/,"",s); sub(/^0+/,"",s); print tolower(s); exit
GENCMD_BASE = $(shell awk '/DATS +DATA/{s=$$1; $(PARA)}' sdir.mp2)
GENCMD_MEM  = $(shell awk '/MEMORY +MEMORY/{s=$$1; $(PARA)}' sdir.mp2)
GENCMD_MIN  = $(shell printf '%x' $$((0x$(GENCMD_MEM)-0x$(GENCMD_BASE)+0x$(SDIR_WORK))))

sdir.cmd: sdir.h86 sdir.mp2 Makefile
	@test -n "$(GENCMD_BASE)" -a -n "$(GENCMD_MEM)" || \
	  { echo "sdir: cannot derive DATS/MEMORY from sdir.mp2"; exit 1; }
	$(GENCMD) $< 'data[b$(GENCMD_BASE) m$(GENCMD_MIN) x800]'
	$(CMDINFO) $@

sdir.obj: sdirmain.plm Makefile

# PL/M modules include shared declarations as well as their own source.
$(patsubst %.plm,%.obj,$(filter-out sdirmain.plm mon.plm,$(wildcard *.plm))): $(wildcard *.lit) mon.plm

sdir.lnk: scd.obj sdir.obj search.obj scan.obj sort.obj disp.obj util.obj Makefile \
    timest.obj dpb.obj
	$(INTEL_LINK86) scd.obj, search.obj, scan.obj, sort.obj, disp.obj, \
	util.obj, timest.obj, dpb.obj, sdir.obj to $@
	@if grep -q 'UNRESOLVED EXTERNAL NAMES' sdir.mp1; then \
	  echo "sdir: unresolved symbols in sdir.mp1"; exit 1; fi

%.loc %.mp2: %.lnk Makefile
	$(INTEL_LOC86) $< 'od(sm(code,dats,data,stack,const))' \
		'ad(sm(code(0),dats(10000h)))' 'ss(stack(+32))'  to $*.loc

# Convert the located Intel object to H86.
$(TOOLS:.cmd=.h86): %.h86: %.loc %.mp2 Makefile
	$(INTEL_OH86) $<
	mv $*.hex $@

# Assemble relocatable objects; retain the module-specific linker layout.
%.obj: %.a86 Makefile $(wildcard *.lib *.equ *.def *.inc)
	$(INTEL_ASM86) $<


# Compile PL/M sources; declarations and Makefile changes trigger recompilation.
%.obj: %.plm Makefile $(wildcard *.lit *.def *.equ *.lib *.h *.dcl *.inc *.ext)
	$(INTEL_PLM86) $< debug 'optimize(3)' xref

# Remove generated outputs only; preserve sources and reference files.
clean:
	rm -f *.sys *.loc *.cmd *.obj *.h86 *.sym *.lin *.lst *.prn
	rm -f *.loc *.mp? *.lnk

# Validate the structure of each rebuilt command/component.
test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done
