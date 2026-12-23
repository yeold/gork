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


def down(n, gap=0.8):
    for _ in range(n):
        old = screen()
        for _ in range(4):
            con.mcmd("sendkey down")
            time.sleep(gap)
            if screen() != old:
                break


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


def boot_to(page, tmo=300):
    """Wait for the insert-CD prompt, Enter, and wait for page."""
    wait_s(r"Insert the OS/2 Warp CD-ROM", tmo)
    send("ret")
    wait_s(page, 120)


def text_install():
    log("text phase: waiting for the CD prompt")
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
    log("LVM: Physical View, name the disk A, allocate it")
    send("f5")
    wait_s(r"Physical View", 30)
    send("ret")
    wait_s(r"Change the disk name|Enter a name for the disk", 30)
    send("ret")                     # Change the disk name (default)
    wait_s(r"Enter a name for the disk", 30)
    con.typ("A")
    time.sleep(0.5)
    send("ret")
    wait_s(r"A\s+499", 30)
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
        send("ret")
        time.sleep(0.8)
        if "Enter a name for the partition" in screen():
            send("ret")
        time.sleep(0.8)
        if "Enter a size" in screen():
            send("ret")
    wait_s(r"Primary\s+Available", 30)
    log("LVM: Logical View, create volume os2 on C:")
    send("f5")
    wait_s(r"Logical View", 30)
    send("ret")
    wait_s(r"Create a new volume", 30)
    down(11, 0.8)                   # Expand .. Create a new volume
    send("ret")
    wait_s(r"does not need to be bootable|can be made bootable", 30)
    send("ret")                     # not bootable
    wait_s(r"compatibility volume|LVM volume", 30)
    send("ret")                     # compatibility volume
    wait_s(r"drive letter|Enter a name for the volume", 30)
    if "Enter a name for the volume" not in screen():
        send("ret")                 # choose the default drive letter
        wait_s(r"Enter a name for the volume", 30)
    con.typ("os2")
    time.sleep(0.5)
    send("ret")
    wait_s(r"Choose a disk|Use existing partition", 30)
    if "Choose a disk" in screen():
        send("ret")
        time.sleep(1)
    wait_s(r"Use existing partition", 30)
    send("ret")                     # Use existing partition (default)
    wait_s(r"Choose partition|Enter a name for the partition", 30)
    if "Choose partition" in screen():
        send("ret")
        time.sleep(1)
    wait_s(r"Enter a name for the partition", 30)
    send("ret")                     # name [ A ]
    wait_s(r"os2\s+C:", 60)
    log("LVM: save and exit")
    send("f3")
    wait_s(r"Save the changes and exit", 30)
    down(2, 1.0)                    # Return -> Discard -> Save
    send("ret")
    wait_s(r"disk partitioning is complete|Ctrl\+Alt\+Del", 60)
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
