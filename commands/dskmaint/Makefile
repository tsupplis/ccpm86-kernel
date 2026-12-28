# DSKMAINT — local command build.
# all builds the declared tools; test validates them; clean removes generated files.

CMDINFO=cmdinfo
ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
RASM86=pcdev_rasm86
LINK86=pcdev_linkcmd
H862BIN=h862bin
BIN2ASM=bin2asm

TOOLS=dskmaint.cmd
IMAGES=bootsect.bin loader.bin
INCS=bootsect.inc loader.inc

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(TOOLS) $(IMAGES)

dskmaint.h86: dskmaint.a86 $(INCS) Makefile

# GENCMD creates all four historical groups, including the empty EXTRA
# descriptor and the initialized 256-byte STACK. XFFFF is in paragraphs.
dskmaint.cmd: CMDOPTS=extra[m800 xffff]

dskmaint.cmd: dskmaint.h86 Makefile
	$(GENCMD) dskmaint '$(CMDOPTS)'
	$(CMDINFO) $@

%.h86: %.a86 Makefile
	unix2dos $<
	rm -f $@
	$(ASM86) $*
	@test -f $@

%.bin: %.h86
	$(H862BIN) $< $@

# bin2asm is already provided on PATH; labels belong to the including file.
%.inc: %.bin
	$(BIN2ASM) -m -f $@ $<
	unix2dos $@

# Keep temporary files and interpreter caches out of the source tree.
test: all
	mkdir -p tests/work
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	export TMPDIR="$(CURDIR)/tests/work" PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0; \
	test "$$(wc -c < bootsect.bin)" -eq 147; \
	test "$$(wc -c < loader.bin)" -le 1792; \
	cmdinfo dskmaint.cmd; \
	python3 -B tests/test_live.py

clean:
	$(RM) -r tests/work
	rm -f *.cmd *.obj *.h86 *.lst *.sym *.log *.bin.boot *.mp? *.lnk
	rm -f $(IMAGES) $(INCS)
