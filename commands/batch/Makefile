# BATCH — annotated assembly reconstruction.

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
CMDINFO=cmdinfo
PYTHON=python3

TOOLS=batch.cmd

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# ASM86/GENCMD retain the original separate CODE and DATA groups. The private
# stack is inside DATA; no header normalization or binary patching is needed.
%.cmd: %.h86 Makefile
	$(GENCMD) $<
	$(CMDINFO) $@

%.h86: %.a86 Makefile
	$(ASM86) $<

test: all tests/groups.txt
	@set -e; for file in $(TOOLS); do \
	    echo "Checking $$file"; \
	    report=$$($(CMDINFO) "$$file"); \
	    printf '%s\n' "$$report" | sed -n 's/.*TYPE(\([^)]*\)).*/\1/p' | diff tests/groups.txt -; \
	done
	mkdir -p tests/work
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	TMPDIR="$(CURDIR)/tests/work" PYTHONOPTIMIZE=0 python3 -B tests/test_batch.py

clean:
	$(RM) -r tests/work
	rm -f *.cmd *.obj *.h86 *.sym *.lst *.prn *.log
