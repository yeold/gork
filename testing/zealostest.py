#!/usr/bin/env python3
"""Run the ZealOS HolyC client (zealos/GORK.HC) in QEMU against a fake API.

Usage:  python3 testing/zealostest.py [--iso ISO] [--keep] [--qemu CMD]

Not a gork build: zealos/GORK.HC is a HolyC program for ZealOS (the
TempleOS fork with a TCP/IP stack), compiled by ZealOS itself.  The test
patches the live CD's RedSea image (testing/redsea.py) with the client and
a /Once.ZC that mounts a second disk at C:, includes the client and calls
Gork("go"); it builds that data disk too.  QEMU boots the ISO with a PCnet
card; the guest's frame comes up with DHCP, the client POSTs to the fake
API on the host (10.0.2.2:8099), runs list_dir, write_file, read_file and
run_command (which the client does not have), and prints the fake API's
text reply.

Needs qemu-system-x86_64 (or $GORK_QEMU, split like a shell command: a
podman wrapper, say), a C compiler for testing/fakeapi.c, and the ZealOS
BIOS release ISO in $GORK_ZEALOS_ISO or $GORK_VM/zealos/
(ZealOS-PublicDomain-BIOS-*.iso, from
https://github.com/Zeal-Operating-System/ZealOS/releases).  Prints "ok:"
or "FAIL:" per check and exits 1 if any failed, 2 when no ISO is found.
"""
import glob, json, os, shlex, shutil, socket, subprocess, sys, tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redsea

PORT = 8099
# One vCPU under TCG interprets the whole net stack (Load.ZC) before the
# client's first request: one to three minutes, a loaded host longer.
DEADLINE = 600

ONCE = """// gork test: mount the data disk at C:, include the client, run it
MountAHCIAuto;
Cd("C:/");
#include "::/Home/GORK.HC"
Gork("go");
"""


def find_iso(arg):
    vm = os.path.join(os.environ.get("GORK_VM",
                                     os.path.expanduser("~/.cache/gork-vm")),
                      "zealos")
    cands = [arg, os.environ.get("GORK_ZEALOS_ISO")]
    cands += sorted(glob.glob(os.path.join(vm, "ZealOS-*BIOS*.iso")))
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return None


def port_free():
    s = socket.socket()
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", PORT))
        return True
    except OSError:
        return False
    finally:
        s.close()


def requests_logged(path, want):
    """The JSON bodies fakeapi has logged so far, or None until `want`."""
    out = []
    try:
        with open(path, "r", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out if len(out) >= want else None


def main():
    args = sys.argv[1:]
    iso_arg = None
    keep = False
    qemu = shlex.split(os.environ.get("GORK_QEMU", "qemu-system-x86_64"))
    while args:
        a = args.pop(0)
        if a == "--iso" and args:
            iso_arg = args.pop(0)
        elif a == "--keep":
            keep = True
        elif a == "--qemu" and args:
            qemu = shlex.split(args.pop(0))
        elif not a.startswith("-") and iso_arg is None:
            iso_arg = a
        else:
            raise SystemExit(__doc__)

    iso = find_iso(iso_arg)
    if iso is None:
        print("zealostest: no ZealOS BIOS ISO: put one in %s or name it "
              "in GORK_ZEALOS_ISO (ZealOS-PublicDomain-BIOS-*.iso from "
              "https://github.com/Zeal-Operating-System/ZealOS/releases)"
              % os.path.join(os.environ.get("GORK_VM",
                                            os.path.expanduser("~/.cache/gork-vm")),
                             "zealos"))
        return 2
    if not shutil.which(qemu[0]):
        print("zealostest: %s is not on PATH (set GORK_QEMU)" % qemu[0])
        return 2
    if not port_free():
        print("zealostest: port %d is in use (stop the other fake API)" % PORT)
        return 2

    work = tempfile.mkdtemp(prefix="zealostest-")
    ok = True
    fail = []

    def check(cond, what):
        nonlocal ok
        if cond:
            print("ok: %s" % what)
        else:
            ok = False
            fail.append(what)
            print("FAIL: %s" % what)

    q = None
    api = None
    reqs = None
    try:
        fakeapi = os.path.join(work, "fakeapi")
        subprocess.run(["cc", "-O", "-o", fakeapi,
                        os.path.join(HERE, "fakeapi.c")], check=True)

        # The live CD: the client in /Home, and a /Once.ZC that runs the
        # test at boot (no keyboard answers needed).
        with open(iso, "rb") as f:
            data = f.read()
        rs = redsea.RedSea.from_image(data)
        with open(os.path.join(HERE, "..", "zealos", "GORK.HC"), "rb") as f:
            rs.add_file("/Home", "GORK.HC", f.read())
        rs.add_file("/", "Once.ZC", ONCE)
        while len(rs.data) % 2048:
            rs.data.append(0)
        boot = os.path.join(work, "zealos-test.iso")
        with open(boot, "wb") as f:
            f.write(rs.data)

        # The data disk: a second ATA disk is C: and writes work there.
        disk = os.path.join(work, "data.img")
        with open(disk, "wb") as f:
            f.write(redsea.build_disk(16384, {
                "NOTE.TXT": "hello from the data disk\n"}))

        api = subprocess.Popen([fakeapi], cwd=work,
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
        time.sleep(0.5)
        check(api.poll() is None, "fake API listening on port %d" % PORT)

        q = subprocess.Popen(qemu + [
            "-machine", "q35", "-m", "1G", "-rtc", "base=localtime",
            "-smp", "1", "-display", "none", "-vga", "std", "-boot", "d",
            "-drive", "if=none,id=cd,media=cdrom,file=%s" % boot,
            "-device", "ide-cd,drive=cd,bus=ide.2",
            "-drive", "if=none,id=hd,file=%s,format=raw" % disk,
            "-device", "ide-hd,drive=hd,bus=ide.0",
            "-device", "pcnet,netdev=n0", "-netdev", "user,id=n0",
            "-serial", "file:%s" % os.path.join(work, "serial.log")],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        log = os.path.join(work, "fakeapi.log")
        end = time.time() + DEADLINE
        while time.time() < end:
            reqs = requests_logged(log, 2)
            if reqs is not None or q.poll() is not None:
                break
            time.sleep(2)
    except Exception as e:
        check(False, "setup/run: %s" % e)
    finally:
        for p in (q, api):
            if p is not None and p.poll() is None:
                p.kill()
                p.wait()

    if reqs is None:
        check(False, "two requests in fakeapi.log within %d s" % DEADLINE)
    else:
        check(True, "two requests in fakeapi.log")
        try:
            r1, r2 = reqs[0], reqs[1]
            tools = [t["name"] for t in r1.get("tools", [])]
            check(tools == ["list_dir", "read_file", "write_file"],
                  "request 1 advertises the three tools (%s)" % tools)
            check(r1["messages"][0].get("content") == "go",
                  "request 1 carries the task 'go'")
            m = r2.get("messages", [])
            check(len(m) == 3 and m[1].get("role") == "assistant" and
                  m[2].get("role") == "user",
                  "request 2 echoes the assistant turn and adds a user turn")
            blocks = m[1].get("content", []) if len(m) > 1 else []
            texts = [b.get("text") for b in blocks if b.get("type") == "text"]
            ids = [b.get("id") for b in blocks if b.get("type") == "tool_use"]
            check(texts == ["Working."] and ids == ["t1", "t2", "t3", "t4"],
                  "assistant turn is echoed verbatim (text and four tool_use)")
            res = {}
            for b in (m[2].get("content", []) if len(m) > 2 else []):
                if b.get("type") == "tool_result":
                    res[b.get("tool_use_id")] = b.get("content")
            check("NOTE.TXT" in (res.get("t1") or ""),
                  "list_dir reads the data disk's NOTE.TXT")
            check(res.get("t2") == "ok", "write_file writes out.txt on C:")
            check(res.get("t3") == "a\nb\n", "read_file reads back out.txt")
            check(res.get("t4") == 'error: unknown tool "run_command"',
                  "run_command is not a tool here (unknown tool)")
            # and the file is really on the data disk
            with open(os.path.join(work, "data.img"), "rb") as f:
                d = redsea.RedSea.from_image(bytearray(f.read()))
            names = {}
            for nm, attr, clus, sz, tm, dt in d.entries(d.root, d.root_size()):
                names[nm.lower()] = d.read_file(clus, sz)
            check(names.get("out.txt") == b"a\nb\n",
                  "out.txt is on the data disk image (4 bytes)")
        except Exception as e:
            check(False, "checks: %s" % e)

    print("zealostest: %s" % ("OK" if ok else "FAILED (%s)" % "; ".join(fail)))
    if not ok or keep:
        print("zealostest: work dir at %s" % work)
    else:
        shutil.rmtree(work, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
