KERNEL ?= ../../../kernel/tests/work
IMAGES = $(KERNEL)/os.img $(wildcard $(KERNEL)/os-native.img)
CASES = ../../../tests/test_window.py $(wildcard ../../../tests/test_window_color.py)
ORDER ?= ../../../tools/pack_floppy_order.py
HOSTCC=cc
CC=aztec43_acc
OBJECTS=../command.o ../start.o ../win.o ../format.o ../xios.o
.PHONY: all test clean
.DELETE_ON_ERROR:
all: work/hostcheck work/livetest.cmd

work/hostcheck: ../win.c ../command.c hostcheck.c ../win.h Makefile
	mkdir -p work
	$(HOSTCC) -I.. -std=gnu89 -DHOST_TEST -Wno-int-conversion -Wno-deprecated-non-prototype $(filter %.c,$^) -o $@

work/livetest.o: livetest.c ../win.h Makefile
	mkdir -p work
	cd .. && $(CC) -target=cpm86 -Ospeed -squeeze -I. -c -o tests/$@ tests/$<

work/livetest.cmd: work/livetest.o $(OBJECTS)
	cd .. && $(CC) -target=cpm86 -Wl,-S800 -Wl,-X80 -o tests/$@ tests/$< $(notdir $(OBJECTS))

test: all $(IMAGES) $(CASES)
	cmdinfo ../window.cmd
	cmdinfo ../wmenu.cmd
	cmdinfo work/livetest.cmd
	./work/hostcheck
	cp $(KERNEL)/blank.raw work/guest.raw
	cp ../../../media/diskdefs work/
	cd work && cpmcp -f ccpm86-320 guest.raw livetest.cmd 0:
	python3 -B $(ORDER) twist work/guest.raw work/guest.img
	@set -e; export TMPDIR="$(CURDIR)/work" PYTHONOPTIMIZE=0; \
	for image in $(IMAGES); do \
	    echo "WINDOW: $$image"; \
	    for script in $(CASES); do python3 -B "$$script" "$$image"; done; \
	done

clean:
	$(RM) -r work
