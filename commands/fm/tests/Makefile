# All generated test files stay under work/. The parent owns FM.CMD.
CC=cc
HOSTFLAGS=-DHOST_TEST -std=c89 -Wall -Wextra -Werror -Wno-unused-parameter -Wno-deprecated-non-prototype
HOSTS=spawntst backostst backtest screentst printtst runostst runtest mutatest \
    laytest keytest cfgtest metatest copyfst copytest browtest viewtest typetest fstest
PROGRAMS=$(addprefix work/,$(HOSTS))
SYMBOLS=$(patsubst ../%.c,work/%.nm,$(wildcard ../*.c))
FM_CMD ?= ../fm.cmd
FM_MEDIA ?= ../../../media
FM_ORDER ?= ../../../tools/pack_floppy_order.py
KERNEL ?= ../../../kernel/tests/work
IMAGES = $(KERNEL)/os.img $(wildcard $(KERNEL)/os-native.img)
BANNER ?= ../../../tests/banner.txt
BLANK ?= $(KERNEL)/blank.raw
CPMCP=cpmcp -f ccpm86-320

.PHONY: all test clean
.DELETE_ON_ERROR:
all: $(PROGRAMS) $(SYMBOLS)

work/viewtest: views.c ../view.c ../model.c ../fm.h
work/typetest: type.c ../type.c ../type.h ../location.h ../fm.h
work/fstest: fsnative.c ../fsnative.c ../mutate.c ../fsnative.h ../copy.h ../mutate.h ../location.h ../fm.h
work/browtest: browser.c ../browser.c ../locpick.c ../type.c ../metadata.c ../copy.c ../backup.c \
    ../mutate.c ../print.c ../run.c ../ui.c ../model.c ../control.c ../fm.h ../browser.h ../location.h \
    ../locpick.h ../type.h ../copy.h ../backup.h ../mutate.h ../print.h ../run.h ../config.h
work/copytest: copy.c ../copy.c ../copy.h ../location.h ../fm.h
work/copyfst: copyfs.c ../fsnative.c ../mutate.c ../fsnative.h ../copy.h ../mutate.h ../location.h ../fm.h
work/metatest: metadata.c ../metadata.c ../location.h ../fm.h
work/cfgtest: config.c ../config.c ../ui.c ../model.c ../config.h ../location.h ../fm.h
work/keytest: keys.c ../keys.c ../fm.h
work/laytest: layout.c ../config.c ../ui.c ../model.c ../view.c ../control.c ../canvas.c ../fm.h ../config.h
work/mutatest: mutation.c ../mutate.c ../mutate.h ../location.h ../fm.h
work/runtest: run.c ../run.c ../run.h ../location.h ../fm.h
work/runostst: runos.c ../runos.c ../runos.h ../spawn.h ../fsnative.h
work/printtst: print.c ../print.c ../print.h ../location.h ../fm.h
work/screentst: screen.c ../native.c ../keys.c ../fm.h
work/backtest: backup.c ../backup.c ../backup.h ../mutate.c
work/backostst: backos.c ../backupos.c ../backup.h ../fsnative.h
work/spawntst: spawn.c ../spawn.c ../spawn.h

$(PROGRAMS): Makefile | work
	$(CC) $(HOSTFLAGS) -I.. $(filter %.c,$^) -o $@

work:
	mkdir -p work

# Check dependencies in the objects compiled from the current host adapters.
work/%.nm: ../%.c $(wildcard ../*.h) Makefile | work
	$(CC) -DHOST_TEST -std=c89 -Werror -Wstrict-prototypes -Wold-style-definition -c $< -o work/$*.o
	nm -g work/$*.o > $@

# A is a private kernel copy. B contains only this FM and two data files.
test: all $(IMAGES) $(KERNEL)/pce.cfg $(BLANK) $(BANNER)
	@set -e; for program in $(PROGRAMS); do echo "$$program"; ./$$program; done
	python3 -B test_arch.py
	cp "$(BLANK)" work/data.raw
	cp $(FM_MEDIA)/diskdefs work/
	python3 -B test_fixtures.py
	cd work && $(CPMCP) data.raw "$(abspath $(FM_CMD))" 0:FM.CMD
	cd work && $(CPMCP) data.raw file.dat large.dat 0:
	cd work && $(CPMCP) data.raw 0:FM.CMD loaded.cmd
	cmp "$(FM_CMD)" work/loaded.cmd
	python3 -B $(FM_ORDER) twist work/data.raw work/seed.img
	cp $(KERNEL)/pce.cfg work/test.cfg
	@set -e; for image in $(IMAGES); do \
	    echo "FM: $$image"; \
	    cp "$$image" work/os.img; \
	    cp work/seed.img work/data.img; \
	    python3 -B test_check.py $(BANNER); \
	    python3 -B $(FM_ORDER) untwist work/data.img work/saved.raw; \
	    (cd work && cpmls -f ccpm86-320 saved.raw > files.txt); \
	    tr '[:lower:]' '[:upper:]' < work/files.txt | tr -s '[:space:]' '\n' | diff files.txt -; \
	    (cd work && $(CPMCP) saved.raw 0:NEW.DAT renamed.dat && cmp file.dat renamed.dat); \
	    (cd work && $(CPMCP) saved.raw 4:FILE.DAT copied.dat && cmp file.dat copied.dat); \
	    (cd work && $(CPMCP) saved.raw 0:LARGE.DAT saved.dat && cmp large.dat saved.dat); \
	done
	@echo "FM passed (18 host programs, dependency checks and PCE file operations)"

clean:
	$(RM) -r work
