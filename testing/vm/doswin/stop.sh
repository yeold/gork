#!/bin/sh
touch /vm/stop; python3 /vm/m.py raw quit >/dev/null 2>&1; sleep 2
