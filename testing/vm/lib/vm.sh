# Shared shell helpers for testing/vm/<os>/ scripts.  POSIX sh.
#
# The work directory of a VM is $GORK_VM/<os> (GORK_VM defaults to
# ~/.cache/gork-vm): the media goes there, the qcow2 or disk images, the
# serial log and sockets, and xfer/ is what the guest fetches over HTTP
# from 10.0.2.2:8000 (--subnet, QEMU's user network: 10.0.2.2 is the host).
#
# The emulator is qemu-system-x86_64 from the host when there is one,
# otherwise podman with testing/vm/lib/Containerfile.qemu (tag
# gork-vm-qemu, built on first use).  In the podman case the work
# directory is mounted at /vm in the container; paths on the QEMU command
# line are rewritten from $work to /vm.  The container is named
# gork-vm-<os> and is killed by vm_stop.
#
# Variables: GORK_VM (base directory), MEM, SMP, KVM=1 (host KVM if
# /dev/kvm is there), VM_TARBALL (provision.sh: source tarball to send
# instead of the working tree).

vm_root() { echo "${GORK_VM:-$HOME/.cache/gork-vm}/$1"; }

vm_die() { echo "vm: $*" >&2; exit 1; }

# vm_fetch URL FILE SHA256: download FILE from URL unless it is there, and
# check its SHA-256 (empty SHA256: just fetch).
vm_fetch() {
    url=$1 file=$2 sha=$3
    mkdir -p "$(dirname "$file")"
    if [ ! -f "$file" ]; then
        echo "vm: fetching $url"
        curl -fL -o "$file.part" "$url" || { rm -f "$file.part"; vm_die "fetch failed: $url"; }
        mv "$file.part" "$file"
    fi
    if [ -n "$sha" ]; then
        got=$(sha256sum "$file" | awk '{print $1}')
        [ "$got" = "$sha" ] || vm_die "$file: sha256 $got, expected $sha"
    fi
}

# vm_mode: host or podman (or fail).
vm_mode() {
    if [ -n "$VM_MODE" ]; then echo "$VM_MODE"; return; fi
    if command -v "${VM_QEMU_BIN:-qemu-system-x86_64}" >/dev/null 2>&1; then
        echo host
    elif command -v podman >/dev/null 2>&1; then
        echo podman
    else
        vm_die "neither ${VM_QEMU_BIN:-qemu-system-x86_64} nor podman is installed"
    fi
}

# vm_image: build the QEMU container image on first use (podman mode).
VM_IMAGE=${VM_IMAGE:-gork-vm-qemu}
vm_image() {
    here=$(dirname "$0")
    cf=$here/../lib/Containerfile.qemu
    [ -f "$cf" ] || cf=$here/Containerfile.qemu
    podman image exists "$VM_IMAGE" 2>/dev/null && return 0
    echo "vm: building $VM_IMAGE from $cf"
    podman build -q -t "$VM_IMAGE" -f "$cf" "$(dirname "$cf")" >/dev/null
}

# vm_qemu_start NAME WORKDIR ARGS...: start QEMU in the background.
# In podman mode the container is detached; in host mode qemu is detached
# with setsid and its pid is left in $WORK/qemu.pid.
vm_qemu_start() {
    name=$1 work=$2; shift 2
    case $(vm_mode) in
    host)
        accel=""
        [ "$KVM" = 1 ] && [ -w /dev/kvm ] && accel="-enable-kvm -cpu max"
        setsid "${VM_QEMU_BIN:-qemu-system-x86_64}" $accel "$@" >"$work/qemu.log" 2>&1 </dev/null &
        echo $! > "$work/qemu.pid"
        ;;
    podman)
        vm_image
        dev=""
        [ "$KVM" = 1 ] && [ -w /dev/kvm ] && dev="--device /dev/kvm"
        accel=""
        [ "$KVM" = 1 ] && [ -w /dev/kvm ] && accel="-enable-kvm -cpu max"
        # rewrite absolute paths under $work to /vm; one argument per line,
        # then split on newlines only, so arguments with spaces survive
        nl='
'
        accel2=$accel
        for a in "$@"; do
            a=$(printf '%s' "$a" | sed "s|$work|/vm|g")
            accel2="$accel2$nl$a"
        done
        oldifs=$IFS
        IFS=$nl
        # shellcheck disable=SC2086
        set -- $accel2
        IFS=$oldifs
        podman rm -f "gork-vm-$name" >/dev/null 2>&1
        podman run -d --name "gork-vm-$name" $dev -v "$work:/vm:z" \
            "$VM_IMAGE" "${VM_QEMU_BIN:-qemu-system-x86_64}" "$@" >/dev/null
        ;;
    esac
}

# vm_stop NAME WORKDIR: stop the VM.
vm_stop() {
    name=$1 work=$2
    case $(vm_mode) in
    host)
        if [ -f "$work/qemu.pid" ]; then
            kill "$(cat "$work/qemu.pid")" 2>/dev/null
            rm -f "$work/qemu.pid"
        fi
        ;;
    podman)
        podman rm -f "gork-vm-$name" >/dev/null 2>&1
        ;;
    esac
}

# vm_httpd_start WORKDIR: serve $WORK/xfer to the guest at 10.0.2.2:8000,
# from the same network namespace as QEMU (the host, or the container).
vm_httpd_start() {
    work=$1
    case $(vm_mode) in
    host)
        if [ -f "$work/httpd.pid" ] && kill -0 "$(cat "$work/httpd.pid")" 2>/dev/null; then
            return 0
        fi
        (cd "$work/xfer" && exec python3 -m http.server 8000 \
            --bind 127.0.0.1 >"$work/httpd.log" 2>&1 </dev/null) &
        echo $! > "$work/httpd.pid"
        ;;
    podman)
        podman exec -d "gork-vm-$(basename "$work")" \
            sh -c 'cd /vm/xfer && exec python3 -m http.server 8000' \
            >/dev/null 2>&1
        ;;
    esac
}

# vm_wait LOGFILE PATTERN [SECONDS]: wait for PATTERN in the serial log.
vm_wait() {
    log=$1 pat=$2 tmo=${3:-120}
    i=0
    while ! grep -q "$pat" "$log" 2>/dev/null; do
        i=$((i + 1))
        [ "$i" -gt "$tmo" ] && vm_die "timed out waiting for '$pat' in $log"
        sleep 1
    done
}
