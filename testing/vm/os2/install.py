#!/usr/bin/env python3
"""install.py: install OS/2 Warp 4.52 into $GORK_VM/os2/os2.qcow2 from
the two CDs, without a pair of eyes.

Run it after `testing/vm/os2/up.sh i` (blank 500 MB disk, booted from
cd1.iso with cd2.iso attached).  It drives:

  1. the text-mode phase on the VGA console (con.py / lib/vmcon.py):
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
from con import Os2

W = gui.W
VM_IMAGE = os.environ.get("VM_IMAGE", "gork-vm-os2-qemu")
con = Os2(W)
GREY = b"\xcf\xcf\xcf"


def log(msg):
    print("install: " + msg, flush=True)


def screen():
    return con.screen()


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
        con.mcmd("sendkey " + k)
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
        con.mcmd("sendkey ret")
        time.sleep(0.8)
    print(screen())
    sys.exit("install: Enter did not reach %r" % pat)


def down(n, gap=1.1):
    """Move a menu highlight; the text does not change, so just space the
    keys out (arrows move when sent slowly enough)."""
    for _ in range(n):
        con.mcmd("sendkey down")
        time.sleep(gap)


def gui_is(w, h, px):
    """True when a screenshot is the PM installer wizard (grey window),
    False on the blue boot logo or a text screen."""
    if (w, h) != (640, 480):
        return False
    grey = sum(1 for i in range(0, len(px), 3 * 97)
               if px[i:i + 3] == GREY)
    return grey > 100


def wait_gui(tmo=420):
    t0 = time.time()
    while time.time() - t0 < tmo:
        w, h, px = gui.shot("wiz")
        if gui_is(w, h, px):
            return True
        time.sleep(2)
    sys.exit("install: the graphical installer did not appear")


def gui_wait_change(px_old, tmo=120):
    """Wait until the wizard screen changes (the panel advanced)."""
    t0 = time.time()
    while time.time() - t0 < tmo:
        time.sleep(1.5)
        w, h, px = gui.shot("wiz")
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
        con.mcmd("sendkey " + k)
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
    stuck = None
    while time.time() - t0 < tmo:
        t = screen()
        if "Welcome!" in t:
            return t
        if "Insert the OS/2 Warp CD-ROM" in t:
            send("ret")
        if "Loading, please wait" in t:
            stuck = None
            time.sleep(2)
            continue
        if t.strip():
            stuck = None
        else:
            if stuck is None:
                stuck = time.time()
            elif time.time() - stuck > 90 and resets > 0:
                resets -= 1
                log("boot stuck on the Warp logo: system_reset")
                gui.cmd("system_reset")
                stuck = None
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
    log("LVM: Physical View, name the disk A, allocate it")
    hit("f5", r"Logical Volume Management Tool - Physical View")
    send("ret")
    wait_s(r"Change the disk name|Enter a name for the disk", 30)
    send("ret")                     # Change the disk name (default)
    wait_s(r"Enter a name for the disk", 30)
    con.typ("A")
    time.sleep(0.5)
    hit("ret", r"A\s+499")
    # allocate the whole free space to partition A
    send("ret")
    time.sleep(1.0)
    t = screen()
    if "Allocate from free space" in t:
        for _ in range(4):
            t = screen()
            if "Change the disk name" in t:
                send("up", 3, 0.9)   # Change the disk name -> Allocate
                break
            time.sleep(0.5)
        hit("ret", r"Primary\s+Available|Enter a name for the partition|Enter a size")
        if "Enter a name for the partition" in screen():
            hit("ret", r"Primary\s+Available|Enter a size")
        if "Enter a size" in screen():
            hit("ret", r"Primary\s+Available")
    wait_s(r"Primary\s+Available", 30)
    log("LVM: Logical View, create volume os2 on C:")
    hit("f5", r"Logical Volume Management Tool - Logical View")
    hit("ret", r"Create a new volume")
    time.sleep(1.5)
    # in Logical View with no volume yet, Create a new volume is the
    # (only enabled) default item: Enter opens its submenu
    hit("ret", r"does not need to be bootable|can be made bootable")
    hit("ret", r"compatibility volume|LVM volume")
    hit("ret", r"drive letter|Enter a name for the volume")
    if "Enter a name for the volume" not in screen():
        hit("ret", r"Enter a name for the volume")
    con.typ("os2")
    time.sleep(0.5)
    hit("ret", r"Choose a disk|Use existing partition")
    if "Choose a disk" in screen():
        hit("ret", r"Use existing partition")
    hit("ret", r"Choose partition|Enter a name for the partition")
    if "Choose partition" in screen():
        hit("ret", r"Enter a name for the partition")
    hit("ret", r"os2\s+C:")
    log("LVM: save and exit")
    hit("f3", r"Save the changes and exit")
    down(2, 1.0)                    # Return -> Discard -> Save
    hit("ret", r"disk partitioning is complete|Ctrl\+Alt\+Del")
    log("LVM: reboot into the installation")
    gui.cmd("system_reset")
    boot_to(r"Welcome!")
    send("ret")
    wait_s(r"Press Enter to begin", 120)
    send("ret")
    wait_s(r"Installation Volume Selection|Accept the volume", 120)
    send("ret")                     # accept volume C
    wait_s(r"Perform a long format|quick format", 120)
    log("quick format, HPFS")
    send("down")                    # long -> quick format
    time.sleep(0.4)
    send("ret")
    wait_s(r"Select the File System", 120)
    send("ret")                     # HPFS
    log("copying the base system files (a minute)")
    wait_s(r"Copying|Loading, please wait", 120)
    wait_s(r"Welcome!", 420)


def gui_install():
    log("GUI phase: rebooting the disk into the System Configuration wizard")
    run([os.path.join(here, "up.sh")])
    wait_gui()
    w, h, px = gui.shot("wiz")
    # 1. System Configuration: Next (the mouse click the wizard needs)
    gui.at(309, 443)
    px = gui_wait_change(px)
    if px is None:
        sys.exit("install: the first wizard panel did not advance")
    # 2. Additional Hardware Support: Next (default button, Enter)
    con.mcmd("sendkey ret")
    time.sleep(2.5)
    # 3. Primary Display Driver Install: OK
    con.mcmd("sendkey ret")
    time.sleep(3)
    # 4. Feature selection: Next
    con.mcmd("sendkey ret")
    time.sleep(3)
    # 5. Installing IBM OS/2 Warp Version 4 info: Next
    con.mcmd("sendkey ret")
    time.sleep(3)
    # 6. Information (name/company, empty): Next
    con.mcmd("sendkey ret")
    time.sleep(4)
    log("Select the services: only TCP/IP")
    gui.at(168, 205)                # uncheck File and Print Sharing
    time.sleep(1)
    gui.at(168, 271)                # uncheck Netscape Communicator
    time.sleep(1.5)
    con.mcmd("sendkey ret")         # OK on the Netscape warning
    time.sleep(2.5)
    gui.at(230, 361)                # Next
    time.sleep(4)
    log("Configuration: Install, OK")
    gui.at(172, 428)
    time.sleep(3)
    con.mcmd("sendkey ret")         # OK to copy the files
    log("copying the components and updating the configuration (several minutes)")
    t0 = time.time()
    while time.time() - t0 < 2700:
        time.sleep(10)
        w, h, px = gui.shot("wiz")
        if (w, h) == (720, 400):
            time.sleep(2)
            t = screen()
            if "c0000005" in t or "GENPMI" in t:
                log("GRADD trap after the configuration update, as expected")
                return
    sys.exit("install: no GRADD trap after the component copy")


def recover():
    log("recovery: reset, Alt+F1 -> RECOVERY CHOICES, F2 -> CMD prompt")
    gui.cmd("system_reset")
    t0 = time.time()
    t = ""
    while time.time() - t0 < 120:
        con.mcmd("sendkey alt-f1")
        time.sleep(0.4)
        t = screen()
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
    con.cmd("copy c:\\config.sys a:\\config.sys")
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
    con.cmd("copy a:\\config.new c:\\config.sys")
    con.cmd("copy a:\\startup.cmd c:\\startup.cmd")
    t = con.cmd('find "PROTSHELL" c:\\config.sys')
    if "CMD.EXE" not in t:
        sys.exit("install: CONFIG.SYS was not written")
    log("rebooting into the text-mode CMD prompt")
    gui.cmd("system_reset")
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
    else:
        main()
