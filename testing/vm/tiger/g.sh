#!/bin/sh
# g.sh CMD: run a command as gork on the Tiger VM over ssh.  OpenSSH 3.8 on
# the guest wants old algorithms and accepts a 1024-bit RSA host key, and
# today's ssh client accepts those only when told to.
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root tiger)
exec ssh -q -i "$W/id_tiger" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1,diffie-hellman-group-exchange-sha1 \
  -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa -o RequiredRSASize=1024 \
  -o ConnectTimeout=120 -o ServerAliveInterval=60 -p 2328 gork@127.0.0.1 "$@"
