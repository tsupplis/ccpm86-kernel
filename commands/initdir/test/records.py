"""Small directory fixtures for checking XFCB ownership and extent selection."""

def record(user, name, extent=0, module=0):
    entry = bytearray(32)
    entry[0] = user
    entry[1:12] = name
    entry[12] = extent
    entry[14] = module
    return bytes(entry)


def protected_files(reverse):
    # Same 8.3 name in two users. Each has a different password mode and dates.
    name = b'SHARED  DAT'
    a = record(0, name)
    b = record(1, name)
    later = record(0, name, extent=2)
    xa = record(16, name, extent=0x80)[:24] + bytes(range(1, 9))
    xb = record(17, name, extent=0x40)[:24] + bytes(range(21, 29))
    return [a, b, later] + ([xb, xa] if reverse else [xa, xb])
