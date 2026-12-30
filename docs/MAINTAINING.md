# Maintaining gork

For whoever cuts releases and keeps the builds running.
[HACKING.md](HACKING.md) is about the source, [BUILD.md](BUILD.md) about
building on each system.

## Branches and versions

- Work happens on `dev`, on Forgejo only. `master` (Forgejo) and `main`
  (GitHub) are one history, made of commits cherry-picked from `dev`,
  leaving out what belongs to the development setup only (`AGENTS.md`,
  `CLAUDE.md`, `memory-bank/`):
  `git push origin master && git push github master:main`.
  Keep such files in commits of their own, so that the rest picks
  cleanly. From 2026-10-19 to 2026-11-02 `dev` was that history too;
  before that the three were copied commit by commit, and the old
  Forgejo history is kept under the tags `old-dev` and `old-master`.
- The version is in four places, changed together: `configure.ac`,
  `gork.spec`, the top of `debian/changelog`, and the fallback `VERSION`
  in `main.c`. A beta is `X.Y~beta` there and `vX.Y-beta` as a tag.
- A `v0.*` tag is published as a pre-release, anything else as a release.

## What a release carries

| Package | Built by | Checked by |
|---|---|---|
| `gork-<v>.tar.gz` (source) | Jenkins, `make dist` | builds the RPM and the deb |
| `.rpm`, `.src.rpm` (x86-64) | Jenkins, Fedora | the rpm stage fails if the package still requires `libncurses`, since curses is linked in so that it runs past Fedora (openSUSE needs that: its curses is `--enable-reentrant`, and a Fedora-linked binary dies there on `undefined symbol: curscr`) |
| `.deb` (amd64) | Jenkins, Debian stable | |
| `gork-<v>-linux-<arch>.tar.gz`, ten CPUs, static | Jenkins, `linuxbuild.sh` | `testing/linuxtest.sh`: the suite under qemu-user |
| `gork-<v>-{freebsd,netbsd,openbsd}-{amd64,arm64}.tar.gz`, static | Jenkins, `bsdbuild.sh` (clang against each release's base sets) | `testing/bsdtest.py`: `vmcheck.sh` on the release's own image in QEMU, then the TUI on that console (the trust question, the hint line, `/quit`) |
| `gork-<v>-uefi.zip` (`gorkx64.efi`, `gorkaa64.efi`), and `-uefi-nonet.zip` | Jenkins, `uefibuild.sh` (clang) | `testing/uefitest.py`: the UEFI shell under OVMF and AAVMF, and on gork's own TCP/IP under OVMF and U-Boot, in QEMU |
| `gork-<v>-barebox-arm64.zip` (barebox with a `gork` command) | Jenkins, `bareboxbuild.sh` (barebox 2026.09, aarch64 gcc) | `testing/bareboxtest.py`: at barebox's prompt in QEMU's arm64 `virt` machine, on gork's own TCP/IP |
| `gork-<v>-grub-x64.zip`, `gork-<v>-grub-aa64.zip`, `gork-<v>-grub-i386.zip`, `gork-<v>-grub-of.zip` (GRUB with a `gork` module, and `gork.mod`) | Jenkins, `grubbuild.sh` (GRUB 2.14, gcc in `debian:bookworm`: its automake 1.16 is the one GRUB 2.14 was generated with; aarch64-linux-gnu gcc for aa64, powerpc-linux-gnu gcc for of) | `testing/grubtest.py`: at GRUB's prompt under OVMF and AAVMF in QEMU, on gork's own TCP/IP; for i386 and of, fetched over TFTP (PXE or SLOF) and run from a `grub.cfg` |
| `gork-<v>-dos.zip` (386, DJGPP), and `-dos-nonet.zip` | Jenkins, `dosbuild.sh` | `testing/dostest.py` on FreeDOS in QEMU |
| `gork-<v>-dos16.zip` (8086, Open Watcom), and `-dos16-nonet.zip` | Jenkins, `dos16build.sh` | the same, and `testing/dosboxtest.py` on an 8086 and a 286 in DOSBox-X |
| `gork-<v>-win32-legacy.zip` (`gork.exe`, `gorknt3.exe`), and `-win32-legacy-nonet.zip` | Jenkins, `winbuild.sh` | `testing/wintest.py` under Wine; again on Windows by GitHub Actions |
| `gork-<v>-mac68k.zip` (`gork.bin` as MacBinary, and `gork.dsk`) | Jenkins, `macbuild.sh` (Retro68, from a pinned commit) | `testing/mactest.py`: System 7.5.3 in Basilisk II, eighteen checks including the TUI (trust prompt, reply in the pane, `/quit`); run only when the agent's cache holds a Mac ROM, so the package is built either way. New in 2026-11-02: until `aacbefe` the stage built into the cache and never reached `out/` (see "Making a release", step 6) |
| `gork-<v>-kolibrios.zip` (`gork.kex`) | Jenkins, `kobuild.sh` (kos32-gcc, from a pinned release) | `testing/kostest.py`: the LiveCD in QEMU, a tool_use round trip, the TUI and the resolver |
| `gork-<v>-win32.zip` (Cygwin) | GitHub Actions, `cygpack.sh` | `testing/cygpacktest.py` |
| `gork-<v>-macos.pkg`, `-macos.tar.gz` (universal, unsigned) | GitHub Actions (`macos-15-intel`, Intel; `-arch arm64 -arch x86_64`, checked with `lipo`) | `testing/looptest.py` on the x86_64 slice |

The Linux binaries are static glibc ones. They resolve host names without
the system's libc all the same (tried on Alpine, which has none).

## Making a release

1. Set the version in the four places, with a `debian/changelog` entry:
   its text becomes the release notes.
2. Cherry-pick the new commits onto `master`, push it to `master` and
   `main`, and wait for both builds to pass.
3. Tag `vX.Y` (annotated, "gork X.Y") and push it to GitHub first, then
   to Forgejo. Jenkins builds from Forgejo, started by its webhook: it
   builds the tag, creates the release on GitHub and on Forgejo and
   uploads its packages (`release.sh`); the debs, RPMs and tarballs also
   go to Forgejo's package registry. GitHub Actions builds the same tag,
   waits for the release to exist and adds the macOS and Cygwin packages,
   so those two are on GitHub only. The tag must be on GitHub before
   Jenkins reaches `release.sh`, or GitHub makes its own from `main`.
4. If the Cygwin job of the tag run fails, the release lacks
   `gork-<v>-win32.zip`. Fix the job on `main`: its next build adds the
   package to the release of the version in the tree, when that release
   has none. (1.0 got its package that way.)
5. An asset that is already on a release makes its upload fail. To
   replace one, delete the release on that forge and run the tag build
   again; never start a second build of a tag otherwise.
6. For the 68k Mac package specifically, `aacbefe` (2026-11-02) is the
   first commit whose `mac` stage writes `gork-<v>-mac68k.zip` into
   `out/`; before it the stage built into the cache and nothing was
   published. That commit has only ever run on `dev`, so the first
   release that carries the Mac package must cherry-pick it and then
   check one `master` build: its archived `out/` should hold
   `gork-<v>-mac68k.zip`. Do that check **before** tagging, not after.
   Done on 2026-11-03: `aacbefe` and `596211e` picked onto `master`, one
   build (#36) SUCCESS with the package archived and all sixteen
   `mactest.py` checks run on it (the TUI checks followed in 2026-12).

## Jenkins

Jenkins is at http://osgiliath.selea.internal:8080 and reads Forgejo, not
GitHub: `gork` builds `master` and the `v*` tags, `gork-relay` builds its
`main` and tags, both started by Forgejo's webhooks (push, create,
delete). The old `main` job is gone.

The standalone `gork-packages` job (GitHub `main`, polled every 15
minutes) was deleted on 2026-12-17.  It ran the same Jenkinsfile as
`gork/master` on the same commits, so every push put two full matrices on
the agent's two executors (22 parallel docker/QEMU stages on one host)
and branches failed on timeouts while the same tree passed alone.  Never
add a second job running this Jenkinsfile.  The pipeline has
`disableConcurrentBuilds(abortPrevious: true)`, `failFast true`, a 120
minute timeout and keeps artifacts for 5 builds; tag only after one quiet
matrix passes on the commit, and fix a branch that times out alone by
finding the race, not by raising its deadline again.

Two sets of tokens, and they fail differently:

- `github-release-token` and `forgejo-release-token` (Secret text) are
  handed to `release.sh` as `$GITHUB_TOKEN` and `$FORGEJO_TOKEN`. A bad
  one fails only its own upload, and a dead Forgejo token fails the
  `release` stage with `curl: (22) ... 401` after the GitHub loop has
  already run: check both forges before re-running, and delete a release
  first if its assets are already there.
- `forgejo-release-token` held a PAT that had been revoked on Forgejo
  (2026-11-03): a `401 access token does not exist` means the token is
  gone server side, where a wrong credential *ID* stops the stage in
  `withCredentials` before any `sh` runs. It is now a copy of the `forgejo`
  PAT's value, so rotating that one means updating this one too. Check
  both without a release, by asking the API from the script console:
  `/api/v1/user` and `/api/v1/repos/yeold/gork/releases/tags/v1.5` with
  `token <pat>` should be 200 on Forgejo, and
  `/repos/yeold/gork/releases/tags/v1.5` with `Bearer <pat>` on GitHub.
- The Gitea plugin has Personal Access Tokens of its own (`forgejo`,
  `forgejo-jenkins-token`) for checkout and commit statuses. Without
  `read:user` among their scopes the build dies in checkout
  (`fetchRepository`, 401) and posts no status, though the build log
  still reports the SCM notifier's own 401.

A change to a job's configuration makes Jenkins build the tags under
seven days old once more, on its own: stop such a build before its
`release` stage, or it will try to upload assets that already exist.

## Tests

| Suite | What it runs |
|---|---|
| `python3 testing/looptest.py ./gork` | The Unix build against fake APIs: 35 checks; those of the TUI or MCP are skipped when the build has none |
| `python3 testing/fakeacp.py ./gork` | The `--acp` front end, driven as an editor would: initialize, session/new, a prompt, a tool call approved and one refused, a cancel in the middle of a reply, exit; eight checks |
| `python3 testing/fakea2a.py ./gork` | The `--a2a` server, driven as an A2A client would: the agent card, `message/send` and `tasks/get`, a write declined without `--trust` and approved with it, the `message/stream` SSE events, a push-notification webhook (URL and secret), `tasks/cancel` and bearer auth; ten checks |
| `python3 testing/tlstest.py ./gork` | A build `--with-openssl`: TLS straight to a fake API, the certificate checked; three checks |
| `python3 testing/serialtest.py ./gork` | A build `--with-serial`: over a pseudo-terminal, against a relay the script plays; six checks |
| `python3 testing/wintest.py [wine] gork.exe` | The legacy Windows programs: batch mode, and under Wine the TUI with `/save` and `/load` |
| `python3 testing/dostest.py ZIP` | Either DOS zip on FreeDOS in QEMU: ten checks, the TUI among them |
| `python3 testing/dosboxtest.py ZIP` | The 16-bit zip in DOSBox-X: two tool calls over the network on a 286, the TUI on an 8086 |
| `python3 testing/nuggettest.py ZIP` | The Nugget Linux 68K flat binary: bFLT rev 4, GOT relocations, and data+bss+stack fitting a 32 KB block |
| `sh testing/linuxtest.sh OUT` | Every Linux binary, under qemu-user |
| `sh testing/vmcheck.sh GORK FAKEAPI [MCPSH]` | Batch checks with only a Bourne shell: on any system, inside a VM |
| `python3 testing/uefitest.py ZIP FAKEAPI [MACHINE]` | gork from the UEFI shell in QEMU: under OVMF (`x64`), AAVMF (`aa64`), OVMF without its network stack (`x64-own`) or U-Boot (`uboot`); twelve checks, including the interactive TUI (the trust question, the hint line, a reply in the pane, `/quit`) on the firmware's text console |
| `python3 testing/bareboxtest.py ZIP FAKEAPI` | The `gork` command at barebox's prompt in QEMU (arm64 `virt`), typed on the serial console; twelve checks |
| `python3 testing/grubtest.py ZIP FAKEAPI` | The `gork` command at GRUB's prompt under OVMF in QEMU (q35) or AAVMF (virt), typed on the serial console; for the `i386` and `of` packages, `gork.pxe` or `gork-of.elf` fetched over TFTP (PXE or SLOF in `pseries`) and the same thirteen checks read from a `grub.cfg` |
| `python3 testing/mactest.py ZIP FAKEAPI ROM` | gork for the 68k Mac on System 7.5.3 in Basilisk II (ROM: a Quadra 800's), from a script in its Startup Items, over MacTCP; eighteen checks, including the TUI (the trust prompt, a reply in the pane, `/quit`) |
| `python3 testing/kostest.py ZIP` | gork on the KolibriOS LiveCD in QEMU, against a fake API on the host: a tool_use round trip reading a file off the guest's disk, the TUI in its `console.obj` window, and the resolver. Needs QEMU and mtools, and the LiveCD ISO, which it fetches into `$GORK_VM/kolibrios` (or finds in `$GORK_KOS_ISO`) |
| `python3 testing/zealostest.py [--iso ISO]` | The ZealOS HolyC client (`zealos/GORK.HC`, not a gork build) on the live CD in QEMU against a fake API on the host: boot, DHCP, a tool_use round trip (list_dir, write_file, read_file, an unknown run_command) and the text reply. Needs QEMU and the ZealOS release ISO (`$GORK_ZEALOS_ISO` or `$GORK_VM/zealos/`) |
| `python3 testing/bsdtest.py TARGET PACKAGE FAKEAPI` | A BSD package on its own system in QEMU, through `vmcheck.sh`, then gork's TUI on the console: the trust question, the hint line, `/quit`; OpenBSD is installed once, unattended |
| `python testing\cygpacktest.py DIR` | The Cygwin package, without Cygwin; the TUI in a console, with pywinpty |
| `python3 testing/winspxtest.py ZIP` | SPX from Windows: `gork.exe` on a Windows 95 to Me disk image in QEMU, through gork-relay. By hand: it needs an installed Windows |

With `GORK_RELAY` naming a gork-relay binary (`sh testing/getrelay.sh`
builds one), `looptest.py` and `wintest.py` put it in front of every fake
API, as Jenkins does.

`dostest.py` takes other systems through environment variables, described
at its top: another DOS (`GORK_DOS_FLOPPY`, with `GORK_DOS_SMALL_DISKS`
for MS-DOS 3.30, 4.01 and DR-DOS 7.03 and `GORK_DOS_FAT12` for MS-DOS 2), a Windows 1 to 3.1 directory to run the DOS box
of (`GORK_DOS_WINDOWS`; `GORK_DOS_WINDOWS_STANDARD` for standard mode), HIMEM and EMM386 to load (`GORK_DOS_EMM386`),
and a gork-relay binary for the SPX check
(`GORK_RELAY`; with `GORK_DOS_ODI`, Novell's ODI stack instead of PDIPX,
or with `GORK_DOS_IPXCOM`, an `IPX.COM` that WSGEN made),
and an address by DHCP (`GORK_DOS_DHCP`). Jenkins runs it on FreeDOS only, with a gork-relay built by `testing/getrelay.sh`, and the 16-bit zip with DHCP; the others need media
that cannot be put in a repository. The media and the scripts for that
matrix are in [testing/vm/doswin/](../testing/vm/doswin/README.md):
`reg.sh` runs the nine 32-bit configurations and `reg16.sh` the seven
16-bit ones. With the 1.8 build both zips passed all of them — the
32-bit one on FreeDOS 1.3 (with SPX), MS-DOS 3.30, 4.01 and 6.22 and
under Windows 1.04, 2.03, 2.11, 3.0 and 3.1; the 16-bit one on FreeDOS
1.3 (and its DHCP run), MS-DOS 3.30 and 6.22 and under Windows 1.04,
2.11/386 and 3.1. Earlier runs also covered DR-DOS 7.03, plain MS-DOS
2.11 and standard mode for the Windows 3.x boxes; the Windows 95 to XP
rows were run by hand (the same README says what was verified when).

The old Windows and Unix systems in the README's table were tried by hand
in QEMU; [TODO-REAL.md](TODO-REAL.md) lists what that leaves unproven.

## Code scanning

`.github/workflows/codeql.yml` runs CodeQL (`security-extended`) on the C
as built for Linux, the vendored cJSON included, and on the workflows.
The findings are under the repository's Security tab; the job also prints
them as an annotation, which needs no login.

Eight findings are how gork is meant to work, and are dismissed there:

| Finding | Where | Why it stands |
|---|---|---|
| `cpp/path-injection` (4) | the config file, `~/.gork/trusted`, `~/.gork/mcp.json` | The paths come from `HOME` and `GORK_CONFIG`: the user's own environment naming the user's own files. gork runs with that user's rights and is not setuid |
| `cpp/system-data-exposure` (2) | `write()` in `relay.c` | The request, API key included, is sent to the relay. That is the design, and the README says what it means |
| `cpp/user-controlled-bypass` | the check for an empty key | It only decides whether to print "no API key" before trying; nothing is guarded by it |
| `cpp/world-writable-file-creation` | `save_file()` | A file the model writes is created as an editor would, mode 0666 less the umask, and then given the mode of the file it replaces |

CodeQL does not see the DOS and Windows code, which is behind `#ifdef`.

## Open questions

- HP-UX 11.11 installs in QEMU, but no compiler for its PA-RISC 1.1
  processor was found.
- OpenBSD on SPARC64 passes the batch checks; the TUI could not be run
  there.
- [TODO-DOS.md](TODO-DOS.md) has the open DOS items, and
  [TODO-FEATURES.md](TODO-FEATURES.md) the planned features and build flags.
- The 68k Mac package is released now that the agent's ROM makes
  `testing/mactest.py` run: the `mac` stage builds it into `out/` either
  way, but a build **without** the ROM ships a package no test has
  touched. The stage looks for a Quadra 800 ROM at
  `~/.cache/gork-mac/q800.rom` (1 MB, checksum F1ACAD13: Apple's, copied
  there by hand, never committed, and it must be the file's first longword
  — a different Mac ROM boots the wrong model and the test hangs rather
  than fails). With it the test fetches System 7.5.3 from the Internet
  Archive once into `~/.cache/gork-mac/vm` and runs eighteen checks in
  Basilisk II; it passes on the agent (`master` #34, 2026-11-02), which
  also settles that no `--security-opt label=disable` is needed there.
- The Windows 95/98 runs in [TODO-REAL.md](TODO-REAL.md) are not
  scripted, so Jenkins does not repeat them; `winspxtest.py` needs an
  installed Windows and is run by hand.
