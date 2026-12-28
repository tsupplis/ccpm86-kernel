# STOP - build the reconstructed PL/M command and the assembly reference.
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
RASM86=pcdev_rasm86
LINK86=pcdev_linkcmd
INTEL_PLM86=intel_plm86
PYTHON=python3 -B

.PHONY: all test clean
.DELETE_ON_ERROR:

all: stop.cmd

# Assemble the shared 1984 startup without copying or modifying its source.
scd3.obj: scd3.a86 Makefile
	@set -e; tmp=$$(mktemp -d); \
	  trap 'rm -f "$$tmp/scd3.a86" "$$tmp/scd3.obj" "$$tmp/scd3.lst" "$$tmp/scd3.sym"; rmdir "$$tmp"' EXIT HUP INT TERM; \
	  ln -s "$(abspath $<)" "$$tmp/scd3.a86"; \
	  (cd "$$tmp" && $(RASM86) scd3.a86) > scd3.log 2>&1 || { cat scd3.log; exit 1; }; \
	  cat scd3.log; grep -qiE 'Number of errors: +0\.' scd3.log; \
	  test -s "$$tmp/scd3.obj"; mv "$$tmp/scd3.obj" $@

stop.obj: stop.plm Makefile
	@$(INTEL_PLM86) $< debug 'optimize(3)' xref > stop.log 2>&1; \
	  result=$$?; cat stop.log; test $$result -eq 0
	@grep -qiE 'COMPILATION COMPLETE[.[:space:]]+[0-9]+ WARNINGS,[[:space:]]+0 ERRORS' stop.log
	@test -s $@

stop.cmd: scd3.obj stop.obj Makefile
	@$(LINK86) 'stop=scd3,stop[data[origin[0],max[0]]]' > stop-link.log 2>&1; \
	  result=$$?; cat stop-link.log; test $$result -eq 0
	@! grep -qiE 'undefined|unresolved|error|unable|cannot|invalid|fatal' stop-link.log
	@test -s $@

# Keep temporary files and interpreter caches out of the source tree.
KERNEL ?= ../../kernel/tests/work
IMAGES = $(KERNEL)/os.img $(wildcard $(KERNEL)/os-native.img)
PIP ?= ../pip/pip4.cmd
ORDER ?= ../../tools/pack_floppy_order.py
DISKDEFS ?= ../../media/diskdefs
test: all tests/stopcheck.asm tests/test_stop_check.py tests/test_live.py \
      $(IMAGES) $(KERNEL)/pce.cfg $(KERNEL)/blank.raw $(PIP) $(ORDER) $(DISKDEFS)
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	mkdir -p tests/work; \
	export TMPDIR="$(CURDIR)/tests/work" PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0; \
	$(PYTHON) tests/test_stop_check.py stop.cmd; \
	cp $(DISKDEFS) tests/work/diskdefs; \
	cp $(KERNEL)/pce.cfg tests/work/test.cfg; \
	cp $(KERNEL)/blank.raw tests/work/tools.raw; \
	(cd tests/work && cpmcp -f ccpm86-320 tools.raw ../../stop.cmd 0:STOP.CMD); \
	(cd tests/work && cpmcp -f ccpm86-320 tools.raw 0:STOP.CMD installed.cmd); \
	cmp stop.cmd tests/work/installed.cmd; \
	for image in $(IMAGES); do \
	    echo "STOP: $$image"; \
	    $(PYTHON) $(ORDER) untwist "$$image" tests/work/system.raw; \
	    (cd tests/work && cpmcp -f ccpm86-320 system.raw $(abspath $(PIP)) 0:PIP.CMD); \
	    $(PYTHON) $(ORDER) twist tests/work/system.raw tests/work/os.img; \
	    $(PYTHON) $(ORDER) twist tests/work/tools.raw tests/work/data.img; \
	    $(PYTHON) tests/test_live.py; \
	done

clean:
	$(RM) -r tests/work
	$(RM) stop.cmd stop.obj stop.log stop.lst stop.lin stop.sym stop-link.log
	$(RM) scd3.obj scd3.log
