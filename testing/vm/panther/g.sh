#!/bin/sh
# g.sh CMD: run a command on the Panther VM over ssh.  The guest's old
# OpenSSH wants old algorithms and accepts only a small RSA key.
here=$(cd "$(dirname "$0")" && pwd)
. "$here/../lib/vm.sh"
W=$(vm_root panther)
exec ssh -q -i "$W/id_panther" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
  -o KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1,diffie-hellman-group-exchange-sha1 \
  -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  -o Ciphers=+aes128-cbc,3des-cbc,aes256-cbc \
  -o MACs=+hmac-sha1 -o RequiredRSASize=1024 \
  -o ConnectTimeout=60 -o ServerAliveInterval=60 -p 2329 "${PANTHER_USER:-root}@127.0.0.1" "$@"
