PYTHON ?= python3
FORMAT = ccpm86-320
TWIST = $(PYTHON) ../tools/pack_floppy_order.py
CPMCP = cpmcp -f $(FORMAT)

.PHONY: all test clean
.DELETE_ON_ERROR:
SMALL_IMAGES = ccpm86.img ccpmtools.img ccpmext.img ccpmdev.img ccpmmaint.img ccpmnative.img ccpmdos.img
LARGE_IMAGES = ccpm86-1440.img ccpmnative-1440.img ccpmdev-1440.img
IMAGES = $(SMALL_IMAGES) $(LARGE_IMAGES)
all: boottrack.bin $(IMAGES)

SYSTEM_COMMANDS = ../commands/ver/ver.cmd ../commands/chset/chset.cmd ../commands/date/date.cmd \
    ../commands/era/era.cmd \
    ../commands/help/help.cmd ../commands/helphlp/help.hlp \
    ../commands/ed/ed.cmd ../commands/ren/ren.cmd \
    ../commands/sdir/sdir.cmd ../commands/set/set.cmd ../commands/show/show.cmd \
    ../commands/submit/submit.cmd \
    ../commands/type/type.cmd \
    ../commands/sysdisk/sysdisk.cmd \
    ../commands/run80/run80.cmd ../commands/setdef/setdef.cmd ../commands/batch/batch.cmd

# These utilities ship on the tools disk for the 320 KiB PC-MODE edition.
PC_TOOLS = ../commands/ver/ver.cmd ../commands/ren/ren.cmd ../commands/run80/run80.cmd
PC_SYSTEM_COMMANDS = $(filter-out $(PC_TOOLS),$(SYSTEM_COMMANDS))

# Remaining original system utilities are selected explicitly.
BASE_SYSTEM_COMMANDS = ../base/pcetime.cmd

WINDOW_COMMANDS = ../commands/window/window.cmd ../commands/window/wmenu.cmd
WINDOW_SAMPLES = ../base/carddeck.sub ../base/clear.sub \
    ../base/glass.sub ../base/wordproc.sub

RUNZ80 = ../commands/runz80/runz80.cmd

TOOLS_COMMANDS = $(RUNZ80) $(PC_TOOLS) ../commands/stop/stop.cmd ../commands/asm86/asm86.cmd ../commands/ddt86/ddt86.cmd \
    ../commands/gencmd/gencmd.cmd ../commands/genccpm/genccpm.cmd \
    ../commands/print/print.cmd ../commands/vcmode/vcmode.cmd \
    ../commands/tod/tod.cmd ../commands/era/eraq.cmd \
    ../commands/chkcpmfs/chkcpmfs.cmd \
    $(WINDOW_COMMANDS) $(WINDOW_SAMPLES)

# Extension disk: console redirection, DREDIX, FM and system status.
EXT_COMMANDS = ../commands/dir/dir.cmd ../commands/putget/put.cmd ../commands/putget/get.cmd \
    ../commands/putget/rdr.cmd ../commands/dredix/dredix.cmd \
    ../commands/dredix/help.edx ../commands/dredix/lsn.edx ../commands/fm/fm.cmd \
    ../commands/systat/systat.cmd

MAINT_COMMANDS = ../commands/date/date.cmd ../commands/dskmaint/dskmaint.cmd ../commands/dform/dform.cmd \
    ../commands/disk/dcopy.cmd ../commands/disk/dcomp.cmd \
    ../commands/hdmaint/hdmaint.cmd ../commands/initdir/initdir.cmd ../commands/tod/tod.cmd \
    ../commands/config/config.cmd ../commands/function/function.cmd ../commands/setup/setup.cmd ../commands/stop/stop.cmd

# Native and DOS development tools each occupy a data-only disk.
DEV_COMMANDS = ../dev/rasm86.cmd ../dev/link86.cmd ../dev/lib86.cmd \
    ../dev/xref86.cmd ../dev/sid86.cmd ../dev/cbas86.cmd ../dev/crun86.cmd \
    ../dev/pbasic.cmd ../dev/mbasic.cmd ../commands/asm80/asm80.cmd \
    ../commands/hexcom/hexcom.cmd

DOS_COMMANDS = ../dev/exe2bin.exe \
    ../dev/mslib.exe ../dev/mslink.exe ../dev/msmasm.exe ../dev/mbasic.com

# Commands and kernel are built by the top-level Makefile.
# This Makefile packages their outputs.

# Approved exception B15. Media may invoke DSKMAINT to refresh its
# bootsect.bin and loader.bin. Media owns the assembled boot track.
../commands/dskmaint/bootsect.bin: ../commands/dskmaint/bootsect.a86 ../commands/dskmaint/Makefile
	$(MAKE) -C ../commands/dskmaint bootsect.bin

../commands/dskmaint/loader.bin: ../commands/dskmaint/loader.a86 ../commands/dskmaint/Makefile
	$(MAKE) -C ../commands/dskmaint loader.bin

# Format one empty image per geometry. Each disk recipe populates its own copy.
BOOT = ../commands/dskmaint/bootsect.bin
LOADER = ../commands/dskmaint/loader.bin
PACK = $(PYTHON) -B ../tools/pack_media.py
MEDIA_INPUTS = Makefile diskdefs ../tools/pack_media.py $(BOOT) $(LOADER)

blank320.tmp: $(MEDIA_INPUTS) ../tools/pack_floppy_320.py
	$(PACK) blank $@ --size 320
	mkfs.cpm -f ccpm86-320 $@
	$(PYTHON) -B ../tools/pack_floppy_320.py $@ --formatted --format ccpm86-320 \
	    --boot $(BOOT) --loader $(LOADER) --label "CCPM86  31"

blank1440.tmp: blank%.tmp: $(MEDIA_INPUTS)
	$(PACK) blank $@ --size $*
	mkfs.cpm -f cpm86-$* $@
	$(PACK) install $@ --size $* --boot $(BOOT) --loader $(LOADER)

boottrack.bin: $(BOOT) $(LOADER) ../tools/pack_media.py Makefile
	test "$$(wc -c < $(BOOT))" -eq 147
	$(PACK) track $@ --size 320 --boot $(BOOT) --loader $(LOADER)

# On-demand empty physical fixture for existing tests.
ccpm86base.img: blank320.tmp ../tools/pack_floppy_order.py Makefile
	cp blank320.tmp $@.logical.tmp
	$(TWIST) twist $@.logical.tmp $@
	$(RM) $@.logical.tmp

ccpm86.img: blank320.tmp ../tools/pack_floppy_order.py startup.0 ../kernel/sysgen/ccpm.sys $(PC_SYSTEM_COMMANDS) $(BASE_SYSTEM_COMMANDS) ../commands/pip/pip4.cmd Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp ../kernel/sysgen/ccpm.sys startup.0 $(PC_SYSTEM_COMMANDS) $(BASE_SYSTEM_COMMANDS) 0:
	$(CPMCP) $@.logical.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmls -F -f $(FORMAT) $@.logical.tmp '0:*.*'
	# System-disk fallback only finds interpreters marked SYS.
	cpmchattr -f $(FORMAT) $@.logical.tmp s 0:BATCH.CMD
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

ccpmtools.img: blank320.tmp ../tools/pack_floppy_order.py $(TOOLS_COMMANDS) ../commands/pip/pip4.cmd Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp $(TOOLS_COMMANDS) 0:
	$(CPMCP) $@.logical.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmls -F -f $(FORMAT) $@.logical.tmp '0:*.*'
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

ccpmext.img: blank320.tmp ../tools/pack_floppy_order.py $(EXT_COMMANDS) ../commands/pip/pip4.cmd Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp $(EXT_COMMANDS) 0:
	$(CPMCP) $@.logical.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmls -F -f $(FORMAT) $@.logical.tmp '0:*.*'
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

ccpmdev.img: blank320.tmp ../tools/pack_floppy_order.py $(DEV_COMMANDS) Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp $(DEV_COMMANDS) 0:
	cpmls -F -f $(FORMAT) $@.logical.tmp '0:*.*'
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

ccpmmaint.img: blank320.tmp ../tools/pack_floppy_order.py startup.0 ../kernel/sysgen/ccpm.sys $(MAINT_COMMANDS) ../commands/pip/pip4.cmd Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp ../kernel/sysgen/ccpm.sys startup.0 $(MAINT_COMMANDS) 0:
	$(CPMCP) $@.logical.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmls -F -f $(FORMAT) $@.logical.tmp '0:*.*'
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

# Alternative native TMP system, installed under the normal boot filename.
ccpmnative.img: blank320.tmp ../tools/pack_floppy_order.py startup.0 ../kernel/sysgen/ccpm-native.sys $(SYSTEM_COMMANDS) $(BASE_SYSTEM_COMMANDS) ../commands/pip/pip4.cmd Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp ../kernel/sysgen/ccpm-native.sys 0:CCPM.SYS
	$(CPMCP) $@.logical.tmp startup.0 $(SYSTEM_COMMANDS) $(BASE_SYSTEM_COMMANDS) 0:
	$(CPMCP) $@.logical.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	# System-disk fallback only finds interpreters marked SYS.
	cpmchattr -f $(FORMAT) $@.logical.tmp s 0:BATCH.CMD
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

ccpmdos.img: blank320.tmp ../tools/pack_floppy_order.py $(DOS_COMMANDS) Makefile
	cp blank320.tmp $@.logical.tmp
	$(CPMCP) $@.logical.tmp $(DOS_COMMANDS) 0:
	$(TWIST) twist $@.logical.tmp $@.tmp
	mv $@.tmp $@
	$(RM) $@.logical.tmp

ccpmtest.img: blank320.tmp ../tools/pack_floppy_order.py
	cp blank320.tmp $@.logical.tmp
	$(TWIST) twist $@.logical.tmp $@
	$(RM) $@.logical.tmp

# Consolidated high-density payloads. DOS BASIC remains on ccpmdos.img.
LARGE_COMMANDS = ../commands/chset/chset.cmd ../commands/date/date.cmd ../commands/era/era.cmd \
    ../commands/help/help.cmd ../commands/helphlp/help.hlp ../commands/ed/ed.cmd \
    ../commands/ren/ren.cmd ../commands/sdir/sdir.cmd ../commands/set/set.cmd \
    ../commands/show/show.cmd ../commands/submit/submit.cmd ../commands/type/type.cmd \
    ../commands/sysdisk/sysdisk.cmd ../commands/run80/run80.cmd ../commands/setdef/setdef.cmd ../commands/batch/batch.cmd \
    ../base/pcetime.cmd ../commands/stop/stop.cmd ../commands/asm86/asm86.cmd \
    ../commands/ddt86/ddt86.cmd ../commands/gencmd/gencmd.cmd ../commands/genccpm/genccpm.cmd \
    ../commands/print/print.cmd ../commands/vcmode/vcmode.cmd ../commands/tod/tod.cmd \
    ../commands/era/eraq.cmd ../commands/chkcpmfs/chkcpmfs.cmd ../commands/window/window.cmd \
    ../commands/window/wmenu.cmd ../base/carddeck.sub ../base/clear.sub \
    ../base/glass.sub ../base/wordproc.sub ../commands/dir/dir.cmd ../commands/putget/put.cmd \
    ../commands/putget/get.cmd ../commands/putget/rdr.cmd ../commands/dredix/dredix.cmd \
    ../commands/dredix/help.edx ../commands/dredix/lsn.edx ../commands/fm/fm.cmd \
    ../commands/systat/systat.cmd ../commands/dskmaint/dskmaint.cmd ../commands/dform/dform.cmd \
    ../commands/disk/dcopy.cmd ../commands/disk/dcomp.cmd ../commands/hdmaint/hdmaint.cmd \
    ../commands/initdir/initdir.cmd ../commands/config/config.cmd ../commands/function/function.cmd \
    ../commands/setup/setup.cmd ../dev/rasm86.cmd ../dev/link86.cmd \
    ../dev/lib86.cmd ../dev/xref86.cmd ../dev/sid86.cmd \
    ../dev/cbas86.cmd ../dev/crun86.cmd ../dev/pbasic.cmd \
    ../dev/mbasic.cmd ../commands/asm80/asm80.cmd ../commands/hexcom/hexcom.cmd
LARGE_DOS_COMMANDS = ../dev/exe2bin.exe ../dev/mslib.exe ../dev/mslink.exe ../dev/msmasm.exe

# Native 1.44MB physical images: libdsk maps head order; no 320K twist.
ccpm86-1440.img: ../kernel/sysgen/ccpm.sys $(LARGE_COMMANDS) $(LARGE_DOS_COMMANDS) startup.0 ../commands/pip/pip4.cmd blank1440.tmp Makefile
	cp blank1440.tmp $@.tmp
	cpmcp -T raw -f cpm86-1440 $@.tmp ../kernel/sysgen/ccpm.sys 0:CCPM.SYS
	cpmcp -T raw -f cpm86-1440 $@.tmp $(LARGE_COMMANDS) $(LARGE_DOS_COMMANDS) startup.0 0:
	cpmcp -T raw -f cpm86-1440 $@.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmchattr -T raw -f cpm86-1440 $@.tmp s 0:BATCH.CMD
	cpmls -T raw -F -f cpm86-1440 $@.tmp '0:*.*'
	mv $@.tmp $@

ccpmnative-1440.img: ../kernel/sysgen/ccpm-native.sys ../commands/ver/ver.cmd $(RUNZ80) $(LARGE_COMMANDS) startup.0 ../commands/pip/pip4.cmd blank1440.tmp Makefile
	cp blank1440.tmp $@.tmp
	cpmcp -T raw -f cpm86-1440 $@.tmp ../kernel/sysgen/ccpm-native.sys 0:CCPM.SYS
	cpmcp -T raw -f cpm86-1440 $@.tmp ../commands/ver/ver.cmd $(RUNZ80) $(LARGE_COMMANDS) startup.0 0:
	cpmcp -T raw -f cpm86-1440 $@.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmchattr -T raw -f cpm86-1440 $@.tmp s 0:BATCH.CMD
	cpmls -T raw -F -f cpm86-1440 $@.tmp '0:*.*'
	mv $@.tmp $@


# Development companion: native and DOS toolchains, deliberately no MBASIC.
DEV1440_COMMANDS = ../commands/ver/ver.cmd $(RUNZ80) ../dev/rasm86.cmd ../dev/link86.cmd ../dev/lib86.cmd \
    ../dev/xref86.cmd ../dev/sid86.cmd ../dev/cbas86.cmd ../dev/crun86.cmd \
    ../dev/pbasic.cmd ../dev/exe2bin.exe ../dev/mslib.exe ../dev/mslink.exe \
    ../dev/msmasm.exe ../commands/asm80/asm80.cmd ../commands/asm86/asm86.cmd \
    ../commands/ddt86/ddt86.cmd ../commands/gencmd/gencmd.cmd \
    ../commands/hexcom/hexcom.cmd ../commands/genccpm/genccpm.cmd \
    ../commands/ed/ed.cmd ../commands/submit/submit.cmd

ccpmdev-1440.img: $(DEV1440_COMMANDS) ../commands/pip/pip4.cmd blank1440.tmp Makefile
	cp blank1440.tmp $@.tmp
	cpmcp -T raw -f cpm86-1440 $@.tmp $(DEV1440_COMMANDS) 0:
	cpmcp -T raw -f cpm86-1440 $@.tmp ../commands/pip/pip4.cmd 0:PIP.CMD
	cpmls -T raw -F -f cpm86-1440 $@.tmp '0:*.*'
	mv $@.tmp $@

# CP/M 3 can preserve the byte count in the final 128-byte record. Check
# the exact number of records and the permitted NUL / Ctrl-Z padding.
test: all
	mkdir -p tests/work
	@set -e; trap '$(RM) -r tests/work' EXIT; \
	export TMPDIR="$(CURDIR)/tests/work" PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0; \
	for image in $(IMAGES); do \
	    echo "Verifying $$image"; \
	    case $$image in \
	        ccpm86.img) sources='../kernel/sysgen/ccpm.sys startup.0 $(PC_SYSTEM_COMMANDS) $(BASE_SYSTEM_COMMANDS)' ;; \
	        ccpmtools.img) sources='$(TOOLS_COMMANDS)' ;; \
	        ccpmext.img) sources='$(EXT_COMMANDS)' ;; \
	        ccpmdev.img) sources='$(DEV_COMMANDS)' ;; \
	        ccpmdos.img) sources='$(DOS_COMMANDS)' ;; \
	        ccpmnative.img) sources='../kernel/sysgen/ccpm-native.sys startup.0 $(SYSTEM_COMMANDS) $(BASE_SYSTEM_COMMANDS)' ;; \
	        ccpmmaint.img) sources='../kernel/sysgen/ccpm.sys startup.0 $(MAINT_COMMANDS)' ;; \
	        ccpmdev-1440.img) sources='$(DEV1440_COMMANDS)' ;; \
	        ccpm86-1440.img) sources='../kernel/sysgen/ccpm.sys $(LARGE_COMMANDS) $(LARGE_DOS_COMMANDS) startup.0' ;; \
	        ccpmnative-1440.img) sources='../kernel/sysgen/ccpm-native.sys ../commands/ver/ver.cmd $(RUNZ80) $(LARGE_COMMANDS) startup.0' ;; \
	        *) echo "No payload list for $$image"; exit 1 ;; \
	    esac; \
	    case $$image in \
	        *-1440.img) \
	            disk=$$image; opts='-T raw -f cpm86-1440'; \
	            test "$$(wc -c < $$image)" -eq 1474560; \
	            for part in bootsect loader; do \
	                offset=0; if test "$$part" = loader; then offset=2304; fi; \
	                src=../commands/dskmaint/$$part.bin; \
	                dd if=$$image of=tests/work/part bs=1 skip=$$offset count=$$(wc -c < $$src | tr -d ' ') 2>/dev/null; \
	                cmp $$src tests/work/part; \
	            done; \
	            dd if=$$image of=tests/work/mark bs=1 skip=510 count=2 2>/dev/null; \
	            printf '\001\220' | cmp - tests/work/mark ;; \
	        *) \
	            disk=tests/work/disk.raw; opts='-f $(FORMAT)'; \
	            test "$$(wc -c < $$image)" -eq 327680; \
	            dd if=$$image of=tests/work/track bs=4096 count=1 2>/dev/null; \
	            cmp tests/work/track boottrack.bin; \
	            $(TWIST) untwist $$image $$disk ;; \
	    esac; \
	    case $$image in \
	        ccpmdev.img|ccpmdos.img) ;; \
	        *) sources="$$sources ../commands/pip/pip4.cmd" ;; \
	    esac; \
	    for source in $$sources; do \
	        name=$${source##*/}; \
	        case $$name in ccpm-native.sys) name=CCPM.SYS ;; pip4.cmd) name=PIP.CMD ;; esac; \
	        cpmcp $$opts $$disk 0:$$name tests/work/file; \
	        size=$$(wc -c < "$$source"); actual=$$(wc -c < tests/work/file); \
	        test "$$actual" -eq "$$size" || test "$$actual" -eq $$(((size+127)/128*128)) || { echo "$$image: $$name has $$actual bytes for $$size bytes of input"; exit 1; }; \
	        dd if=tests/work/file bs=$$((size+0)) count=1 2>/dev/null | cmp "$$source" -; \
	        tail -c +$$((size+1)) tests/work/file | tr -d '\000\032' > tests/work/padding; \
	        test ! -s tests/work/padding || { echo "$$image: bad padding on $$name"; exit 1; }; \
	    done; \
	    case $$image in \
	        ccpm86*.img|ccpmnative*.img) cpmls $$opts -A $$disk 0:batch.cmd | grep -q '^....s.... batch.cmd$$' ;; \
	        ccpmdev-1440.img) cpmls $$opts $$disk > tests/work/list; \
	            if grep -Ei '(^|[[:space:]])(mbasic\.cmd|mbasic\.com|ccpm\.sys)$$' tests/work/list; then exit 1; fi ;; \
	    esac; \
	done; \
	$(PYTHON) -B ../tests/test_ccpm86_boot.py

clean:
	$(RM) -r tests/work
	$(RM) blank320.tmp blank1440.tmp
	$(RM) boottrack.bin boottrack.bin.tmp ccpm.sys ccpm86base.img $(IMAGES) ccpmtest.img *.img.*.tmp *.img.tmp
