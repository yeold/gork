#!/usr/bin/env python3
"""Run gork on KolibriOS in QEMU against a fake API and check it.

Usage:  python3 testing/kostest.py [gork.kex]

The image is what kobuild.sh makes (default: the newest
out/gork-*-kolibrios.zip, or a bare gork.kex).  Needs qemu-system-i386,
mtools and the KolibriOS LiveCD ISO, named in $GORK_KOS_ISO (default:
$GORK_VM/kolibrios/kolibri.iso, then /var/tmp/kos/x/kolibri.iso).

The guest is the LiveCD's own ramdisk, with autorun.dat pointed at gork;
the program and its config go on a FAT hard-disk image, which is also
where the results are read back from.  The guest reaches the fake API on
the host as 10.0.2.2 through QEMU's user network, so no setup is needed
in the guest beyond /sys/NETWORK/NETCFG, which the LiveCD's autorun.dat
already runs.

A path with a doubled slash does not open on this system, and the shell
silently skips external programs, so nothing here goes through a script:
autorun.dat starts gork directly, and every result is a file on the disk.
"""
import glob, hashlib, http.server, json, os, re, shutil, subprocess, sys
import tempfile, threading, time, urllib.request, zipfile, socket

# The LiveCD's own autorun.dat lines: the drivers and the network, without
# its SHELL line.  gork's own start goes after them.
BASE_AUTORUN = (
    "/SYS/SETUP              BOOT 0\n"
    "/SYS/LOADDRV            RDC  0\n"
    "/SYS/@TASKBAR           \"\"   0\n"
    "/SYS/ESKIN              \"\"   0\n"
    "/SYS/@ICON              \"\"   0\n"
    "/SYS/TMPDISK            A0   0\n"
    "/SYS/@RESHARE           \"\"   0\n"
    "/SYS/LOADDRV            SDHCI 0\n"
    "/SYS/@DOCKY             \"\"   0\n"
    "/SYS/NETWORK/NETCFG     A    0\n"
    "/SYS/NETWORK/@ZEROCONF  \"\"   0\n"
    "/SYS/@SS                ASSM 0\n"
    "/SYS/@VOLUME            \"\"   0\n"
    "/SYS/SEARCHAP           \"\"   0\n"
    "/SYS/@HA                \"\"   0\n")

BINARY = sys.argv[1] if len(sys.argv) > 1 else None
PORT = 8098
# A loaded agent -- the eleven parallel branches and their VMs sharing one
# host, and gork and gork-packages sharing it -- can take minutes to boot.
# 130 s, then 200 s, then 300 s came up with no GORKCAP.TMP at all on both
# attempts (gork-packages #224 and #233, while gork/master #153 passed on
# the same commit at the same time).  One budget for every check, so raising
# it for the last slow boot cannot leave the next one to fail a sibling.
BOOT_SECONDS = 480
VM = os.path.join(os.environ.get("GORK_VM",
                                 os.path.expanduser("~/.cache/gork-vm")),
                  "kolibrios")
ISO = os.environ.get("GORK_KOS_ISO")
# The nightly this port is checked against, pinned: latest-iso.7z moves every
# night, so a dated build is what keeps two runs the same system.  When it
# stops being what KolibriOS ships, move the pin on purpose.
ISO_URL = ("https://builds.kolibrios.org/en_US/"
           "kolibrios-0.7.7.0+8930-d50642c-iso.7z")
ISO_SUM = "cef44851741081dcbdb9f8fcb221bdb104f3060d7d1061fabf7d7c914c0b5e03"


def find_iso():
    """The ISO, fetched and unpacked into $GORK_VM/kolibrios the first time."""
    for p in (ISO, os.path.join(VM, "kolibri.iso"),
              "/var/tmp/kos/x/kolibri.iso", "/var/tmp/kos/kolibri.iso"):
        if p and os.path.exists(p):
            return p
    os.makedirs(VM, exist_ok=True)
    part = os.path.join(VM, "iso.7z")
    if not os.path.exists(part):
        print("kostest: fetching the LiveCD into %s" % VM)
        urllib.request.urlretrieve(ISO_URL, part + ".part")
        os.replace(part + ".part", part)
    with open(part, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != ISO_SUM:
        raise SystemExit("kostest: %s is not the pinned build (%s); if "
                         "KolibriOS's own build changed, update ISO_URL, "
                         "ISO_SUM and this message" % (part, got))
    subprocess.run(["7z", "x", "-y", "-o" + VM, part], check=True,
                   capture_output=True)
    iso = os.path.join(VM, "kolibri.iso")
    if not os.path.exists(iso):
        raise SystemExit("kostest: no kolibri.iso in %s" % part)
    return iso


def find_binary():
    if BINARY:
        return BINARY
    zips = sorted(glob.glob("out/gork-*-kolibrios.zip"))
    if zips:
        return zips[-1]
    if os.path.exists("gork.kex"):
        return "gork.kex"
    raise SystemExit("kostest: no gork.kex; run kobuild.sh first")


def unpack(path, into):
    """gork.kex out of a zip, or the file itself."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith(".kex"):
                    z.extract(n, into)
                    return os.path.join(into, n)
        raise SystemExit("kostest: no .kex in %s" % path)
    return path


def mtools(*args, **kw):
    return subprocess.run(["mcopy", "-o", "-i", kw["img"]] + list(args),
                          check=True, capture_output=True)


def mtype(img, path):
    r = subprocess.run(["mtype", "-i", img, path], capture_output=True)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


def mdel(img, path):
    subprocess.run(["mdel", "-i", img, path], capture_output=True)


def mdir(img, path="::/"):
    r = subprocess.run(["mdir", "-i", img, path], capture_output=True)
    return r.stdout.decode(errors="replace")


def make_disk(path, size_mb=64):
    """A FAT image with room for gork and its files."""
    subprocess.run(["mformat", "-i", path, "-C", "-T", str(size_mb * 2048),
                    "::"], check=True, capture_output=True)


def extract_ramdisk(iso, out):
    """kolibri.img out of the ISO: a FAT12 floppy, the guest's ramdisk.

    The ISO is plain ISO9660 and the file is at its root, so the directory
    records are walked rather than mounted (a container has no loop
    devices).  Returns the path, or None if it is not there.
    """
    with open(iso, "rb") as f:
        data = f.read()
    # the primary volume descriptor is at sector 16
    pvd = data[16 * 2048:17 * 2048]
    if pvd[0] != 1:
        return None
    root = pvd[156:156 + 34]
    extent = int.from_bytes(root[2:6], "little")
    length = int.from_bytes(root[10:14], "little")
    d = data[extent * 2048:extent * 2048 + length]
    i = 0
    while i < len(d):
        rec = d[i]
        if rec == 0:
            i = (i // 2048 + 1) * 2048
            continue
        name_len = d[i + 32]
        name = d[i + 33:i + 33 + name_len].decode("latin-1")
        ext = int.from_bytes(d[i + 2:i + 6], "little")
        size = int.from_bytes(d[i + 10:i + 14], "little")
        if name.split(";")[0].upper() == "KOLIBRI.IMG":
            with open(out, "wb") as f:
                f.write(data[ext * 2048:ext * 2048 + size])
            return out
        i += rec
    return None


def serve(handler_cls):
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), handler_cls)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def reply(handler, obj):
    body = json.dumps(obj).encode()
    handler.send_response(200)
    handler.send_header("content-type", "application/json")
    handler.send_header("content-length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def run_guest(ramdisk, disk, done, seconds=150, keys=None, key_at=40):
    """Boot the LiveCD with `disk` as /hd0/1 until `done()` says so.

    The desktop never exits, so the guest is stopped rather than waited
    for: `done` is polled, and QEMU is killed once it is true or the time
    is up.  `keys` is a string typed at the guest once it has settled,
    through the QEMU monitor, for the TUI check; `key_at` is how many
    seconds after boot that happens, which a run started with an autorun
    delay needs to be later.
    """
    mon = "/tmp/qemu-monitor-%d" % os.getpid()
    p = subprocess.Popen(["qemu-system-i386", "-m", "256",
                          "-drive", "file=%s,format=raw,if=floppy" % ramdisk,
                          "-boot", "a",
                          "-drive", "file=%s,format=raw,if=ide" % disk,
                          "-netdev", "user,id=n0",
                          "-device", "rtl8139,netdev=n0",
                          # the keys go through this socket, so qemu has to
                          # be told to make it: without -monitor there is
                          # nothing to connect to and every keypress is
                          # dropped by the connect() below, silently.
                          "-monitor", "unix:%s,server,nowait" % mon,
                          "-display", "none", "-no-reboot"],
                         stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    end = time.time() + seconds
    sent = 0
    next_type = 0.0
    try:
        while time.time() < end:
            if done():
                return True
            if p.poll() is not None:
                return False
            # Type the keys once the guest has had time to boot.  Typed
            # too early, they are lost (nothing is listening for them yet)
            # and `done` never comes true, so type again until it does:
            # the guest's window ignores keys until gork draws it, and a
            # loaded machine reaches that later than a quiet one.
            if keys and time.time() > end - seconds + key_at and \
                    time.time() >= next_type:
                next_type = time.time() + 8
                try:
                    s = socket.socket(socket.AF_UNIX)
                    s.connect(mon)
                    s.recv(4096)        # the monitor's greeting, first
                    for ch in keys:
                        name = {"\n": "ret", " ": "spc"}.get(ch, ch)
                        s.sendall(("sendkey %s\n" % name).encode())
                        time.sleep(0.4)
                    time.sleep(1)
                    s.close()
                    sent = sent + 1
                except OSError:
                    pass
            time.sleep(1)
        if keys and sent == 0:
            raise AssertionError(
                "the QEMU monitor at %s never took the keys: nothing was "
                "typed into the guest" % mon)
        return False
    finally:
        p.kill()
        p.wait()


def check_tool_loop(kex, iso, work):
    """One full tool_use round trip: does gork ask, read, and feed back?"""
    turns = []

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["content-length"])))
            turns.append(req)
            if len(turns) == 1:
                reply(self, {"id": "m1", "stop_reason": "tool_use", "content": [
                    {"type": "text", "text": "Reading it."},
                    {"type": "tool_use", "id": "t1", "name": "read_file",
                     "input": {"path": "KOSTEST.TXT"}}]})
            else:
                reply(self, {"id": "m2", "stop_reason": "end_turn",
                             "content": [{"type": "text", "text": "REPLY-DONE"}]})

        def log_message(self, *a):
            pass

    ramdisk = os.path.join(work, "ramdisk.img")
    if extract_ramdisk(iso, ramdisk) is None:
        raise AssertionError("no kolibri.img in %s" % iso)
    disk = os.path.join(work, "disk.img")
    make_disk(disk)

    # the program and its config go on the hard disk; the file the model
    # reads goes on the ramdisk, which is where gork starts (/rd/1), so a
    # relative path in the tool call finds it
    mtools(kex, "::/GORK", img=disk)
    conf = os.path.join(work, "gork.cnf")
    with open(conf, "w") as f:
        f.write("relay = 10.0.2.2:%d\napi_key = sk-test\n"
                "protocol = anthropic\nmodel = test-model\n" % PORT)
    mtools(conf, "::/GORK.CNF", img=disk)
    txt = os.path.join(work, "KOSTEST.TXT")
    with open(txt, "w") as f:
        f.write("hello from the guest ramdisk\n")
    mtools(txt, "::/KOSTEST.TXT", img=ramdisk)

    # autorun.dat: the LiveCD's own lines, then gork.  A negative delay
    # means "wait for it to exit".
    auto = os.path.join(work, "autorun.dat")
    with open(auto, "w") as f:
        f.write("/SYS/SETUP              BOOT 0\n"
                "/SYS/LOADDRV            RDC  0\n"
                "/SYS/@TASKBAR           \"\"   0\n"
                "/SYS/ESKIN              \"\"   0\n"
                "/SYS/@ICON              \"\"   0\n"
                "/SYS/TMPDISK            A0   0\n"
                "/SYS/@RESHARE           \"\"   0\n"
                "/SYS/LOADDRV            SDHCI 0\n"
                "/SYS/@DOCKY             \"\"   0\n"
                "/SYS/NETWORK/NETCFG     A    0\n"
                "/SYS/NETWORK/@ZEROCONF  \"\"   0\n"
                "/SYS/@SS                ASSM 0\n"
                "/SYS/@VOLUME            \"\"   0\n"
                "/SYS/SEARCHAP           \"\"   0\n"
                "/SYS/@HA                \"\"   0\n"
                "/hd0/1/GORK  KOSTEST  -1\n")
    mtools(auto, "::/SETTINGS/AUTORUN.DAT", img=ramdisk)

    srv = serve(H)
    try:
        # the second request is the last thing gork does before it prints
        # the answer, so that is when the guest has done its work
        # BOOT_SECONDS: a busy agent can take minutes to boot
        run_guest(ramdisk, disk, lambda: len(turns) >= 2, seconds=BOOT_SECONDS)
    finally:
        srv.shutdown()
        srv.server_close()

    assert len(turns) == 2, "gork made %d requests, want 2" % len(turns)
    msgs = turns[1]["messages"]
    assert len(msgs) == 3, msgs
    assert msgs[1]["content"][1]["type"] == "tool_use", msgs[1]
    result = msgs[2]["content"][0]
    assert result["type"] == "tool_result", result
    assert not result.get("is_error"), result
    assert "hello from the guest ramdisk" in result["content"], result
    print("ok: a tool_use round trip on KolibriOS")


def check_tui(kex, iso, work):
    """The TUI in a console.obj window: type a line and get the answer."""
    turns = []

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["content-length"])))
            turns.append(req)
            reply(self, {"id": "m1", "stop_reason": "end_turn",
                         "content": [{"type": "text", "text": "REPLY-DONE"}]})

        def log_message(self, *a):
            pass

    ramdisk = os.path.join(work, "tramdisk.img")
    if extract_ramdisk(iso, ramdisk) is None:
        raise AssertionError("no kolibri.img in %s" % iso)
    disk = os.path.join(work, "tdisk.img")
    make_disk(disk)
    mtools(kex, "::/GORK", img=disk)
    conf = os.path.join(work, "tgork.cnf")
    with open(conf, "w") as f:
        f.write("relay = 10.0.2.2:%d\napi_key = sk-test\n"
                "protocol = anthropic\nmodel = test-model\n" % PORT)
    mtools(conf, "::/GORK.CNF", img=disk)
    # Trusted already: gork asks before it opens the TUI in a directory it
    # does not know, and a question would stop the check dead.
    tr = os.path.join(work, "ttr.txt")
    with open(tr, "w") as f:
        f.write("trust /rd/1\n")
    subprocess.run(["mmd", "-i", disk, "::/_GORK"], capture_output=True)
    mtools(tr, "::/_GORK/TRUSTED", img=disk)

    # no task: gork opens its TUI.  A negative delay waits for it to exit.
    # The LiveCD's own autorun.dat sets up the drivers gork needs (the disk,
    # the network), so its lines are kept and only the SHELL line goes.
    auto = os.path.join(work, "tautorun.dat")
    with open(auto, "w") as f:
        f.write(BASE_AUTORUN + '/hd0/1/GORK  ""  -1\n')
    mtools(auto, "::/SETTINGS/AUTORUN.DAT", img=ramdisk)

    srv = serve(H)
    try:
        # BOOT_SECONDS: the guest boots for 20-odd seconds and the keys are
        # retyped until they land, so a loaded machine still gets there.
        # The keys go in well after the window is up: at 40 s a loaded agent
        # had not drawn it yet, and the line went into nothing.  180 s came
        # up empty on both boots of gork-packages #224 (<no capture file>),
        # 300 s on both boots of #233.
        run_guest(ramdisk, disk, lambda: len(turns) >= 1, seconds=BOOT_SECONDS,
                  keys="hi\n", key_at=70)
    finally:
        srv.shutdown()
        srv.server_close()

    if len(turns) < 1:
        # The pane gork draws is also written to GORKCAP.TMP beside it, so
        # the log can say what the guest had on screen when the keys went
        # unanswered: nothing at all means the TUI never opened, a drawn
        # prompt means the keys never reached its window.
        # mtype() answers None when the file is not there
        pane = mtype(disk, "::/GORKCAP.TMP")
        print("no turn; the pane held: %r" % (pane or "<no capture file>")[-600:])
    assert len(turns) >= 1, "the TUI never sent the typed line"
    msgs = turns[0]["messages"]
    assert msgs[-1]["content"] == "hi", msgs[-1]
    # the answer goes into the pane, through the capture file beside gork
    cap = mtype(disk, "::/GORKCAP.TMP")
    assert "REPLY-DONE" in cap, "the answer is not in the pane: %r" % cap
    print("ok: the TUI in a console.obj window")


def check_resolver(kex, iso, work):
    """gork resolves a host NAME on KolibriOS instead of saying "cannot
    resolve": relay = a name, and gork is expected to get as far as
    connecting.  Nothing has to listen: "connect:" in the pane is the proof
    the name became an address.

    Three bugs hid here, and none was visible without a DHCP lease.
    dns_server() read device 0 -- the loopback, whose DNS address is always
    0 -- so dns_lookup() returned before sending a query.  The socket was
    never connected, and send() takes no address, so the query went
    nowhere.  Both showed up as "cannot resolve" and nothing else.  (A
    third, dns_parse() reversing the address, needs a reply to see; it was
    checked by hand and is noted in docs/build/kolibrios.md.)

    The name must resolve on the machine running the test, because QEMU's
    slirp forwards the guest's DNS to it.  GORK_KOS_DNS_NAME names one; the
    default is example.com, which needs a working internet resolver there.
    """
    name = os.environ.get("GORK_KOS_DNS_NAME") or "example.com"
    try:
        socket.gethostbyname(name)
    except OSError:
        print("skipped: resolver check needs a name the host resolves; "
              "%r does not (set GORK_KOS_DNS_NAME)" % name)
        return

    ramdisk = os.path.join(work, "dnsramdisk.img")
    disk = os.path.join(work, "dnsdisk.img")
    shutil.copy(os.path.join(work, "ramdisk.img"), ramdisk)
    make_disk(disk)
    mtools(kex, "::/GORK", img=disk)
    conf = os.path.join(work, "dnsgork.cnf")
    with open(conf, "w") as f:
        f.write("relay = %s:%d\napi_key = sk-test\nprotocol = anthropic\n"
                "model = test-model\n" % (name, PORT))
    mtools(conf, "::/GORK.CNF", img=disk)
    tr = os.path.join(work, "dnstr.txt")
    with open(tr, "w") as f:
        f.write("trust /rd/1\n")
    subprocess.run(["mmd", "-i", disk, "::/_GORK"], capture_output=True)
    mtools(tr, "::/_GORK/TRUSTED", img=disk)

    # 1200 = 12 s.  NETCFG runs at delay 0 and DHCP needs time to lease; a
    # run started at 0 (every other check) has no DNS server when gork asks.
    auto = os.path.join(work, "dnsautorun.dat")
    with open(auto, "w") as f:
        f.write(BASE_AUTORUN + '/hd0/1/GORK  ""  1200\n')
    mtools(auto, "::/SETTINGS/AUTORUN.DAT", img=ramdisk)

    # BOOT_SECONDS: gork starts 12 s in (the DHCP wait) and the keys are
    # retyped until they land.  On a loaded agent a boot that would take 20 s
    # idle can take minutes: 130 s came up empty, and then 200 s did too --
    # both attempts in one build, with no GORKCAP.TMP at all, so the guest
    # had not even reached gork's window before the run ended.
    run_guest(ramdisk, disk, lambda: False, seconds=BOOT_SECONDS, keys="hi\n",
              key_at=60)
    cap = mtype(disk, "::/GORKCAP.TMP") or ""
    if not cap:
        print("no capture file: the TUI never opened (boot, probably, "
              "or gork never started)")
    assert "cannot resolve" not in cap, \
        "gork could not resolve %s -- the resolver is broken: %r" % (name, cap)
    assert "connect" in cap, \
        "gork never got as far as connecting to %s: %r" % (name, cap)
    print("ok: gork resolved %s and reached connect" % name)


def main():
    iso = find_iso()
    kex = find_binary()
    work = tempfile.mkdtemp(prefix="kostest.")
    try:
        kex = unpack(kex, work)
        # Each check gets a second boot.  A guest now and then comes up
        # having done nothing at all -- no request, an empty pane -- and the
        # same binary passes on the next one; dostest.py retries for the
        # same reason.  A real fault fails both boots.
        for check in (check_tool_loop, check_tui, check_resolver):
            for attempt in (1, 2):
                try:
                    check(kex, iso, work)
                    break
                except AssertionError as e:
                    if attempt == 2:
                        raise
                    print("   %s failed (%s): booting it again" %
                          (check.__name__, e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("all checks passed")


if __name__ == "__main__":
    main()
