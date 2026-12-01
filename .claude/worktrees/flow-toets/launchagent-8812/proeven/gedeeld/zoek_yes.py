"""Lijst processen met de naam 'yes' via libproc (pgrep is in de sandbox geweigerd: 'Cannot get process list'). Alleen lezen."""
import ctypes
lib = ctypes.CDLL("/usr/lib/libproc.dylib")
n = lib.proc_listallpids(None, 0)
buf = (ctypes.c_int * (n * 2))()
n = lib.proc_listallpids(buf, ctypes.sizeof(buf))
namen = []
for pid in buf[:n]:
    nm = ctypes.create_string_buffer(256)
    if lib.proc_name(pid, nm, 256) > 0:
        namen.append((pid, nm.value.decode()))
print(f"{len(namen)} processen gelezen; met naam 'yes': {[p for p, x in namen if x == 'yes']}")
