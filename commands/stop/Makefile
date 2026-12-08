# STOP - build the reconstructed PL/M command and the assembly reference.
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
RASM86=pcdev_rasm86
LINK86=pcdev_linkcmd
INTEL_PLM86=intel_plm86
PYTHON=python3

.PHONY: all check check-plm check-live clean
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

check: all check-plm

check-plm: stop.cmd test/stopcheck.asm test/stop_check.py
	$(PYTHON) test/stop_check.py stop.cmd

check-live: stop.cmd test/live.py
	$(PYTHON) test/live.py

clean:
	$(RM) stop.cmd stop.obj stop.log stop.lst stop.lin stop.sym stop-link.log
	$(RM) scd3.obj scd3.log
