#!/usr/bin/env python3
"""Parse-check Jenkinsfile before pushing.

Groovy treats a "..." string as a GString: "$(" and "$5" are syntax
errors, so every shell $ has to be escaped, and every edit that adds a
$(...) or a "$VAR" breaks the build.  Keep every sh block single-quoted
(sh '''...''') instead: in those, $ and \\ are literal, and what is
written is what the shell runs.

This rejects the double-quoted form, checks the triple quotes balance,
and runs `sh -n` on every block.

With --jenkins URL it also posts the file to that Jenkins
/pipeline-model-converter/validate, which is the real parser.
"""

import re
import subprocess
import sys
import tempfile

BLOCK = re.compile(r"^[ \t]*sh '''\n(.*?)\n[ \t]*'''", re.S | re.M)
ANYBLOCK = re.compile(r"^[ \t]*sh ('''|\"\"\")\n(.*?)\n[ \t]*\1", re.S | re.M)


def block_lines(src):
    """Line numbers inside any sh ''' or sh \"\"\" block."""
    inside = set()
    for m in ANYBLOCK.finditer(src):
        first = src.count("\n", 0, m.start()) + 1
        last = src.count("\n", 0, m.end()) + 1
        inside.update(range(first + 1, last))
    return inside


def main(argv):
    path = "Jenkinsfile"
    validate = None
    args = argv[1:]
    while args:
        a = args.pop(0)
        if a == "--jenkins":
            validate = args.pop(0).rstrip("/")
        else:
            path = a

    src = open(path).read()
    bad = 0

    if 'sh """' in src:
        bad += 1
        print("%s: double-quoted sh block: use sh '''...''' (see header)" % path)

    for i, line in enumerate(src.split("\n"), 1):
        if re.search(r'^[ \t]*#', line) and i not in block_lines(src):
            bad += 1
            print("%s:%d: Groovy comment starts with #: use //" % (path, i))

    bodies = BLOCK.findall(src)
    if not bodies:
        print("%s: no sh '''...''' blocks found" % path)
        bad += 1

    for n, body in enumerate(bodies, 1):
        with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
            f.write(body + "\n")
            name = f.name
        r = subprocess.run(["sh", "-n", name], capture_output=True, text=True)
        if r.returncode:
            bad += 1
            print("%s: sh block %d does not parse: %s"
                  % (path, n, r.stderr.strip().split(": ", 1)[-1]))
        subprocess.run(["rm", "-f", name])

    if "'''" in src and src.count("'''") % 2:
        bad += 1
        print("%s: odd number of '''" % path)

    if validate:
        r = subprocess.run(
            ["curl", "-s", "--netrc", "-m", "60", "-X", "POST",
             "-F", "jenkinsfile=<" + path,
             validate + "/pipeline-model-converter/validate"],
            capture_output=True, text=True)
        out = r.stdout.strip()
        print(out)
        if "successfully validated" not in out:
            bad += 1

    if bad:
        print("%d problem(s)" % bad)
        return 1
    print("%s: %d sh blocks, all parse" % (path, len(bodies)))
    return 0




if __name__ == "__main__":
    sys.exit(main(sys.argv))
