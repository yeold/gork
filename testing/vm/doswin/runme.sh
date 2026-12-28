#!/bin/sh
# runme.sh: the Windows Me VM with its card on a hub with the user network
# and a gork-relay (udp:127.0.0.1:8097), as run9x.sh otherwise.
cd /vm/me && rm -f stop
while [ ! -e stop ]; do
    rm -f /vm/mon.sock
    qemu-system-i386 -M pc -cpu pentium2 -m 128 -vga cirrus -display none \
        -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
        -drive file=g.img,format=raw,if=floppy \
        -drive file=c.img,format=raw,if=ide,index=0 \
        -drive file=d.img,format=raw,if=ide,index=1 \
        -netdev user,id=u0 \
        -netdev socket,id=s0,udp=127.0.0.1:8097,localaddr=127.0.0.1:8099 \
        -netdev hubport,id=h0,hubid=0,netdev=u0 -netdev hubport,id=h1,hubid=0,netdev=s0 \
        -netdev hubport,id=n0,hubid=0 -device ne2k_pci,netdev=n0 -no-reboot \
        -icount shift=3 -boot order=c
done
