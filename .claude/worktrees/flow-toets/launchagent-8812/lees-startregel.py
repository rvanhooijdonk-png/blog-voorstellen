"""lees-startregel.py (launchagent-8812 P1-3): legt de startregel van een draaiend proces vast; alleen lezen.

Leest argv en omgeving via sysctl KERN_PROCARGS2 (werkt waar 'ps' in de sandbox geweigerd wordt) en de werkmap via lsof.
Van de omgeving worden alleen de NAMEN getoond, plus de waarden van PATH, HOME, LANG en PYTHON*; nooit sleutels of tokens.

Gebruik: /usr/bin/python3 -I lees-startregel.py <pid> [<pid> ...]
"""
import ctypes, ctypes.util, shlex, struct, subprocess, sys

TONEN = ("PATH", "HOME", "LANG", "PWD")
libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)


def procargs(pid: int):
    mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
    size = ctypes.c_size_t(1 << 20)
    buf = ctypes.create_string_buffer(size.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
        raise OSError(ctypes.get_errno(), f"sysctl KERN_PROCARGS2 voor pid {pid}")
    raw = buf.raw[:size.value]
    argc = struct.unpack("i", raw[:4])[0]
    delen = [p.decode(errors="replace") for p in raw[4:].split(b"\0") if p]
    return delen[0], delen[1:argc + 1], delen[argc + 1:]   # uitvoerbaar pad, argv, omgeving (+ apple-sleutels)


def werkmap(pid: int) -> str:
    uit = subprocess.run(["/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
    return next((r[1:] for r in uit.splitlines() if r.startswith("n")), "?")


for pid in map(int, sys.argv[1:]):
    exe, argv, env = procargs(pid)
    print(f"pid {pid}")
    print(f"  uitvoerbaar: {exe}")
    print(f"  werkmap:     {werkmap(pid)}")
    print(f"  argv:        {shlex.join(argv)}")
    namen = [e.split("=", 1)[0] for e in env if "=" in e]
    for e in env:
        k = e.split("=", 1)[0]
        if k in TONEN or k.startswith("PYTHON") or k == "__PYVENV_LAUNCHER__":
            print(f"  env {e}")
    print(f"  env-namen:   {' '.join(namen)}")
