CC=aztec43_acc
CFLAGS=-target=cpm86 -Ospeed -squeeze
OBJECTS=initdir.o ccpm.o xios.o

.PHONY: all test clean
.DELETE_ON_ERROR:
all: initdir.cmd

initdir.cmd: $(OBJECTS)
	$(CC) -target=cpm86 -o $@ $(OBJECTS)

%.o: %.c disk.h Makefile
	$(CC) $(CFLAGS) -c -o $@ $<

%.o: %.asm Makefile
	$(CC) -target=cpm86 -c -o $@ $<

# Keep temporary files and interpreter caches out of the source tree.
test: all
	mkdir -p tests/work
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	export TMPDIR="$(CURDIR)/tests/work" PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0; \
	python3 -B tests/test_fault.py; \
	python3 -B tests/test_layout.py; \
	python3 -B tests/test_backend.py; \
	python3 -B tests/test_check.py

clean:
	$(RM) -r tests/work
	$(RM) $(OBJECTS) initdir.cmd
