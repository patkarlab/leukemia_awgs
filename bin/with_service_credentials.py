#!/usr/bin/env python3
"""
with_service_credentials.py

Runs a command with the laboratory's service credentials in its environment.

  with_service_credentials.py [--file FILE] -- command [arguments ...]

The credentials file holds lines of the form  name = 'value'  (a Nextflow
config, or plain lines). Each name becomes an environment variable in upper
case (oncokb_token -> ONCOKB_TOKEN). The values are never printed, never put
on a command line and never written anywhere: they exist only in the
environment of the command, which Nextflow's local executor passes on to its
tasks. Scripts read them from the environment (bin/report_variant_services.py).

Without a file, or with a file that names no value, the command runs all the
same; the services that need a credential then report "not assessed".
"""
import os
import re
import sys
from pathlib import Path

DEFAULT = Path.home() / ".config" / "nf-core-tspipe" / "credentials.config"
LINE = re.compile(r"""^\s*(?:params\.)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(['"])(.*)\2\s*$""")


def main(argv):
    args = argv[1:]
    path = DEFAULT
    if args[:1] == ["--file"]:
        path = Path(args[1])
        args = args[2:]
    if args[:1] == ["--"]:
        args = args[1:]
    if not args:
        sys.stderr.write(__doc__)
        return 2
    names = []
    if path.is_file():
        for line in path.read_text().splitlines():
            m = LINE.match(line)
            if m and m.group(3):
                os.environ[m.group(1).upper()] = m.group(3)
                names.append(m.group(1).upper())
    sys.stderr.write(f"with_service_credentials: {len(names)} name(s) set from {path.name}: "
                     f"{', '.join(sorted(names)) or 'none'}\n")
    os.execvp(args[0], args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
