# INITDIR — PL/I compilation, object conversion and RASM-86 support modules.
# all builds the declared tools; test validates them; clean removes generated files.

CMDINFO=cmdinfo
RASM86=pcdev_rasm86
PLI86=drplicpm_pc
PLILINK86=drplicpm_link
LINK86=pcdev_linkcmd
EMU2=emu2
PLIOBJFIX=drpli_objfix

TOOLS=initdir.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# Keep temporary files and interpreter caches out of the source tree.
KERNEL ?= ../../kernel/tests/work
IMAGES = $(KERNEL)/os.img $(wildcard $(KERNEL)/os-native.img)

test: all initdir.sym tests/test_xfcb.py tests/test_initdir.py $(IMAGES) $(KERNEL)/blank.raw $(KERNEL)/pce.cfg
	mkdir -p tests/work
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	export TMPDIR="$(CURDIR)/tests/work" PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0; \
	$(CMDINFO) initdir.cmd | grep -q 'TYPE(02,DATA).*MIN([^)]*=24576)' || \
	  { echo "initdir.cmd: expected 24 KiB DATA minimum"; exit 1; }; \
	python3 -B tests/test_xfcb.py $(RASM86) $(LINK86) $(EMU2); \
	for image in $(IMAGES); do \
	    echo "PL/I INITDIR: $$image"; \
	    python3 -B tests/test_initdir.py "$$image"; \
	done

# PL/I startup needs 41h paragraphs above DATA. Round the total to 24 KiB.
# LINK86 ADD is relative to the loaded DATA (40Bh + 1F5h = 600h paragraphs).
%.cmd %.sym: %.obj initdira.obj diomod.obj Makefile
	$(PLILINK86) initdir [locals],initdira,diomod '[data[add[1f5]]]'
	$(CMDINFO) initdir.cmd

# Recompile after declarations or the object converter change. Old converted
# objects cannot recover the reserved DATA storage removed by a faulty tool.
initdir.obj: initdir.pli initdira.dcl diomod.dcl Makefile $(shell command -v $(PLIOBJFIX))
	$(PLI86) $< \$$dl
	$(PLIOBJFIX) $@

diomod.obj: diomod.a86 Makefile
	$(RASM86) $<

initdira.obj: initdira.a86 Makefile
	$(RASM86) $<

clean:
	$(RM) -r tests/work
	rm -f *.sys *.loc *.cmd *.obj *.h86 *.sym *.lin *.lst *.prn ccpmtest.img
	rm -f *.loc *.mp? *.lnk
