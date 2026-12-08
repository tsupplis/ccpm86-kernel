# BATCH — annotated assembly reconstruction.

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
CMDINFO=cmdinfo
PYTHON=python3

TOOLS=batch.cmd

.PHONY: all check clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# ASM86/GENCMD retain the original separate CODE and DATA groups. The private
# stack is inside DATA; no header normalization or binary patching is needed.
%.cmd: %.h86 Makefile
	$(GENCMD) $<
	$(CMDINFO) $@

%.h86: %.a86 Makefile
	$(ASM86) $<

check: $(TOOLS)

clean:
	rm -f *.cmd *.obj *.h86 *.sym *.lst *.prn *.log
