#!/usr/bin/env python3
"""install.py: configure BeOS 5 PE Max Edition networking on a fresh
$GORK_VM/beos/disk.img (a copy of dl/maxfix.img), driven through the
QEMU monitor with gui.py.

Run after `testing/vm/beos/up.sh i`.  The Max live image boots to a
Terminal (UserBootscript); alert dialogs (the Deskbar error, and "Not
enough free disk space to create a swap file") can appear on top and
must be cleared first.  The script waits for the Terminal to be drawn,
sets Identity (host beos, DNS 10.0.2.3/0.0.0.0), configures the Realtek
8139 interface (10.0.2.15/255.255.255.0, gateway 10.0.2.2), enables the
FTP and Telnet servers with login baron, saves (Save asks "Restart
networking?" -> Restart), saves again and stops QEMU.

Click points are the fixed 640x480 BeOS controls, calibrated with
Pillow screenshots on QEMU 10.
"""
import os, sys, time
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import gui

def wait(s):
    time.sleep(s)

def bright(px, w, h, x0, y0, x1, y1):
    return gui.bright(w, h, px, x0, y0, x1, y1)

def count_bright(px, w, h, x0, y0, x1, y1):
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            p = (y * w + x) * 3
            if px[p] > 170 and px[p + 1] > 170 and px[p + 2] > 170:
                n += 1
    return n

print("== boot: clear alerts and wait for the Terminal")
t = 0
while t < 240:
    w, h, px = gui.shot("chk")
    if (w, h) != (640, 480):
        wait(1); t += 1; continue
    if bright(px, w, h, 300, 55, 340, 75) > 60:      # Deskbar error
        print("   Deskbar error: OK")
        gui.at(432, 200); wait(2)
    elif bright(px, w, h, 300, 95, 340, 115) > 60:   # no swap file
        print("   swap alert: OK")
        gui.at(430, 154); wait(2)
    elif count_bright(px, w, h, 5, 55, 150, 90) > 10:
        # Terminal "Welcome to the BeOS shell." is drawn and no alert
        break
    else:
        wait(1)
    t += 1
else:
    sys.exit("install.py: BeOS desktop did not come up")
wait(25)     # let Tracker/net_server finish starting; Network exits if
             # launched during the first seconds of the desktop

print("== Network prefs: identity and interface")
gui.at(100, 100); wait(0.5)
gui.typ("/boot/beos/preferences/Network &\n", delay=0.2)
t = 0
while t < 90:
    w, h, px = gui.shot("chk")
    if (w, h) != (640, 480):
        wait(1); t += 1; continue
    if bright(px, w, h, 300, 55, 340, 75) > 60:
        gui.at(432, 200); wait(2)
    elif bright(px, w, h, 300, 95, 340, 115) > 60:
        gui.at(430, 154); wait(2)
    elif bright(px, w, h, 200, 178, 300, 195) > 50:
        break
    wait(1); t += 1
else:
    sys.exit("install.py: Network prefs did not open")
wait(1)
gui.at(220, 185); wait(0.4); gui.typ("beos", delay=0.18)
gui.at(450, 157); wait(0.4); gui.typ("10.0.2.3", delay=0.18)
gui.at(450, 185); wait(0.4); gui.typ("0.0.0.0", delay=0.18)
gui.at(250, 245); wait(0.5)      # select the Realtek 8139 row
gui.at(476, 244); wait(1.5)      # Settings...
gui.at(350, 244); wait(0.3); gui.key("backspace", 20)
gui.typ("10.0.2.15", delay=0.18)
gui.at(350, 293); wait(0.3); gui.typ("10.0.2.2", delay=0.18)
gui.at(432, 343); wait(1.0)      # Done

print("== Services: FTP and Telnet, login baron")
gui.at(181, 106); wait(1.0)      # Services tab
gui.at(126, 156); wait(0.3)      # FTP server
gui.at(126, 178); wait(0.3)      # Telnet server
gui.at(162, 208); wait(1.0)      # Login info...
gui.at(350, 200); wait(0.3); gui.typ("baron", delay=0.18)
gui.at(420, 278); wait(1.0)      # Done
gui.at(434, 184); wait(1.0)      # Empty password? OK
gui.at(420, 278); wait(1.0)      # Done again

print("== save and restart networking")
gui.at(488, 373); wait(2)        # Save -> "Restart networking?" dialog
gui.at(423, 163); wait(12)       # Restart, let it finish
gui.at(488, 373); wait(10)       # Save again, let BFS flush
gui.shot("end")
gui.cmd("quit")
print("install.py: BeOS network configured on disk.img (run up.sh)")
