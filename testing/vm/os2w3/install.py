#!/usr/bin/env python3
"""install.py: install OS/2 Warp 3 Connect into $GORK_VM/os2w3/os2w3.qcow2
from the boot floppies and the Installation CD, without a pair of eyes.

Run it after `testing/vm/os2w3/up.sh i` (blank 500 MB disk, booted from
Disk0.img with Installation.iso attached).  It drives:

  1. the text installer: insert Disk1, Welcome, Advanced Installation,
     accept the predefined partition, reboot with Disk0, insert Disk1,
     accept drive C:, select HPFS; the floppies copy the system files and
     the workstation check finishes with "Remove the diskette and press
     Enter to restart";
  2. the graphical installer (640x480, driven with gui.py): System
     Configuration OK, Select System Default Printer OK, the OS/2 Setup
     and Installation feature list (Install), Advanced Options OK,
     Networking Support Yes, Product Selection: IBM TCP/IP for OS/2 3.0,
     the network adapter list (No Adapter; PCNTND comes with the fix
     below), Install; the file transfer then reboots;
  3. the recovery command line (Alt+F1 -> RECOVERY CHOICES, C): copies a
     floppy with the text-mode CONFIG.SYS, PROTOCOL.INI (PCNTND), the
     MPTN SETUP.CMD, STARTUP.CMD and the PCNTND PCnet NDIS driver from
     Warp 4.52 (Warp 3's own NE2000 driver does not bind to QEMU), then
     reboots into the text-mode CMD prompt with TCP/IP up.

Then provision.sh copies EMX, PDCurses and gork over an xfer ISO, builds
gork and runs the checks.
"""
import os, re, shutil, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.join(here, "..", "lib"))
import gui
from console import Os2

W = gui.W
D = os.path.join(W, "dl")
VM_IMAGE = os.environ.get("VM_IMAGE", "gork-vm-os2w3-qemu")
con = Os2(W)


def log(msg):
    print("install: " + msg, flush=True)


def host_mode():
    if os.environ.get("VM_MODE"):
        return os.environ["VM_MODE"] == "host"
    return shutil.which("qemu-system-x86_64") is not None


def mpath(name):
    """A path relative to the work dir, as QEMU sees it."""
    return name if host_mode() else "/vm/" + name


def dpath(name):
    return os.path.join(D, name) if host_mode() else "/vm/dl/" + name


def run(cmd, tmo=900):
    log("$ " + " ".join(cmd))
    r = subprocess.run(cmd, timeout=tmo)
    if r.returncode != 0:
        sys.exit("install: command failed (%d)" % r.returncode)


def ensure_con():
    """QEMU's monitor socket takes one client at a time: close the gui
    socket before using the vmcon console and reopen if it was closed."""
    if gui.S is not None:
        try:
            gui.S.close()
        except Exception:
            pass
        gui.S = None
    if getattr(con, "sock", None) is None:
        con.__init__(W)


def ensure_gui():
    if getattr(con, "sock", None) is not None:
        try:
            con.sock.close()
        except Exception:
            pass
        con.sock = None


def screen():
    ensure_con()
    return con.screen()


def key(k):
    ensure_con()
    con.mcmd("sendkey " + k)


def wait_s(pat, tmo=180, what=None):
    t0 = time.time()
    while time.time() - t0 < tmo:
        t = screen()
        if re.search(pat, t, re.M):
            return t
        time.sleep(0.5)
    print(screen())
    sys.exit("install: timeout waiting for %r" % (what or pat))


def send_enter_until(pat, gap=1.0, n=40):
    for _ in range(n):
        t = screen()
        if re.search(pat, t, re.M):
            return t
        key("ret")
        time.sleep(gap)
    print(screen())
    sys.exit("install: Enter did not reach %r" % pat)


def shot(name="wiz"):
    ensure_gui()
    return gui.shot(name)


def gcmd(c):
    ensure_gui()
    return gui.cmd(c)


def gui_is_wizard(w, h, px):
    if (w, h) != (640, 480):
        return False
    grey = 0
    for i in range(0, len(px), 3 * 97):
        if px[i] == px[i + 1] == px[i + 2] and 180 <= px[i] <= 235:
            grey += 1
    return grey > 100


def stable_px():
    for _ in range(60):
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            time.sleep(0.5)
            continue
        time.sleep(0.8)
        try:
            w2, h2, px2 = shot("wiz")
        except RuntimeError:
            continue
        if px == px2:
            return px
    sys.exit("install: the screen never settled")


def gui_changed(px_old, tmo=25):
    n = len(range(0, len(px_old), 3 * 101))
    t0 = time.time()
    while time.time() - t0 < tmo:
        time.sleep(0.4)
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            continue
        if not gui_is_wizard(w, h, px):
            return px
        same = sum(1 for i in range(0, len(px), 3 * 101)
                   if px[i:i + 3] == px_old[i:i + 3])
        if same < n * 0.99:
            return px
    return None


def changed_box(px_a, px_b, x, y):
    w = 640
    n = 0
    for yy in range(max(0, y - 18), min(480, y + 20)):
        for xx in range(max(0, x - 22), min(w, x + 22)):
            i = (yy * w + xx) * 3
            if px_a[i:i + 3] != px_b[i:i + 3]:
                n += 1
    return n > 8


def click(x, y, label):
    for _ in range(5):
        px = stable_px()
        ensure_gui()
        gui.at(x, y)
        px2 = gui_changed(px)
        if px2 is not None:
            log("clicked %s (%d,%d)" % (label, x, y))
            return px2
    sys.exit("install: the click at (%d,%d) did not advance at %s" % (x, y, label))


def click_box(x, y, label):
    for _ in range(5):
        px = stable_px()
        ensure_gui()
        gui.at(x, y)
        time.sleep(0.8)
        try:
            w, h, px2 = shot("wiz")
        except RuntimeError:
            continue
        if changed_box(px, px2, x, y):
            log("clicked %s (%d,%d)" % (label, x, y))
            return
    sys.exit("install: the click at (%d,%d) did not change %s" % (x, y, label))


def make_floppy():
    """A 1.44 MB floppy with the fix files for the recovery command line."""
    log("building the fix floppy image")
    s = os.path.join(W, "floppy")
    if os.path.isdir(s):
        shutil.rmtree(s)
    os.makedirs(s)
    files = [
        (os.path.join(here, "config.sys"), "CONFIG.TXT"),
        (os.path.join(here, "protocol.ini"), "PROTOCOL.INI"),
        (os.path.join(here, "setup.cmd"), "SETUP.CMD"),
        (os.path.join(here, "startup.cmd"), "STARTUP.TXT"),
        (os.path.join(D, "pcntnd", "PCNTND.OS2"), "PCNTND.OS2"),
        (os.path.join(D, "pcntnd", "PCNTND.NIF"), "PCNTND.NIF"),
    ]
    for src, name in files:
        if not os.path.isfile(src):
            sys.exit("install: missing %s (run fetch.sh)" % src)
        data = open(src, "rb").read()
        # the repo stores the text files with LF (git autocrlf); OS/2
        # wants CRLF in CONFIG.SYS and the CMD files
        if name not in ("PCNTND.OS2", "PCNTND.NIF"):
            data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        open(os.path.join(s, name), "wb").write(data)
    img = os.path.join(W, "xfer.img")
    if os.path.exists(img):
        os.unlink(img)
    if host_mode() and shutil.which("mformat"):
        run(["mformat", "-C", "-i", img, "-f", "1440", "::"])
        run(["mcopy", "-i", img] + [os.path.join(s, n) for _, n in files] + ["::"])
    else:
        run(["podman", "run", "--rm", "-v", W + ":/vm:z", VM_IMAGE,
             "mformat", "-C", "-i", "/vm/xfer.img", "-f", "1440", "::"])
        run(["podman", "run", "--rm", "-v", W + ":/vm:z", "-v", s + ":/src:z",
             VM_IMAGE, "mcopy", "-i", "/vm/xfer.img"] +
            ["/src/" + n for _, n in files] + ["::"])


def eject_floppy():
    gcmd("eject floppy0")


def text_install():
    log("booting the installer floppies (up.sh i)")
    run([os.path.join(here, "up.sh"), "i"])
    con.__init__(W)
    gui.S = None
    wait_s(r"OS/2 Diskette 1", 180)
    log("Disk1, Enter -> Welcome!")
    gcmd('change floppy0 "%s"' % dpath("Disk1.img"))
    time.sleep(1)
    key("ret")
    wait_s(r"Welcome!", 180)
    key("ret")
    wait_s(r"Advanced Installation", 60)
    key("down")
    time.sleep(1)
    key("ret")
    wait_s(r"Preparing the Hard Disk", 60)
    log("accept the predefined partition (Enter)")
    key("ret")
    wait_s(r"partitioning is complete", 60)
    log("reboot with Disk0, then Disk1, Enter")
    gcmd('change floppy0 "%s"' % dpath("Disk0.img"))
    time.sleep(1)
    key("ret")
    wait_s(r"OS/2 Diskette 1", 180)
    gcmd('change floppy0 "%s"' % dpath("Disk1.img"))
    time.sleep(1)
    key("ret")
    wait_s(r"Welcome!", 180)
    key("ret")
    wait_s(r"Advanced Installation", 60)
    key("down")
    time.sleep(1)
    key("ret")
    wait_s(r"Installation Drive Selection", 60)
    log("accept drive C:")
    key("ret")
    wait_s(r"Select the File System", 60)
    log("HPFS")
    key("ret")
    wait_s(r"Remove the diskette", 420)
    eject_floppy()
    time.sleep(1)
    key("ret")
    log("system files copied; reboot into the graphical installer")


def gui_install():
    # Wait for the PM installer workspace.  The disk boot prints a
    # nonfatal SYS1919 (D:\CID\LCU ... line in CONFIG.SYS is ignored) and
    # then waits for Enter before the panels; the Warp splash is black
    # while the installer panels are grey/white.
    log("waiting for the graphical installer panels")
    t0 = time.time()
    resets = 4
    last = None
    last_ch = time.time()
    seen_splash = False
    while time.time() - t0 < 420:
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            time.sleep(1)
            continue
        if gui_is_wizard(w, h, px):
            break
        # a black screen is the Warp splash / text boot
        dark = sum(1 for i in range(0, len(px), 3 * 97)
                   if px[i] < 30 and px[i + 1] < 30 and px[i + 2] < 30)
        n = len(range(0, len(px), 3 * 97))
        if dark > n * 0.4:
            seen_splash = True
        if px != last:
            last = px
            last_ch = time.time()
        elif time.time() - last_ch > 120 and resets > 0:
            resets -= 1
            log("boot stuck on the Warp logo: system_reset")
            ensure_gui()
            gcmd("system_reset")
            last = None
            last_ch = time.time()
        time.sleep(2)
    else:
        sys.exit("install: the graphical installer did not appear")
    log("GUI phase: System Configuration, Printer, Features, Options, "
        "Networking, TCP/IP, adapter, Install")
    click(104, 447, "System Configuration OK")
    click(164, 386, "Select System Default Printer OK")
    click(323, 425, "OS/2 Setup and Installation Install")
    click(124, 359, "Advanced Options OK")
    click(268, 345, "Networking Support OK")
    click_box(142, 268, "IBM TCP/IP for OS/2 3.0 checkbox")
    click(120, 351, "Product Selection OK")
    click(73, 455, "Network adapter Install (No Adapter)")
    log("transferring the selected products (several minutes)")
    t0 = time.time()
    n = len(range(0, 640 * 480 * 3, 3 * 97))
    while time.time() - t0 < 2400:
        time.sleep(5)
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            continue
        dark = sum(1 for i in range(0, len(px), 3 * 97)
                   if px[i] < 30 and px[i + 1] < 30 and px[i + 2] < 30)
        if dark > n * 0.4:
            log("transfer finished; the installer is rebooting")
            return
    sys.exit("install: the product transfer did not finish")


def recover():
    log("recovery: reset, Alt+F1 -> RECOVERY CHOICES, C -> command line")
    make_floppy()
    ensure_con()
    con.mcmd('change floppy0 "%s"' % mpath("xfer.img"))
    time.sleep(0.5)
    con.mcmd("system_reset")
    time.sleep(1.5)
    t0 = time.time()
    t = ""
    while time.time() - t0 < 180:
        con.mcmd("sendkey alt-f1")
        time.sleep(0.4)
        t = con.screen()
        if "RECOVERY CHOICES" in t:
            break
    else:
        sys.exit("install: no RECOVERY CHOICES menu")
    for _ in range(8):
        con.mcmd("sendkey c")
        time.sleep(1.5)
        t = con.screen()
        if any(l.strip().startswith("[C:") for l in t.splitlines()):
            break
    log("waiting for the recovery CMD prompt")
    t0 = time.time()
    while time.time() - t0 < 300:
        t = con.screen()
        if any(l.strip().startswith("[C:") for l in t.splitlines()):
            break
        time.sleep(1)
    else:
        print(t)
        sys.exit("install: no recovery command prompt")
    # the C we typed on the RECOVERY CHOICES screen is echoed after the
    # first prompt: clear it before typing a command
    con.mcmd("sendkey backspace")
    time.sleep(0.1)
    con.mcmd("sendkey ret")
    time.sleep(0.5)
    log("copying the fix files from the floppy")
    cmds = [
        "mkdir c:\\ibmcom\\macs",
        "copy a:\\pcntnd.os2 c:\\ibmcom\\macs",
        "copy a:\\pcntnd.nif c:\\ibmcom\\macs",
        "copy a:\\protocol.ini c:\\ibmcom\\protocol.ini",
        "copy c:\\config.sys c:\\config.pm",
        "copy a:\\config.txt c:\\config.sys",
        "copy c:\\startup.cmd c:\\startup.ins",
        "copy a:\\startup.txt c:\\startup.cmd",
        "copy a:\\setup.cmd c:\\mptn\\bin\\setup.cmd",
        "mkdir c:\\home",
        "mkdir c:\\t",
    ]
    for c in cmds:
        ensure_con()
        t = con.cmd(c, 120)
        if "copied" not in t and not c.startswith("mkdir"):
            print(t)
            sys.exit("install: %r did not copy" % c)
    t = con.cmd('find "PROTSHELL" c:\\config.sys', 60)
    if "CMD.EXE" not in t:
        print(t)
        sys.exit("install: CONFIG.SYS was not rewritten")
    log("rebooting into the text-mode CMD prompt")
    ensure_con()
    for _ in range(10):
        con.mcmd("sendkey ctrl-alt-delete 500")
        time.sleep(3)
        if "MPTS initialization is complete" in con.screen():
            break
    t0 = time.time()
    while time.time() - t0 < 240:
        t = con.screen()
        lines = [l for l in t.splitlines() if l.strip()]
        if lines and lines[-1].startswith("[C:") and \
                "MPTS initialization is complete" in t:
            log("installed: text-mode CMD prompt is up; run provision.sh next")
            return
        time.sleep(1)
    print(t)
    sys.exit("install: no [C:\\] prompt after the recovery reboot")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "recover":
        recover()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "gui":
        gui_install()
        recover()
        return
    text_install()
    gui_install()
    recover()


if __name__ == "__main__":
    main()
