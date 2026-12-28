# Run every CPU on each boot image published by the kernel. The integration
# copies in work/ include the guest commands. Every PCE run gets private disks.
RUN80_IMAGES = $(KERNEL)/os.img $(wildcard $(KERNEL)/os-native.img)
RUN80_BOOTS = $(addprefix work/,$(notdir $(RUN80_IMAGES)))
RUN80_CPUS = 8088 v20 v30
RUN80_RESULTS = $(addprefix work/816-,$(addsuffix .ok,$(RUN80_CPUS)))

$(RUN80_RESULTS): work/816-%.ok: FORCE $(RUN80_BOOTS) $(KERNEL)/pce.cfg $(KERNEL)/blank.raw \
    $(RUN80_GUEST) $(RUN80_INPUTS) $(wildcard 816/*.asm 816/*.a86) \
    ../commands/run80/run80.cmd $(ASSETS)/diskdefs $(ORDER) Makefile 816/run80.mk 816/test_pce.py
	@set -e; for image in $(RUN80_BOOTS); do \
	    echo "RUN80: $$image on $*"; \
	    $(PYTHON) $(RUN80_GUEST) --pce "$(PCE)" --cpu "$*" --kernel "$(KERNEL)" --image "$$image"; \
	done
	touch $@

work/processors.ok: $(RUN80_RESULTS)
	touch $@
