# Shared integration rules. The including Makefile owns the guest inputs.
KERNEL ?= ../kernel/tests/work
COMMANDS ?= ../commands
ASSETS ?= ../media
ORDER ?= ../tools/pack_floppy_order.py
PCE ?= pce-ibmpc
PYTHON = python3 -B
export TMPDIR=$(CURDIR)/work
export PYTHONDONTWRITEBYTECODE=1
export PYTHONOPTIMIZE=0

.PHONY: FORCE
.DELETE_ON_ERROR:
all: $(FIXTURES)

work:
	mkdir -p work

# A receipt records completion during this invocation only. The root cleans
# work after both success and failure. Direct invocations can use make clean.
SHARED = work/processors.ok work/graphics_unit.ok work/graphics.ok work/exe_header.ok \
         work/option_combinations.ok work/wmenu.ok work/disks.ok
FORCE:
$(RESULTS) $(SHARED): FORCE
work/%.ok: test_%.py work/os.img work/data.img
	$(PYTHON) $<
	touch $@

include 816/run80.mk

work/%.cmd: %.a86 Makefile integration.mk | work
	cp $< work/
	unix2dos work/$<
	cd work && cpm86_asm86 $<
	grep -E 'NUMBER OF ERRORS: +0\.' work/$*.lst
	cd work && cpm86_gencmd $*

# Validate the linked XIOS in emu2 before booting the display fixtures.
work/graphics_unit.ok: test_graphics_unit.py ../kernel/con/xios.con $(VIDEO_SYMBOLS) | work
	$(PYTHON) $< $(VIDEO_PROFILE)
	touch $@

# Separate directories keep concurrent adapter runs from sharing a writable disk.
VIDEO = ../kernel/rsp3/tests
GRAPHICS = $(addprefix work/graphics-,vga ega cga egamono hgc mda)
TEXT40 = $(addprefix work/text40-,cga ega vga)
HERCULES = work/hercules-hgc work/hercules-mda
NATIVE40 = $(if $(wildcard $(KERNEL)/os-native.img),$(addprefix work/text40native-,cga ega vga))
DISPLAYS = $(GRAPHICS) $(TEXT40) $(HERCULES) $(NATIVE40)
VIDEO_FLAGS_ega = -DEGA
VIDEO_FLAGS_egamono = -DEGAMONO -DEGA
VIDEO_FLAGS_cga = -DCGA
VIDEO_FLAGS_hgc = -DHGC
VIDEO_FLAGS_mda = -DMDA

$(GRAPHICS): $(VIDEO)/graphics.asm
$(TEXT40): $(VIDEO)/text40.asm
$(HERCULES): $(VIDEO)/hercules.asm
ifneq ($(NATIVE40),)
$(NATIVE40): $(VIDEO)/text40native.asm $(KERNEL)/os-native.img
$(HERCULES): $(KERNEL)/os-native.img
endif
$(GRAPHICS) $(TEXT40): BOOT = $(KERNEL)/os.img
$(HERCULES) $(NATIVE40): BOOT = $(or $(wildcard $(KERNEL)/os-native.img),$(KERNEL)/os.img)
$(GRAPHICS) $(TEXT40): EXT = com
$(HERCULES) $(NATIVE40): EXT = cmd
$(DISPLAYS): ADAPTER = $(lastword $(subst -, ,$(@F)))
$(DISPLAYS): FORCE work/graphics_unit.ok test_graphics.py $(KERNEL)/os.img $(KERNEL)/pce.cfg \
             $(KERNEL)/blank.raw $(ORDER) $(ASSETS)/diskdefs
	mkdir -p $@
	nasm -f bin $(filter %.asm,$^) $(VIDEO_FLAGS_$(ADAPTER)) $(VIDEO_FLAGS) -o $@/graphics.$(EXT)
	cp $(KERNEL)/blank.raw $@/data.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/$@/data.raw $(CURDIR)/$@/graphics.$(EXT) 0:
	$(PYTHON) $(ORDER) twist $@/data.raw $@/data.img
	$(PYTHON) test_graphics.py $(ADAPTER) $(basename $(notdir $(filter %.asm,$^))) \
	    --image $(BOOT) --data $@/data.img --config $(KERNEL)/pce.cfg --pce "$(PCE)"

work/graphics.ok: $(DISPLAYS)
	touch $@

# Each EXE batch includes a control COM to verify that the shell recovered.
work/exe_header.ok: test_exe_header.py $(VIDEO)/exe_header.asm $(KERNEL)/os.img \
                    $(KERNEL)/blank.raw $(KERNEL)/pce.cfg $(ORDER) $(ASSETS)/diskdefs | work
	@set -e; for first in 0 3 6 9 12 15 $(EXE_EXTRA); do \
	    $(PYTHON) test_exe_header.py --kernel "$(KERNEL)" --pce "$(PCE)" \
	        --start $$first --load-error "$(LOAD_ERROR)"; \
	done
	touch $@

work/option_combinations.ok: test_option_combinations.py $(KERNEL)/os.img $(KERNEL)/pce.cfg \
    $(KERNEL)/blank.raw $(ORDER) $(ASSETS)/diskdefs $(COMMANDS)/dir/dir.cmd \
    $(COMMANDS)/sdir/sdir.cmd $(COMMANDS)/type/type.cmd | work
	$(PYTHON) test_option_combinations.py --kernel "$(KERNEL)" --pce "$(PCE)" $(DIR_OPTIONS)
	touch $@

work/wmenu.ok: test_wmenu.py $(MENU_BOOTS) $(MENU_DATA) $(KERNEL)/pce.cfg
	@set -e; for image in $(MENU_BOOTS); do \
	    $(PYTHON) test_wmenu.py --image "$$image" --data $(MENU_DATA) \
	        --config $(KERNEL)/pce.cfg --pce "$(PCE)" $(MENU_OPTIONS); \
	done
	touch $@

clean:
	$(RM) -r work

# Compare the two actual physical disks after the guest utilities exit.
DISK_TESTS = $(addprefix work/disk-,$(DISK_SIZES))
$(DISK_TESTS): work/disk-%: FORCE test_disk_commands_live.py $(KERNEL)/os.img \
    $(KERNEL)/pce.cfg $(ORDER) $(ASSETS)/diskdefs $(COMMANDS)/disk/dcopy.cmd \
    $(COMMANDS)/disk/dcomp.cmd $(DISK_INPUTS)
	mkdir -p $@
	$(PYTHON) test_disk_commands_live.py $(DISK_GEOMETRY) $* --output $@ \
	    --kernel "$(KERNEL)" --pce "$(PCE)"
	grep -F 'Copy complete' $@/dcopy.txt
	grep -F 'Diskettes compare ok' $@/dcomp.txt
	cmp $@/os.img $@/data.img

work/disks.ok: $(DISK_TESTS)
	touch $@
