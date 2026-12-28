# FM — native Aztec build, component tests in tests/.
.PHONY: all test clean
.DELETE_ON_ERROR:
.NOTPARALLEL:
ACC=aztec43_acc
CMDINFO=cmdinfo
# CP/M-86 small model, 8086 instructions, size optimisation; no math library.
CFLAGS=-target=cpm86 -Osize
OBJECTS=main.o ui.o model.o view.o control.o canvas.o native.o keys.o config.o browser.o locpick.o type.o metadata.o copy.o backup.o backupos.o mutate.o print.o run.o runos.o spawn.o spawnos.o fsnative.o fsmap.o xios.o

all: fm.cmd

fm.cmd: $(OBJECTS) Makefile
	$(ACC) $(CFLAGS) -o $@ $(OBJECTS)
	$(CMDINFO) $@

# Native adapters use Aztec assembler syntax and trailing-underscore symbols.
%.o: %.asm Makefile
	$(ACC) $(CFLAGS) -c $<

%.o: %.c fm.h location.h type.h fsnative.h browser.h locpick.h copy.h backup.h mutate.h config.h print.h run.h runos.h spawn.h Makefile
	$(ACC) $(CFLAGS) -c $<

test: all
	@result=0; \
	$(MAKE) -C tests && $(MAKE) -C tests test || result=$$?; \
	$(MAKE) -C tests clean || exit 1; \
	exit $$result

clean:
	$(MAKE) -C tests clean
	$(RM) *.o *.obj *.cmd *.log *.sym *.map *.mp?
