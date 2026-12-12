CC=aztec43_acc
CFLAGS=-target=cpm86 -Ospeed -squeeze
OBJECTS=initdir.o ccpm.o xios.o

.PHONY: all clean check check-unit
.DELETE_ON_ERROR:
all: initdir.cmd

initdir.cmd: $(OBJECTS)
	$(CC) -target=cpm86 -o $@ $(OBJECTS)

%.o: %.c disk.h Makefile
	$(CC) $(CFLAGS) -c -o $@ $<

%.o: %.asm Makefile
	$(CC) -target=cpm86 -c -o $@ $<

check-unit:
	python3 test/fault.py
	python3 test/layout.py
	python3 test/backend.py

check: all check-unit
	python3 test/check.py

clean:
	$(RM) $(OBJECTS) initdir.cmd
