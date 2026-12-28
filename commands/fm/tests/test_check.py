"""Drive one PCE instance using the private disks prepared by Make."""
from pathlib import Path
import re
import sys
from test_pce import PCE


def run_guest(folder, banner):
    with PCE(folder, ["pce-ibmpc", "-c", "test.cfg", "-t", "null", "-g", "vga"],
             timeout=120, step=0x100000) as vm:
        def keys(*values):
            for value in values:
                vm.key(value)

        def select(index):
            vm.key("Home")
            for _ in range(index):
                vm.key("Down")
            vm.key("Return")

        screen = vm.wait("boot", ["A>"], timeout=40)
        if not re.search(banner, vm.text(screen)):
            raise AssertionError(f"Expected {banner!r} in {vm.text(screen)!r}")
        keys("B", "+Shift Semicolon -Shift", "Return")
        vm.wait("B prompt", ["B>"])
        keys("F", "M", "Return")
        start = vm.wait("catalog", ["B: User 0", "FILE.DAT", "Select a command"], timeout=20)
        text = vm.text(start)
        for name in ("FILE.DAT", "FM.CMD", "LARGE.DAT"):
            if text.count(name) != 1:
                raise AssertionError(f"{name} expected once in catalog, found {text.count(name)}")
        keys("F2")
        vm.wait("read file", ["INDEPENDENT FM TEST"])
        keys("Esc", "C")
        vm.wait("copy", ["Copy FILE.DAT", "Drive B:"])
        select(1)  # B:
        vm.wait("user picker", ["User 4"])
        select(4)
        vm.wait("copy complete", ["Action complete", "1 completed"], errors=["Action failed"])
        keys("Esc")
        select(7)  # Rename
        vm.wait("rename input", ["Action input", "FILE.DAT"])
        keys("N", "E", "W", "Period", "D", "A", "T", "Return")
        vm.wait("confirm rename", ["Rename", "Y confirms"], errors=["Action failed"])
        keys("Y")
        vm.wait("rename complete", ["Action complete", "1 completed"], errors=["Action failed"])
        keys("Esc")
        vm.wait("refresh", ["NEW.DAT", "LARGE.DAT"])
        keys("F9")
        vm.wait("select user", ["Select user area"])
        select(4)
        vm.wait("user 4", ["B: User 4", "FILE.DAT"])
        select(8)  # Delete
        vm.wait("delete prompt", ["Delete FILE.DAT permanently?"])
        keys("N")
        vm.wait("cancel delete", ["Action cancelled"])
        keys("Esc", "Esc")
        vm.wait("exit", ["B>"])


if __name__ == "__main__":
    run_guest(Path("work").resolve(), Path(sys.argv[1]).read_text().strip())
