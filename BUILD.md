# Building and testing

## Build and checks

Build: [cpm86-crossdev](https://github.com/tsupplis/cpm86-crossdev), make,
cpmtools, Python 3, Git, tar, zip. PCE runs interactive sessions and live tests.
The boot build requires native `h862bin` from `cpm86-cmdtools` on PATH.

| Command | Result |
| --- | --- |
| `make` | Commands, kernel/RSPs, boot sources, ten images |
| `make -C commands/sysdisk check` | Byte-identical SYSDISK reconstruction |
| `make check` | SYSDISK identity, source-built boot identity, every packaged file, sizes |
| `make check-graphics` | Assembled graphics guards and adapter gates; PCE VGA/EGA/CGA, EGA monochrome and Hercules checks: pixels, palettes, graphics text/TTY and restoration |
| `make check-hercules` | Native and DOS Hercules graphics, text/cursor/scrolling, exit restoration and plain-MDA rejection |
| `make check-text40` | Booted 40-column text tests on CGA/EGA/VGA: cursor, wrapping, scrolling and restoration |
| `make check-pce` | Boot, RTC, status, switching, HELP, SDIR, SYSDISK, SETDEF, DREDIX, windows |
| `make check-con` | SUP command tails, MEM allocation status and CIO full-field completion on both PCE boot images |
| `make check-rsp` | Native TMP and PCTMP input, explicit command names, USER and DOS loader boundaries on disposable PCE disks (NASM fixtures) |
| `make check-paging` | TYPE, SDIR, DIR.RSP and DIR.CMD paging, resume, Ctrl-C and default-off |
| `make test` | Launch PCE |
| `make dist` | `y2k-dist.zip`, `disks.zip` and the ten disk images at the repository root |
| `make source-dist` | Sources and reference/vendor inputs; no ignored outputs |

### XIOS build

XIOS is one loaded component assembled from three maintained modules in
`kernel/con/xios/`: `core.a86`, `console.a86` and `devices.a86`, each including maintained functional
`.lib` files, with explicit
imports/exports and shared declarations. RASM86 builds three objects; LINK86
combines them into the existing single-segment XIOS format. The other kernel
components and their interfaces are unchanged.

`make -C kernel/con xios.con xiosnat.con` builds PC-MODE and native-only
flavours from the same sources. `pcmode.lib` retains the PC-MODE and enhanced
keyboard settings. The build checks fixed system/header offsets and entry
jumps before publishing either component. See `kernel/con/xios/README.md`.
