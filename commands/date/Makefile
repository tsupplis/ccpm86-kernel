# DATE — Intel PL/M-86 / Intel ASM86 build.
# all builds local outputs; test validates them; clean removes generated files.

CMDINFO=cmdinfo
INTEL_PLM86=intel_plm86
INTEL_ASM86=intel_asm86
INTEL_LOC86=intel_loc86
INTEL_LINK86=intel_link86
INTEL_OH86=intel_oh86
GENCMD=cpm86_gencmd

TOOLS=date.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:

all: $(TOOLS)

# BBB and MMM for gencmd's data[bBBB,mMMM,xfff], derived from date.mp2:
#   BBB = start of dats segment / 16 (e.g. 1000)
#   MMM = (start of memory segment - start of dats segment) / 16
PARA = sub(/H$$/,"",s); sub(/.$$/,"",s); sub(/^0+/,"",s); print tolower(s); exit
GENCMD_BASE = $(shell awk '/DATS +DATA/{s=$$1; $(PARA)}' date.mp2)
GENCMD_MEM  = $(shell awk '/MEMORY +MEMORY/{s=$$1; $(PARA)}' date.mp2)
GENCMD_MIN  = $(shell printf '%x' $$((0x$(GENCMD_MEM)-0x$(GENCMD_BASE))))

date.cmd: date.h86 date.mp2 Makefile
	@test -n "$(GENCMD_BASE)" -a -n "$(GENCMD_MEM)" || \
	  { echo "date: cannot derive DATS/MEMORY from date.mp2"; exit 1; }
	$(GENCMD) $< 'data[b$(GENCMD_BASE) m$(GENCMD_MIN) xfff]'
	$(CMDINFO) $@

date.lnk: date.obj scd.obj Makefile
	$(INTEL_LINK86) scd.obj, date.obj to $@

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
	$(RM) -r tests/work
	rm -f *.sys *.loc *.cmd *.obj *.h86 *.sym *.lin *.lst *.prn
	rm -f *.loc *.mp? *.lnk

# Validate the structure of each rebuilt command/component.
test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done
	mkdir -p tests/work
	@trap '$(RM) -r tests/work' EXIT; \
	TMPDIR="$(CURDIR)/tests/work" PYTHONOPTIMIZE=0 python3 -B ../../tests/test_date_shortcuts.py date
