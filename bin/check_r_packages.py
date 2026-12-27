#!/usr/bin/env python3
"""
check_r_packages.py

An R environment a step uses is a pinned dependency. This check runs before
the step uses it and fails (exit 1) unless R and every package installed in it
are those of the pin table: no other version, none missing, none more.

Pin table (TSV, '#' lines are notes): columns kind, path, sha256, bytes, note
  r_version   path R, the version in the column sha256
  r_package   path the package, its version in the column sha256; note says
              where it is from and, for one from a repository, its commit
Rows of other kinds belong to other checks and are passed over.

--write prints the rows of an environment, for the table.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

__version__ = "0.1.0"
ASK = ('cat("r_version\\tR\\t", as.character(getRversion()), "\\t.\\n", sep = ""); x <- installed.packages(); '
       'for (p in sort(unique(x[, "Package"]), method = "radix")) { d <- packageDescription(p); '
       's <- if (!is.null(d$RemoteSha) && nchar(d$RemoteSha) == 40) paste0(d$RemoteUsername, "/", d$RemoteRepo, " ", d$RemoteSha) '
       'else if (!is.null(d$Repository)) d$Repository else if (!is.null(d$biocViews)) "Bioconductor" else "R"; '
       'cat("r_package\\t", p, "\\t", as.character(d$Version), "\\t", s, "\\n", sep = "") }')


def installed(rscript) -> dict:
    """{(kind, name): (version, source)} of an environment, asked without the settings and packages of the user."""
    env = {"PATH": f"{Path(rscript).parent}:/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C",
           "R_LIBS_USER": "/nonexistent"}
    done = subprocess.run([str(rscript), "--vanilla", "-e", ASK], capture_output=True, text=True, env=env)
    if done.returncode:
        raise SystemExit(f"check_r_packages: R did not answer: {done.stderr.strip()[-300:]}")
    rows = [ln.split("\t") for ln in done.stdout.splitlines() if ln.startswith(("r_version\t", "r_package\t"))]
    return {(r[0], r[1]): (r[2], r[3]) for r in rows}


def pinned(path) -> dict:
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    at = {name: n for n, name in enumerate(rows[0])}
    out = {(r[at["kind"]], r[at["path"]]): r[at["sha256"]] for r in rows[1:]
           if r[at["kind"]] in ("r_version", "r_package")}
    if ("r_version", "R") not in out:
        raise SystemExit(f"check_r_packages: {path}: no row r_version")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rscript", required=True, type=Path)
    ap.add_argument("--pin", type=Path)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    if not args.rscript.is_file() or not os.access(args.rscript, os.X_OK):
        raise SystemExit(f"check_r_packages: no Rscript at {args.rscript}")
    have = installed(args.rscript)
    if args.write:
        for (kind, name), (version, source) in have.items():
            print("\t".join((kind, name, version, ".", source)))
        return 0
    want = pinned(args.pin)
    wrong = [f"{name} {have[key][0]}, pinned {want[key]}" for key, name in ((k, k[1]) for k in want)
             if key in have and have[key][0] != want[key]]
    missing, more = [k[1] for k in want if k not in have], [k[1] for k in have if k not in want]
    if wrong or missing or more:
        raise SystemExit("check_r_packages: the R environment is not the pinned one: "
                         + "; ".join([*wrong[:5], *(f"missing {n}" for n in missing[:5]), *(f"not pinned {n}" for n in more[:5])])
                         + f" ({len(wrong)} other versions, {len(missing)} missing, {len(more)} not pinned)")
    print(f"R {want[('r_version', 'R')]} with the {len(want) - 1} pinned packages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
