#!/bin/sh
# Wait until the 86Box screen has stopped changing for N seconds (or until a
# timeout), then save a screenshot.  Used to wait for the PS/2 to reach the
# login prompt on a console that cannot be read back as text.
# Usage: waitscreen.sh <out.png> [timeout-seconds] [stable-seconds]
out=$1; t=${2:-300}; s=${3:-5}
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root aixps2)
podman exec -i gork-vm-aixps2 python3 - "$out" "$t" "$s" <<'PY'
import subprocess, sys, time, hashlib, os
out, t, s = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
def grab():
    return subprocess.run("xwd -root -display :1 | convert xwd:- -crop 750x420+0+52 rgb:-", shell=True, capture_output=True).stdout
last = "/w/shots/.last"
prev = open(last, "rb").read() if os.path.exists(last) else b""
end = time.time() + t
cur = grab(); stable_since = None; changed = hashlib.md5(cur).digest() != prev
while time.time() < end:
    time.sleep(1)
    n = grab()
    if hashlib.md5(n).digest() != prev: changed = True
    if n == cur:
        if stable_since is None: stable_since = time.time()
        if changed and time.time() - stable_since >= s: break
    else:
        cur, stable_since = n, None
open(last, "wb").write(hashlib.md5(cur).digest())
subprocess.run(f"xwd -root -display :1 | convert xwd:- -crop 750x440+0+52 /w/shots/{out}", shell=True)
print("changed" if changed else "timeout, no change")
PY
