#!/usr/bin/env python3
"""
test_report_pictures.py

The pictures of the report that the repository keeps are one of every tab of
the constructed example, one more of a tab whose table is shown as cards
(with a card opened), one of its final report and one of an IGV page, and
nothing else; and the tool that takes them cannot be pointed at any other
report.

tools/report_pictures.py takes the pictures with the test browser, of the
example in tests/constructed_case/constructed_case.zip only. This test needs
no browser: it runs the tool's own comparison (--check) on the folder of the
repository and on changed copies of it.

Checks
------
 1. the folder of the repository agrees with the example: --check exits 0
 2. the pictures are named after the tabs of the example's own manifest, in
    the order of the page, a tab whose table is shown as cards followed by
    its picture with a card opened, with the final report and the IGV page
    after them
 3. the folder holds no other file than the pictures and their table
 4. every picture is a PNG file with a width and a height
 5. the table of the pictures names the example it was taken of and has a
    row for every picture, in order
 6. every row gives what the picture shows and the size of the file as it is
 7. a picture taken away is reported, by name, and --check exits 1
 8. a file that is not one of the set is reported, by name, and --check exits 1
 9. a file that is not a picture, under the name of one, is reported
10. a row of the table that does not describe its file is reported
11. a folder without the table is reported
12. the tool has no option that names a report, a folder of one or a zip:
    each is refused before anything is opened
13. the only thing the tool unpacks is the zip of its own checkout
14. --check takes nothing: the changed copies are left as they were
15. the tool lives in tools/, not on the path of any task

Usage
-----
    python3 tests/test_report_pictures.py [--tmp DIR]
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "report_pictures.py"
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
PICTURES = REPO / "tests" / "constructed_case" / "pictures"
TABLE = "pictures.tsv"

FAILURES = []
PASSES = 0


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def run(*args):
    done = subprocess.run([sys.executable, str(TOOL)] + [str(a) for a in args],
                          capture_output=True, text=True, timeout=300)
    return done.returncode, done.stdout, done.stderr


def listing(folder):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.iterdir())}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tmp", type=Path, default=None)
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="report_pictures_test_", dir=args.tmp))
    try:
        # ---- 1: the folder of the repository ---------------------------------
        rc, out, err = run("--check")
        check("1. the folder of the repository agrees with the example", rc == 0, (out + err)[-400:])

        # ---- 2, 3: the names -------------------------------------------------
        with zipfile.ZipFile(ZIP) as zf:
            text = zf.read("constructed_case/report/data/manifest.js").decode()
        manifest = json.loads(text[text.index("{"):text.rindex("}") + 1])
        tabs = [t["id"] for t in manifest["tabs"]]
        cards = {t["tab"] for t in manifest["tables"] if t.get("status") == "built"
                 and (t.get("form") or {}).get("shape") == "browser"}
        want = []
        for n, tab in enumerate(tabs, start=1):
            want.append(f"tab_{n:02d}_{tab}.png")
            if tab in cards:
                want.append(f"tab_{n:02d}_{tab}_opened.png")
        want += ["copy_number_chromosome.png", "copy_number_gene.png", "copy_number_region.png", "methylation_pictures.png"]
        sys.path.insert(0, str(TOOL.parent))
        import report_pictures
        events = [name for name, _key, _shows in report_pictures.events_of(report_pictures.zip_drawings())]
        check("2. one picture of every kind of event: between two chromosomes and inside one, a deletion, a "
              "duplication, an inversion, an insertion, at an element, with a reciprocal junction, not settled",
              all(any(part in name for name in events) for part in (
                  "between", "within", "deletion", "duplication", "inversion", "insertion", "element", "reciprocal",
                  "not_settled", "more_than_two")), str(events))
        want += events + [name for name, _shows in report_pictures.PARTLY] + ["final_report.png", "final_screen.png", "final_tablets.png", "igv_page.png"]
        have = sorted(f.name for f in PICTURES.iterdir())
        check("2. one picture of every tab of the example, one more of a tab of cards with a card opened, "
              "the levels under the genome, the final report and an IGV page",
              bool(tabs) and bool(cards) and all(n in have for n in want),
              f"missing {[n for n in want if n not in have]}")
        check("3. the folder holds no other file than the pictures and their table",
              sorted(have) == sorted(want + [TABLE]), f"{sorted(set(have) - set(want + [TABLE]))}")

        # ---- 4: PNG files ----------------------------------------------------
        sizes = {}
        for name in want:
            head = (PICTURES / name).read_bytes()[:24] if (PICTURES / name).is_file() else b""
            if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                sizes[name] = (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big"))
        check("4. every picture is a PNG file with a width and a height",
              len(sizes) == len(want) and all(w > 0 and h > 0 for w, h in sizes.values()),
              f"{[n for n in want if n not in sizes]}")

        # ---- 5, 6: the table -------------------------------------------------
        lines = (PICTURES / TABLE).read_text().splitlines() if (PICTURES / TABLE).is_file() else []
        notes = [x for x in lines if x.startswith("#")]
        body = [x.split("\t") for x in lines if x and not x.startswith("#")]
        header, rows = (body[0], body[1:]) if body else ([], [])
        check("5. the table names the example it was taken of and has a row for every picture, in order",
              len(notes) == 1 and "tests/constructed_case/constructed_case.zip" in notes[0]
              and re.search(r"sha256 [0-9a-f]{64}", notes[0]) is not None
              and re.search(r"build [0-9a-f]{12}", notes[0]) is not None
              and header == ["picture", "shows", "width", "height", "bytes"]
              and [r[0] for r in rows] == want, f"{notes[:1]} {header} {[r[0] for r in rows][:3]}")
        described = all(len(r) == 5 and r[1].strip() and r[0] in sizes
                        and (int(r[2]), int(r[3])) == sizes[r[0]]
                        and int(r[4]) == (PICTURES / r[0]).stat().st_size for r in rows)
        check("6. every row gives what the picture shows and the size of the file as it is",
              bool(rows) and described)

        # ---- 7 to 11: changed copies -----------------------------------------
        def copy(label):
            target = tmp / label
            shutil.copytree(PICTURES, target)
            return target

        gone = copy("gone")
        (gone / want[0]).unlink()
        before = listing(gone)
        rc, out, err = run("--check", "--pictures", gone)
        check("7. a picture taken away is reported, by name, and --check exits 1",
              rc == 1 and f"{want[0]}: not there" in err, (out + err)[-300:])
        untouched = listing(gone) == before

        extra = copy("extra")
        (extra / "tab_99_no_such_tab.png").write_bytes((extra / want[0]).read_bytes())
        before = listing(extra)
        rc, out, err = run("--check", "--pictures", extra)
        check("8. a file that is not one of the set is reported, by name, and --check exits 1",
              rc == 1 and "tab_99_no_such_tab.png: not one of the pictures" in err, (out + err)[-300:])
        untouched = untouched and listing(extra) == before

        words = copy("words")
        (words / want[1]).write_text("not a picture\n")
        rc, out, err = run("--check", "--pictures", words)
        check("9. a file that is not a picture, under the name of one, is reported",
              rc == 1 and f"{want[1]}: not a PNG picture" in err, (out + err)[-300:])

        row = copy("row")
        table = (row / TABLE).read_text().splitlines()
        cells = table[2].split("\t")
        cells[4] = str(int(cells[4]) + 1)
        table[2] = "\t".join(cells)
        (row / TABLE).write_text("\n".join(table) + "\n")
        rc, out, err = run("--check", "--pictures", row)
        check("10. a row of the table that does not describe its file is reported",
              rc == 1 and f"the row of {want[0]} does not describe the file" in err, (out + err)[-300:])

        bare = copy("bare")
        (bare / TABLE).unlink()
        rc, out, err = run("--check", "--pictures", bare)
        check("11. a folder without the table is reported",
              rc == 1 and f"{TABLE}: not there" in err, (out + err)[-300:])

        # ---- 12, 13: only the example ----------------------------------------
        refused = []
        for option in ("--report", "--zip", "--case", "--folder", "--input"):
            rc, out, err = run(option, tmp / "anything", "--check")
            refused.append(rc == 2 and "unrecognized arguments" in err)
        rc, out, err = run(tmp / "anything", "--check")
        refused.append(rc == 2 and "unrecognized arguments" in err)
        check("12. the tool has no option that names a report, a folder of one or a zip",
              all(refused), f"{refused}")
        source = TOOL.read_text()
        opened = re.findall(r"zipfile\.ZipFile\(([^)]*)\)", source)
        check("13. the only thing the tool unpacks is the zip of its own checkout",
              bool(opened) and set(opened) == {"ZIP"}
              and 'ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"' in source
              and "REPO = Path(__file__).resolve().parent.parent" in source, f"{opened}")

        # ---- 14, 15 ----------------------------------------------------------
        check("14. --check takes nothing: the changed copies are left as they were", untouched)
        check("15. the tool lives in tools/, not on the path of any task",
              TOOL.is_file() and not (REPO / "bin" / TOOL.name).exists())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    for failure in FAILURES:
        print(f"FAIL  {failure}")
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
