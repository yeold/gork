#!/bin/sh
touch /vm/nt4/stop; python3 /vm/m.py raw quit >/dev/null 2>&1; sleep 2
