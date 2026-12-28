# SUBMIT — local command build.
# all builds the declared tools; test validates them; clean removes generated files.

CMDINFO=cmdinfo
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd

TOOLS=submit.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

submit.cmd: submit.h86 Makefile
	$(GENCMD) $<
	$(CMDINFO) $@

%.h86: %.a86 Makefile
	$(ASM86) $<

clean:
	$(RM) -r tests/work
	rm -f *.sys *.loc *.cmd *.obj *.h86 *.sym *.lin *.lst *.prn
	rm -f *.loc *.mp? *.lnk

# Validate the command and execute its reader/directive regression scenarios.
# Keep temporary files and interpreter caches out of the source tree.
test: all
	mkdir -p tests/work
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	export TMPDIR="$(CURDIR)/tests/work" PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0; \
	for file in $(TOOLS); do $(CMDINFO) $$file; done; \
	python3 -B tests/test_submit.py
