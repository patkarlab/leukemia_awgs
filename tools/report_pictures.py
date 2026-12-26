#!/usr/bin/env python3
"""
report_pictures.py

Takes the pictures of the report that the repository keeps: one of every tab,
one more of a tab whose table is shown as cards, with a card opened, one of
the final report and one of an IGV page.

A maintainer's tool, not a pipeline step: it lives in tools/, which is not
on the path of any task, and it needs the test browser of docs/REPORT_TESTS.md,
which no step of the pipeline uses.

What it opens
-------------
Only the constructed example that the repository holds as
tests/constructed_case/constructed_case.zip. The script has no option that
names a report or a folder of one, so it cannot be pointed at the report of
a patient: the zip of its own checkout is unpacked into a temporary folder,
and that copy is what the browser opens.

What it takes
-------------
  tab_NN_ID.png     every tab of the report, in the order of the page, as it
                    opens: the whole of the tab, nothing clicked
  tab_NN_ID_opened.png
                    a tab with a table shown as a browser (cards beside a
                    panel of filters), once more, with the first card of the
                    table opened: the marks, the links and buttons, every
                    column of the row, the answers of the services
  final_report.png  the final report after the first row that every table
                    shows was included, and the second row of each table
                    shown as a browser excluded with a made-up reason;
                    nothing enters it by itself
  igv_page.png      the first IGV page that the open report links, by the
                    order of the page; where no link is drawn until a row is
                    opened, the first page of the report's igv folder by name

The folder of the pictures holds these and nothing else: a picture that the
run did not take is removed, so that a picture of a tab that no longer exists
does not stay. pictures.tsv in the same folder lists each picture with what
it shows, its size, and the zip and the build of the example it was taken of.

Use
---
    python3 tools/report_pictures.py              # take them again
    python3 tools/report_pictures.py --check      # are they the right set?

--check needs no browser. It fails when a picture of a tab of the example is
missing, when the folder holds a file that is not one of the set, when a file
is not a picture, or when pictures.tsv does not describe the files. It says,
without failing, when the zip has been made again since the pictures were
taken: they are taken again at the stops of a phase, as the example is.

Options
-------
  --pictures DIR   folder of the pictures (tests/constructed_case/pictures)
  --env DIR        the test environment (REPORT_TEST_ENV, or the one of gandalf)
  --scale N        device pixels per page pixel (2)
  --width N        width of the page in page pixels (1500)
  --check          compare only; take nothing

Exit status: 0 done or in agreement, 1 not in agreement, 2 cannot run.
"""
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

VERSION = "0.2.0"
REPO = Path(__file__).resolve().parent.parent
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
PICTURES = REPO / "tests" / "constructed_case" / "pictures"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP = "constructed_case"
TABLE = "pictures.tsv"
COLUMNS = ["picture", "shows", "width", "height", "bytes"]
FINAL = "final_report.png"
IGV = "igv_page.png"
PNG = b"\x89PNG\r\n\x1a\n"
REASON = "a reason the reader wrote (made up for this picture)"


def fail(message, status=2):
    print(f"report_pictures: {message}", file=sys.stderr)
    return status


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def manifest_of(text):
    """The manifest of a report: the one object its data/manifest.js assigns."""
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def zip_manifest():
    with zipfile.ZipFile(ZIP) as zf:
        return manifest_of(zf.read(f"{TOP}/report/data/manifest.js").decode())


def browsers_of(manifest, tab):
    """The tables of a tab that are shown as a browser, as the manifest
    lists them."""
    return [t["id"] for t in manifest["tables"]
            if t.get("tab") == tab and t.get("status") == "built"
            and (t.get("form") or {}).get("shape") == "browser"]


def tab_name(number, tab):
    return f"tab_{number:02d}_{tab}.png"


def opened_name(number, tab):
    return f"tab_{number:02d}_{tab}_opened.png"


def expected(manifest):
    """The pictures of one example, in order: (file name, what it shows)."""
    out = []
    for number, tab in enumerate(manifest["tabs"], start=1):
        out.append((tab_name(number, tab["id"]),
                    f"the tab \"{tab['label']}\" as it opens"))
        if browsers_of(manifest, tab["id"]):
            out.append((opened_name(number, tab["id"]),
                        f"the tab \"{tab['label']}\" with the first card of its table opened"))
    out.append((FINAL, "the final report after the first row that every table shows was included, and "
                       "the second row of each table shown as a browser excluded with a made-up reason"))
    out.append((IGV, "an IGV page that the report links"))
    return out


def png_size(path):
    """Width and height of a PNG file, or None when the file is not one."""
    if not Path(path).is_file():
        return None
    with open(path, "rb") as fh:
        head = fh.read(24)
    if len(head) < 24 or head[:8] != PNG or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


def unzip(target):
    with zipfile.ZipFile(ZIP) as zf:
        bad = [n for n in zf.namelist() if not n.startswith(TOP + "/") or ".." in n.split("/")]
        if bad:
            raise SystemExit(fail(f"the zip holds a name outside {TOP}/: {bad[0]}"))
        zf.extractall(target)
    return target / TOP / "report"


# --------------------------------------------------------------------------
# the browser (run by the Python of the test environment)
# --------------------------------------------------------------------------

def drive(report, out_dir, scale, width):
    from playwright.sync_api import sync_playwright

    report, out_dir = Path(report).resolve(), Path(out_dir)
    manifest = manifest_of((report / "data" / "manifest.js").read_text())
    errors, outside = [], []
    base = "file://" + str(report)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": width, "height": 1000},
                                  device_scale_factor=scale)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.on("request", lambda r: outside.append(r.url)
                if not r.url.startswith((base, "data:", "blob:")) else None)
        page.goto(base + "/index.html")
        page.wait_for_selector("section.cr-tab:not([hidden])")

        def open_tab(tab):
            page.click(f'a.nav-link[data-tab="{tab}"]')
            page.wait_for_selector(f'section.cr-tab[data-tab="{tab}"]:not([hidden])')
            page.wait_for_timeout(1500)      # frames have their page, figures are drawn

        # ---- every tab as it opens; a tab of cards once more, a card opened --
        for number, tab in enumerate(manifest["tabs"], start=1):
            open_tab(tab["id"])
            page.screenshot(path=str(out_dir / tab_name(number, tab["id"])), full_page=True)
            for table in browsers_of(manifest, tab["id"])[:1]:
                root = f'.rt[data-table="{table}"] '
                page.click(root + "tr.vb-card >> nth=0 >> td.vb-body")
                page.wait_for_selector(root + ".vb-detail-cells dl.rt-cells")
                page.wait_for_timeout(1000)      # the answers of the services are drawn
                page.screenshot(path=str(out_dir / opened_name(number, tab["id"])), full_page=True)
                page.click(root + '[data-act="detail-close"]')

        # ---- the first IGV page the open report links -----------------------
        links = page.eval_on_selector_all(
            'a[href^="igv/"]', "els => els.map(e => e.getAttribute('href'))")
        links = [h for h in links if h.split("#")[0].endswith(".html")]
        if not links:
            pages = sorted(str(f.relative_to(report)) for f in (report / "igv").rglob("*.html")
                           if "viewer" not in f.relative_to(report).parts)
            links = pages[:1]
        if not links:
            print("no IGV page in the example", file=sys.stderr)
            return 1
        igv = ctx.new_page()
        igv.on("pageerror", lambda e: errors.append("igv: " + str(e)[:200]))
        igv.on("request", lambda r: outside.append(r.url)
               if not r.url.startswith((base, "data:", "blob:")) else None)
        igv.goto(base + "/" + links[0])
        igv.wait_for_selector("canvas", timeout=30000)
        igv.wait_for_timeout(3000)
        igv.screenshot(path=str(out_dir / IGV), full_page=True)
        igv.close()

        # ---- the final report: the first row every table shows; of a table
        # with three states per row, the second row excluded with a reason ----
        included, excluded = 0, 0
        for tab in manifest["tabs"]:
            open_tab(tab["id"])
            included += page.evaluate(
                """tab => {
                    let n = 0;
                    const section = document.querySelector('section.cr-tab[data-tab="' + tab + '"]');
                    const seen = new Set();
                    section.querySelectorAll('td.rt-include input[type="checkbox"]').forEach(box => {
                        const table = box.closest('table');
                        if (seen.has(table) || !box.getClientRects().length) { return; }
                        seen.add(table);
                        if (!box.checked) { box.click(); }
                        n += 1;
                    });
                    return n;
                }""", tab["id"])
            for table in browsers_of(manifest, tab["id"]):
                second = f'.rt[data-table="{table}"] tr.vb-card >> nth=1'
                page.wait_for_timeout(500)       # the cards are drawn again with the included row
                if page.locator(second).count():
                    page.click(second + ' >> [data-act="exclude"]')
                    page.keyboard.type(REASON)
                    excluded += 1
        page.click("#final-open")
        page.wait_for_selector("#final-report:not([hidden])")
        page.wait_for_timeout(800)
        page.screenshot(path=str(out_dir / FINAL), full_page=True)
        browser.close()
    print(json.dumps({"errors": errors, "outside": sorted(set(outside)), "included": included,
                      "excluded": excluded, "igv": links[0]}))
    return 1 if errors or outside or not included else 0


# --------------------------------------------------------------------------
# the table and the comparison
# --------------------------------------------------------------------------

def write_table(folder, names, manifest, scale, width):
    lines = [f"# report_pictures.py {VERSION}; pictures of the constructed example only: "
             f"tests/constructed_case/constructed_case.zip, sha256 {sha256(ZIP)}, "
             f"build {manifest['build']}; page {width} pixels wide, {scale} device pixels per page pixel",
             "\t".join(COLUMNS)]
    for name, shows in names:
        w, h = png_size(folder / name)
        lines.append("\t".join([name, shows, str(w), str(h), str((folder / name).stat().st_size)]))
    (folder / TABLE).write_text("\n".join(lines) + "\n")


def read_table(folder):
    note, rows = "", []
    path = folder / TABLE
    if not path.is_file():
        return None, None
    header = None
    for line in path.read_text().splitlines():
        if line.startswith("#"):
            note = line
        elif header is None:
            header = line.split("\t")
        elif line:
            rows.append(dict(zip(header, line.split("\t"))))
    return (note, rows) if header == COLUMNS else (note, None)


def compare(folder):
    """Problems of the folder against the example of the zip, and notes."""
    problems, notes = [], []
    names = expected(zip_manifest())
    want = [n for n, _ in names]
    have = sorted(f.name for f in folder.iterdir()) if folder.is_dir() else []
    for name in want:
        if name not in have:
            problems.append(f"{name}: not there")
    for name in have:
        if name not in want and name != TABLE:
            problems.append(f"{name}: not one of the pictures of the example")
    sizes = {}
    for name in want:
        if name in have:
            sizes[name] = png_size(folder / name)
            if sizes[name] is None:
                problems.append(f"{name}: not a PNG picture")
    note, rows = read_table(folder)
    if rows is None:
        problems.append(f"{TABLE}: not there, or its columns are not {' '.join(COLUMNS)}")
    else:
        listed = {r["picture"]: r for r in rows}
        if list(listed) != want:
            problems.append(f"{TABLE}: its rows are not the pictures of the example, in order")
        for name, shows in names:
            row = listed.get(name)
            if not row or sizes.get(name) is None:
                continue
            real = [shows, str(sizes[name][0]), str(sizes[name][1]), str((folder / name).stat().st_size)]
            if [row["shows"], row["width"], row["height"], row["bytes"]] != real:
                problems.append(f"{TABLE}: the row of {name} does not describe the file")
        if f"sha256 {sha256(ZIP)}" not in note:
            notes.append("the zip of the example has been made again since the pictures were taken; "
                         "take them again at the next stop (tools/report_pictures.py)")
    return problems, notes, want


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--drive"]:
        return drive(argv[1], argv[2], int(argv[3]), int(argv[4]))
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0].strip(),
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pictures", default=str(PICTURES), help="folder of the pictures")
    ap.add_argument("--env", default=os.environ.get("REPORT_TEST_ENV", DEFAULT_ENV),
                    help="the test environment of docs/REPORT_TESTS.md")
    ap.add_argument("--scale", type=int, default=2, help="device pixels per page pixel")
    ap.add_argument("--width", type=int, default=1500, help="width of the page in page pixels")
    ap.add_argument("--check", action="store_true", help="compare only; take nothing")
    ap.add_argument("--version", action="version", version=f"report_pictures.py {VERSION}")
    args = ap.parse_args(argv)
    folder = Path(args.pictures).resolve()
    if not ZIP.is_file():
        return fail(f"the example is not there: {ZIP}")

    if args.check:
        problems, notes, want = compare(folder)
        for note in notes:
            print(f"report_pictures: note: {note}")
        for problem in problems:
            print(f"report_pictures: {problem}", file=sys.stderr)
        if problems:
            return fail(f"{len(problems)} problem(s) in {folder}", 1)
        opened = sum(1 for name in want if name.endswith("_opened.png"))
        print(f"report_pictures: {len(want)} picture(s) of the constructed example: "
              f"one of each of its {len(want) - 2 - opened} tab(s), {opened} of a tab with the first card "
              f"of its table opened, the final report and an IGV page")
        return 0

    env_dir = Path(args.env)
    python = env_dir / "bin" / "python"
    if not python.is_file() or not (env_dir / "browsers").is_dir():
        return fail(f"the test environment is not there: {env_dir} (docs/REPORT_TESTS.md says how it is made)")
    manifest = zip_manifest()
    names = expected(manifest)
    with tempfile.TemporaryDirectory(prefix="report_pictures_") as tmp:
        report = unzip(Path(tmp))
        taken = Path(tmp) / "taken"
        taken.mkdir()
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),
                               str(taken), str(args.scale), str(args.width)],
                              capture_output=True, text=True, timeout=900,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers")))
        missing = [n for n, _ in names if png_size(taken / n) is None]
        if done.returncode != 0 or missing:
            return fail("the browser did not take the pictures; nothing was changed: "
                        + (done.stdout + done.stderr)[-900:], 1)
        seen = json.loads(done.stdout.strip().splitlines()[-1])
        folder.mkdir(parents=True, exist_ok=True)
        want = [n for n, _ in names]
        for old in sorted(folder.iterdir()):
            if old.name not in want and old.name != TABLE:
                if not old.is_file():
                    return fail(f"{old}: not a file; the folder of the pictures holds pictures only")
                old.unlink()
                print(f"report_pictures: removed {old.name}")
        for name in want:
            (folder / name).write_bytes((taken / name).read_bytes())
        write_table(folder, names, manifest, args.scale, args.width)
    total = 0
    for name in want:
        w, h = png_size(folder / name)
        size = (folder / name).stat().st_size
        total += size
        print(f"report_pictures: {name}\t{w} x {h}\t{size} bytes")
    print(f"report_pictures: {len(want)} picture(s), {total} bytes; {seen['included']} row(s) included "
          f"and {seen['excluded']} excluded with a made-up reason for the final report; "
          f"IGV page {seen['igv']}; 0 page errors, 0 requests outside the example")
    return 0


if __name__ == "__main__":
    sys.exit(main())
