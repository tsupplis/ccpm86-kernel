# Build CON and the RSPs before assembling both system images.
SUBDIRS=con rsp1 rsp2 rsp3 sysgen
BOOT ?= ../commands/dskmaint/bootsect.bin
LOADER ?= ../commands/dskmaint/loader.bin
GEOMETRY ?= ../media/diskdefs
TOOLS ?= ../tools
WORK=tests/work
IMAGES=$(WORK)/pc.img $(WORK)/native.img

.PHONY: all test clean
.DELETE_ON_ERROR:
all:
	@set -e; for d in $(SUBDIRS); do $(MAKE) -C $$d all; done
	$(MAKE) $(IMAGES) $(WORK)/blank.img

# Only disposable copies of these images may be used for a test.
$(WORK)/blank.raw: $(BOOT) $(LOADER) $(GEOMETRY) Makefile \
		$(TOOLS)/pack_floppy_320.py $(TOOLS)/pack_media.py
	mkdir -p $(WORK)
	python3 -B $(TOOLS)/pack_floppy_320.py $@ --format ccpm86-320 --boot $(BOOT) --loader $(LOADER)

$(WORK)/pc.img: sysgen/ccpm.sys
$(WORK)/native.img: sysgen/ccpm-native.sys
$(IMAGES): $(WORK)/blank.raw $(TOOLS)/pack_floppy_order.py Makefile
	cp $(WORK)/blank.raw $@.raw
	cd $(dir $(GEOMETRY)) && cpmcp -f ccpm86-320 "$(CURDIR)/$@.raw" "$(CURDIR)/$(filter %.sys,$^)" 0:CCPM.SYS
	python3 -B $(TOOLS)/pack_floppy_order.py twist $@.raw $@
	$(RM) $@.raw

$(WORK)/blank.img: $(WORK)/blank.raw $(TOOLS)/pack_floppy_order.py
	python3 -B $(TOOLS)/pack_floppy_order.py twist $< $@

test: all
	@set -e; for d in $(SUBDIRS); do \
		echo "Testing kernel/$$d"; \
		$(MAKE) -C $$d test; \
	done
	@set -e; for image in $(IMAGES) $(WORK)/blank.img; do \
		test "$$(wc -c < $$image)" -eq 327680 || { echo "$$image: expected 320 KiB"; exit 1; }; \
	done

clean:
	@set -e; for d in $(SUBDIRS); do $(MAKE) -C $$d clean; done
	$(RM) $(IMAGES) $(addsuffix .raw,$(IMAGES)) $(WORK)/blank.raw $(WORK)/blank.img
