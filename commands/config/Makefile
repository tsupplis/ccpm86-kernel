# CONFIG — annotated assembly reconstruction.

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
CMDINFO=cmdinfo
PYTHON=python3

TOOLS=config.cmd

.PHONY: all check clean
.DELETE_ON_ERROR:
all: $(TOOLS)

# Assemble absolute groups, then generate the complete CMD image.
# GENCMD inserts an empty EXTRA descriptor before STACK. header.py validates
# that layout and compacts descriptors without changing the group payloads.
%.cmd: %.h86 Makefile header.py
	$(GENCMD) $<
	$(PYTHON) header.py $@
	$(CMDINFO) $@

%.h86: %.a86 Makefile
	$(ASM86) $<

check: $(TOOLS)

clean:
	rm -f *.cmd *.h86 *.lst *.sym *.obj *.log
