# Build in dependency order. Only the independent test suites can run in parallel.
SUBDIRS=ver tod asm86 ddt86 submit chset initdir pip era sdir ed \
    set show date gencmd dir ren vcmode type help helphlp systat \
    genccpm asm80 hexcom dredix sysdisk run80 runz80 setdef dskmaint dform disk putget \
    function batch hdmaint print setup config window chkcpmfs stop fm
TEST_ONLY=gendef initdir.pli

.PHONY: all test clean
.DELETE_ON_ERROR:

all clean:
	set -e; for d in $(SUBDIRS); do \
		$(MAKE) -C $$d $@; \
	done

# Exercise tools and alternate implementations without adding them to the release.
SUITES = $(addsuffix /tests,$(SUBDIRS) $(TEST_ONLY))
.PHONY: $(SUITES)
test: $(SUITES)
$(SUITES):
	@echo "Testing commands/$(@D)"
	$(MAKE) -C $(@D) test
	@echo "Passed commands/$(@D)"
