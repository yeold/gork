#!/usr/bin/env python3
"""install.py: install OS/2 Warp 4.52 into $GORK_VM/os2/os2.qcow2 from
the two CDs, without a pair of eyes.

Run it after `testing/vm/os2/up.sh i` (blank 500 MB disk, booted from
cd1.iso with cd2.iso attached).  It drives:

  1. the text-mode phase on the VGA console (console.py / lib/vmcon.py):
     Welcome, Volumes Too Small, the Logical Volume Management tool
     (name the disk A, allocate all of it, create volume os2 on drive C:
     as a compatibility volume), the quick format, HPFS;
  2. copies the system files; when the installer reboots into the CD
     again, it restarts QEMU from the hard disk (up.sh) for the
     graphical System Configuration wizard, driven with gui.py (Enter
     for OK/Next, PS/2 mouse for the service checkboxes);
  3. after the "updating the system configuration" step the disk boots
     into Warp 4.52's generic VESA GRADD, which traps (GENPMI.DLL
     c0000005).  It resets, goes to RECOVERY CHOICES (Alt+F1 held at
     the white box) and F2, waits for CHKDSK and the C:\\ prompt (a
     minute or two), copies C:\\CONFIG.SYS to the floppy, rewrites it
     here (PROTSHELL=C:\\OS2\\CMD.EXE /K C:\\STARTUP.CMD, no
     RUNWORKPLACE), puts it and startup.cmd back and reboots into the
     text-mode CMD prompt with the PCnet driver and TCP/IP running.

Then provision.sh copies EMX, PDCurses and gork over an xfer ISO, builds
gork and runs the checks.
"""
import os, re, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.join(here, "..", "lib"))
import gui
from console import Os2

W = gui.W
VM_IMAGE = os.environ.get("VM_IMAGE", "gork-vm-os2-qemu")
con = Os2(W)
GREY = b"\xcf\xcf\xcf"


def log(msg):
    print("install: " + msg, flush=True)


def screen():
    ensure_con()
    return con.screen()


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


def key(k):
    ensure_con()
    con.mcmd("sendkey " + k)


def typ(s):
    ensure_con()
    con.typ(s)


def con_cmd(s, tmo=180):
    ensure_con()
    return con.cmd(s, tmo)


def shot(name="wiz"):
    ensure_gui()
    return gui.shot(name)


def gcmd(c):
    ensure_gui()
    return gui.cmd(c)


def gat(x, y, button=1):
    ensure_gui()
    gui.at(x, y, button)


def wait_s(pat, tmo=300, what=None):
    t0 = time.time()
    while time.time() - t0 < tmo:
        t = screen()
        if re.search(pat, t, re.M):
            return t
        time.sleep(0.5)
    print(screen())
    sys.exit("install: timeout waiting for %r" % (what or pat))


def send(k, tmo=4, gap=0.25):
    """Send one key; resend slowly if the screen does not react (OS/2
    drops keys now and then under QEMU)."""
    old = screen()
    for _ in range(6):
        key(k)
        time.sleep(gap)
        t0 = time.time()
        while time.time() - t0 < tmo:
            t = screen()
            if t != old:
                return t
            time.sleep(0.25)
    return screen()


def enter(pat=None, tmo=20):
    """Enter until the screen shows pat (or changes once if pat is None)."""
    if pat is None:
        return send("ret", tmo)
    for _ in range(8):
        t = screen()
        if re.search(pat, t, re.M):
            return t
        key("ret")
        time.sleep(0.8)
    print(screen())
    sys.exit("install: Enter did not reach %r" % pat)


def down(n, gap=1.1):
    """Move a menu highlight; the text does not change, so just space the
    keys out (arrows move when sent slowly enough)."""
    for _ in range(n):
        key("down")
        time.sleep(gap)


def gui_is(w, h, px):
    """True when a screenshot is the PM installer wizard (grey window),
    False on the blue boot logo or a text screen."""
    if (w, h) != (640, 480):
        return False
    grey = 0
    for i in range(0, len(px), 3 * 97):
        r, g, b = px[i], px[i + 1], px[i + 2]
        if r == g == b and 180 <= r <= 235:
            grey += 1
    return grey > 100


def wait_gui(tmo=420):
    t0 = time.time()
    last_gui = time.time()
    resets = 3
    while time.time() - t0 < tmo:
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            time.sleep(1)
            continue
        if gui_is(w, h, px):
            return True
        # the disk boot sometimes spins on the Warp logo: hard-reset it
        if time.time() - last_gui > 120 and resets > 0:
            resets -= 1
            log("disk boot stuck on the Warp logo: system_reset")
            gcmd("system_reset")
            last_gui = time.time()
        time.sleep(2)
    sys.exit("install: the graphical installer did not appear")


def gui_wait_change(px_old, tmo=120):
    """Wait until the wizard screen changes (the panel advanced)."""
    t0 = time.time()
    while time.time() - t0 < tmo:
        time.sleep(1.5)
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            continue
        if not gui_is(w, h, px):
            return px
        if px != px_old:
            # ignore the mouse pointer moving
            same = sum(1 for i in range(0, len(px), 3 * 101)
                       if px[i:i + 3] == px_old[i:i + 3])
            if same < len(range(0, len(px), 3 * 101)) * 0.98:
                return px
    return None


def run(cmd, tmo=600):
    log("$ " + " ".join(cmd))
    r = subprocess.run(cmd, timeout=tmo)
    if r.returncode != 0:
        sys.exit("install: command failed (%d)" % r.returncode)


def podman(cmd, tmo=600):
    run(["podman", "run", "--rm", "-v", W + ":/vm:z", VM_IMAGE] + cmd, tmo)


def mount_mtype(floppy_args):
    """Run mtools (mcopy/mdir/mformat) in the container or on the host."""
    if os.environ.get("VM_MODE") == "host" or (
            subprocess.run(["sh", "-c", "command -v podman"],
                           stdout=subprocess.DEVNULL).returncode != 0):
        run(floppy_args)
    else:
        podman(floppy_args)


def hit(k, pat, tmo=40):
    """Send key k until the screen shows pat.  Wait 2 s after each key:
    OS/2's repaint can lag a sendkey, and F5 toggles Logical/Physical
    View, so a second F5 sent too soon switches straight back."""
    t0 = time.time()
    while time.time() - t0 < tmo:
        t = screen()
        if re.search(pat, t, re.M):
            return t
        key(k)
        time.sleep(2.0)
    print(screen())
    sys.exit("install: %s did not reach %r" % (k, pat))


def boot_to(page, tmo=600):
    """Boot with both CDs attached: cd1 goes straight to the Welcome!
    page (no insert-CD prompt, that only appears when cd2 is missing).
    Also accepts the insert-CD prompt in case it shows up.  QEMU now and
    then hangs the CD boot on the 640x480 Warp logo (a known spinner in
    a 16-bit driver): reset after 90 s of blank text memory."""
    t0 = time.time()
    resets = 3
    last = None
    last_ch = time.time()
    while time.time() - t0 < tmo:
        t = screen()
        if "Welcome!" in t:
            return t
        if "Insert the OS/2 Warp CD-ROM" in t:
            send("ret")
        if t != last:
            last = t
            last_ch = time.time()
        elif time.time() - last_ch > 90 and resets > 0:
            # no text change for 90 s: the boot hung on the Warp logo
            # (the old text stays in VGA memory during the splash)
            resets -= 1
            log("boot stuck on the Warp logo: system_reset")
            gcmd("system_reset")
            last = None
            last_ch = time.time()
            time.sleep(5)
        time.sleep(0.5)
    print(screen())
    sys.exit("install: no Welcome! page")


def text_install():
    log("text phase: waiting for the Welcome! page")
    boot_to(r"Welcome!")
    send("ret")
    wait_s(r"Press Enter to begin", 120)
    send("ret")
    log("volumes too small -> LVM")
    wait_s(r"Volumes Too Small", 120)
    send("ret")
    wait_s(r"press Enter|Modifying", 120)
    send("ret")
    wait_s(r"Logical Volume Management Tool", 120)
    if "minimum size must be set installable" in screen():
        send("ret")
        wait_s(r"Logical Volume Management Tool - Logical View", 30)
        time.sleep(1)
    # The LVM menus do not repaint their highlight under QEMU (the
    # selection still moves with arrows; the screen stays the same until
    # Enter), so drive them by their defaults: every Enter below takes
    # the highlighted default, and hit() only resends Enter because a
    # dropped key is common.  The defaults take Create a new partition
    # -> Logical partition (LVM makes the first partition on free space
    # Primary anyway) -> beginning of free space -> A -> 499 MB, then in
    # Logical View Create a new volume -> not bootable -> compatibility
    # -> drive C: -> name os2 -> disk A -> Use existing partition ->
    # partition A.
    log("LVM: Physical View, name the disk A")
    hit("f5", r"Logical Volume Management Tool - Physical View")
    hit("ret", r"Enter a name for the disk")
    typ("A")
    time.sleep(0.5)
    hit("ret", r"A\s+499")
    log("LVM: create partition A (primary, all 499 MB)")
    for _ in range(6):
        key("tab")
        time.sleep(1.5)
        key("ret")
        time.sleep(2.5)
        if "Create a new partition" in screen():
            break
        key("esc")
        time.sleep(0.8)
    hit("ret", r"Logical partition|Create at the end of free space|"
               r"Create at the beginning of free space")
    key("down")        # Logical partition -> Primary partition
    time.sleep(1.5)
    hit("ret", r"Create at the end of free space|"
               r"Create at the beginning of free space")
    hit("ret", r"Enter a name for the partition")
    hit("ret", r"Enter a size for the partition")
    hit("ret", r"Primary\s+Available")
    log("LVM: Logical View, create volume os2 on C:")
    hit("f5", r"Logical Volume Management Tool - Logical View")
    hit("ret", r"Create a new volume")
    hit("ret", r"Choose the volume type|compatibility volume")
    hit("ret", r"Choose a drive letter|>C:<")
    hit("ret", r"Enter a name for the volume")
    typ("os2")
    time.sleep(0.5)
    hit("ret", r"Enter=continue")
    hit("ret", r"Choose a disk for the volume")
    hit("ret", r"Use existing partition")
    hit("ret", r"Choose partition")
    hit("ret", r"Enter a name for the partition")
    hit("ret", r"os2\s+C:")
    log("LVM: save and exit")
    hit("f3", r"Save the changes and exit")
    # Return -> Discard -> Save; the highlight is not repainted but the
    # arrows do move the selection, so two Downs then Enter takes Save.
    key("down")
    time.sleep(1.5)
    key("down")
    time.sleep(1.5)
    key("ret")
    wait_s(r"disk partitioning is complete|Ctrl\+Alt\+Del", 60)
    log("LVM: reboot via Ctrl+Alt+Del (flushes OS/2's lazy disk cache)")
    # A QEMU system_reset here loses the partition table still in
    # DISKCACHE=D,LW: the installer then hangs on the Warp logo.  Let
    # OS/2 reboot itself with Ctrl+Alt+Del.
    for _ in range(20):
        key("ctrl-alt-delete 200")
        time.sleep(1.5)
        t = screen()
        if "disk partitioning is complete" not in t and \
                "Ctrl, Alt, and Del" not in t:
            break
    time.sleep(3)
    boot_to(r"Welcome!")
    send("ret")
    wait_s(r"Press Enter to begin", 120)
    send("ret")
    hit("ret", r"Perform a long format|quick format")
    log("quick format, HPFS")
    key("down")        # long -> quick format
    time.sleep(1.5)
    hit("ret", r"Select the File System")
    hit("ret", r"Copying|Loading, please wait")
    boot_to(r"Welcome!")


def gui_changed(px_old, tmo=12):
    """Wait for the wizard screen to change (ignores nothing; the mouse
    does not move here, so any pixel difference is a repaint/advance)."""
    n = len(range(0, len(px_old), 3 * 101))
    t0 = time.time()
    while time.time() - t0 < tmo:
        time.sleep(0.4)
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            continue
        if not gui_is(w, h, px):
            return px
        same = sum(1 for i in range(0, len(px), 3 * 101)
                   if px[i:i + 3] == px_old[i:i + 3])
        if same < n * 0.99:
            return px
    return None


def changed_box(px_a, px_b, x, y):
    """True if pixels around (x,y) changed (a checkbox toggle is far too
    small for the 1% whole-screen test)."""
    w, h = 640, 480
    n = 0
    for yy in range(max(0, y - 18), min(h, y + 20)):
        for xx in range(max(0, x - 22), min(w, x + 22)):
            i = (yy * w + xx) * 3
            if px_a[i:i + 3] != px_b[i:i + 3]:
                n += 1
    return n > 8


def stable_px():
    """Wait for the wizard to stop repainting and return its screenshot."""
    for _ in range(40):
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            time.sleep(0.5)
            continue
        if not gui_is(w, h, px):
            time.sleep(0.5)
            continue
        time.sleep(0.8)
        try:
            w, h, px2 = shot("wiz")
        except RuntimeError:
            continue
        if px2 == px:
            return px
    sys.exit("install: the wizard screen never settled")


def click_next(x, y, label):
    for _ in range(5):
        px = stable_px()
        gat(x, y)
        px2 = gui_changed(px)
        if px2 is not None:
            return px2
    sys.exit("install: the click at (%d,%d) did not advance at %s" % (x, y, label))


def enter_next(label):
    for _ in range(5):
        px = stable_px()
        # send through the gui monitor socket: gcmd waits for the QEMU
        # prompt, so the key is not lost when the socket is switched back
        # to the console for the next screenshot
        gcmd("sendkey ret")
        px2 = gui_changed(px)
        if px2 is not None:
            return px2
    sys.exit("install: Enter did not advance at %s" % label)


def gui_install():
    if not os.environ.get("NOUP"):
        log("GUI phase: rebooting the disk into the System Configuration wizard")
        run([os.path.join(here, "up.sh")])
        con.__init__(W)             # up.sh replaced QEMU: reconnect monitors
        gui.S = None
        # the wizard installs display/printer drivers from the installation
        # CD; put cd2 (not the boot CD) in D: so it does not wait for it
        cd2 = W + "/dl/cd2.iso" if os.environ.get("VM_MODE") == "host" \
            else "/vm/dl/cd2.iso"
        gcmd('change ide0-cd1 "%s"' % cd2)
    wait_gui()
    # Panel order on this install: System Configuration -> Additional
    # Hardware Support -> Country/Region Information -> Select System
    # Default Printer -> Primary Display Driver Install -> Feature
    # selection -> Installing IBM OS/2 Warp Version 4 -> Information ->
    # Select the services -> Configuration.
    # Click Next by coordinates: Enter activates whatever control has
    # focus (on Installing info it goes to Previous).  The three dialogs
    # accept their default OK with Enter once the screen has settled.
    click_next(303, 443, "System Configuration")
    click_next(305, 443, "Additional Hardware Support")
    enter_next("Country/Region Information")
    enter_next("Select System Default Printer")
    enter_next("Primary Display Driver Install")
    click_next(300, 440, "Feature selection")
    click_next(351, 386, "Installing info")
    click_next(321, 372, "Information")
    log("Select the services: only TCP/IP")
    # uncheck File and Print Sharing and Netscape Communicator
    for x, y, label in ((168, 205, "File and Print Sharing"),
                        (168, 271, "Netscape Communicator")):
        for _ in range(5):
            px = stable_px()
            gat(x, y)
            time.sleep(0.6)
            try:
                w, h, px2 = shot("wiz")
            except RuntimeError:
                continue
            if changed_box(px, px2, x, y) or not gui_is(w, h, px2):
                break
        else:
            sys.exit("install: could not click %s" % label)
        time.sleep(0.8)
    click_next(211, 352, "Netscape warning OK")
    click_next(229, 361, "Select the services Next")
    log("Configuration: Install, OK")
    click_next(168, 430, "Configuration Install")
    click_next(211, 320, "complete installation OK")
    log("copying the components and updating the configuration (several minutes)")
    t0 = time.time()
    last_px = None
    last_ch = time.time()
    resets = 3
    while time.time() - t0 < 2400:
        time.sleep(8)
        try:
            w, h, px = shot("wiz")
        except RuntimeError:
            continue
        if (w, h) == (720, 400):
            time.sleep(1)
            t = screen()
            if "c0000005" in t or "GENPMI" in t:
                log("GRADD trap after the configuration update, as expected")
                return
        if px != last_px:
            last_px = px
            last_ch = time.time()
        elif time.time() - last_ch > 90 and resets > 0:
            resets -= 1
            log("boot stuck on the Warp logo: system_reset")
            gcmd("system_reset")
            last_px = None
            last_ch = time.time()
    sys.exit("install: no GRADD trap after the component copy")


def recover():
    log("recovery: reset, Alt+F1 -> RECOVERY CHOICES, F2 -> CMD prompt")
    # keep the console monitor socket open for the whole recovery: the
    # Alt+F1 spam and the screen reads must not flap between sockets
    ensure_con()
    con.mcmd("system_reset")
    time.sleep(1.5)
    t0 = time.time()
    t = ""
    while time.time() - t0 < 120:
        con.mcmd("sendkey alt-f1")
        time.sleep(0.4)
        t = con.screen()
        if "RECOVERY CHOICES" in t:
            break
    else:
        sys.exit("install: no RECOVERY CHOICES menu")
    for _ in range(6):
        send("f2")
        time.sleep(1.5)
        if "RECOVERY CHOICES" not in screen():
            break
    log("waiting for CHKDSK and the C:\\ prompt")
    wait_s(r"(?m)^\[C:[^\]]*\] *$", 420)
    log("saving C:\\CONFIG.SYS and rewriting it to a text-mode boot")
    con_cmd("copy c:\\config.sys a:\\config.sys")
    time.sleep(2)
    if os.environ.get("VM_MODE") == "host":
        mount_mtype(["mcopy", "-o", "-i", W + "/floppy.img", "::CONFIG.SYS",
                     W + "/config.sys"])
    else:
        podman(["mcopy", "-o", "-i", "/vm/floppy.img", "::CONFIG.SYS",
                "/vm/config.sys"])
    orig = open(os.path.join(W, "config.sys"), "rb").read().decode("latin-1")
    out = []
    for l in orig.splitlines():
        if l.startswith("PROTSHELL="):
            out.append("PROTSHELL=C:\\OS2\\CMD.EXE /K C:\\STARTUP.CMD")
        elif l.startswith("SET RUNWORKPLACE="):
            continue
        else:
            out.append(l)
    open(os.path.join(W, "config.new"), "wb").write(
        ("\r\n".join(out) + "\r\n").encode("latin-1"))
    open(os.path.join(W, "startup.cmd"), "wb").write(
        open(os.path.join(here, "startup.cmd"), "rb").read().replace(b"\n",
                                                                    b"\r\n"))
    if os.environ.get("VM_MODE") == "host":
        mount_mtype(["mcopy", "-o", "-i", W + "/floppy.img",
                     W + "/config.new", "::CONFIG.NEW"])
        mount_mtype(["mcopy", "-o", "-i", W + "/floppy.img",
                     W + "/startup.cmd", "::STARTUP.CMD"])
    else:
        podman(["mcopy", "-o", "-i", "/vm/floppy.img", "/vm/config.new",
                "::CONFIG.NEW"])
        podman(["mcopy", "-o", "-i", "/vm/floppy.img", "/vm/startup.cmd",
                "::STARTUP.CMD"])
    con_cmd("copy a:\\config.new c:\\config.sys")
    con_cmd("copy a:\\startup.cmd c:\\startup.cmd")
    t = con_cmd('find "PROTSHELL" c:\\config.sys')
    if "CMD.EXE" not in t:
        sys.exit("install: CONFIG.SYS was not written")
    log("rebooting into the text-mode CMD prompt")
    ensure_con()
    con.mcmd("system_reset")
    time.sleep(1.5)
    wait_s(r"(?m)^\[C:[^\]]*\] *$", 420)
    log("installed: text-mode CMD prompt is up; run provision.sh next")


def main():
    if os.environ.get("VM_MODE") != "host":
        pass
    text_install()
    gui_install()
    recover()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "recover":
        recover()
    elif len(sys.argv) > 1 and sys.argv[1] == "gui":
        gui_install()
        recover()
    else:
        main()
