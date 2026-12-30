#!/usr/bin/env python3
"""
report_pictures.py

Takes the pictures of the report that the repository keeps: one of every tab,
one more of a tab whose table is shown as a browser, with a line opened, one of a
chromosome, of a gene and of a region without a gene, one of every kind of
event, one of the printed final report, two of its page on the screen and one of an
IGV page.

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
                    a tab with a table shown as a browser (lines under a
                    bar of filters), once more, with the first line of the
                    table opened: the marks, the links and buttons, every
                    column of the row, the answers of the services
  copy_number_chromosome.png, copy_number_gene.png, copy_number_region.png
                    the three levels under the genome: the chromosome of a
                    gene with a change inside, that gene with an exon opened,
                    and a region that has no gene
  methylation_pictures.png
                    the pictures of the methylation tool, drawn by the report
  event_KIND.png    the drawing of one event of every kind the example holds:
                    between two chromosomes, inside one, a deletion, a
                    duplication, an inversion, an insertion; with an element,
                    with a reciprocal junction, and not settled
  final_report.png  the printed final report, its A4 pages side by side: two
                    rows of the starting view of every table with a card on
                    the tab of the case, one row excluded with a made-up
                    reason, and drawings with captions
  final_screen.png  the upper part of the same report on the screen, with what
                    the reader moves its parts, drawings and rows with
  final_tablets.png the small variants of that page: the switches of the sources,
                    one tablet of one variant taken out by a click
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
  --width N        width of the page in page pixels (1440)
  --check          compare only; take nothing

Exit status: 0 done or in agreement, 1 not in agreement, 2 cannot run.
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

VERSION = "0.4.0"
REPO = Path(__file__).resolve().parent.parent
ZIP = REPO / "tests" / "constructed_case" / "constructed_case.zip"
PICTURES = REPO / "tests" / "constructed_case" / "pictures"
DEFAULT_ENV = "/goast/leukemia_awgs_refs/envs/report_test"
TOP = "constructed_case"
TABLE = "pictures.tsv"
COLUMNS = ["picture", "shows", "width", "height", "bytes"]
FINAL = "final_report.png"
SCREEN = "final_screen.png"
TABLETS = "final_tablets.png"
IGV = "igv_page.png"
PNG = b"\x89PNG\r\n\x1a\n"
LEVELS = (("copy_number_chromosome.png", "one chromosome: its arms, both tracks, the bands and the regions of the panel"),
          ("copy_number_gene.png", "one gene exon by exon and at true scale, with an exon opened"),
          ("copy_number_region.png", "a region without a gene, at true scale by its bins"))
TOOL = ("methylation_pictures.png", "the pictures of the methylation tool, drawn by the report from its values (all made up)")
PARTLY = (("read_in_part_genes.png", "a gene that is read in part, in the tab of the genes: the words of the panel (made up) in the list, "
                                     "above its findings and in their rows"),
          ("read_in_part_copy_number.png", "the same words in the table of the changes of copy number"),
          ("read_in_part_final.png", "the same words in the printed report, where findings in the gene are included"))
EVENTS = "rearrangement_events"
REASON = "a reason the reader wrote (made up for this picture)"
WRITTEN = (("diagnosis", "A made-up final diagnosis"), ("reviewer", "a made-up reader"),
           ("date", "a made-up date"))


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


def called(text):
    """The value a file under data/drawing/ hands to the page."""
    return json.loads(text[text.index(",") + 1:text.rindex(")")])


def zip_drawings():
    """{key: model} of the events, and the file of the regions, of the example."""
    with zipfile.ZipFile(ZIP) as zf:
        at = f"{TOP}/report/data/drawing/"
        index = called(zf.read(at + "index.js").decode()).get(EVENTS) or {}
        models = [m for n in sorted(x for x in zf.namelist() if x.startswith(at + "events_"))
                  for m in called(zf.read(n).decode())]
    return {key: models[n] for key, n in index.items()}


def events_of(models):
    """One event of every kind: [(file name, key, what it shows)]. Of several of a
    kind the one with the most to draw is taken."""
    found = {}
    for key, m in models.items():
        settled, element, both = m["settled"], bool(m.get("element")), len(m.get("junctions") or []) > 1
        if m["kind"] == "not drawn":
            continue
        name = "event_" + m["kind"] + ("" if settled else "_not_settled") + ("_element" if element else "") + ("_reciprocal" if both else "")
        if not settled and len({(e["chrom"], e["pos"]) for e in m["ends"]}) > 2:
            name = "event_more_than_two_places"
        weight = len(json.dumps(m)) + 100000 * bool((m.get("stretch") or {}).get("inside", {}).get("frame")) \
            + 1000 * len((m.get("stretch") or {}).get("touched") or [])
        shows = f"an event of the kind \"{m['kind']}\"" + ("" if settled else f", not settled: {m['why']}") \
            + (", at an enhancer, a locus or no gene" if element else "") + (", with its reciprocal junction" if both else "")
        if name not in found or weight > found[name][0]:
            found[name] = (weight, key, shows)
    return [(name + ".png", key, shows) for name, (_w, key, shows) in sorted(found.items())]


def tab_name(number, tab):
    return f"tab_{number:02d}_{tab}.png"


def opened_name(number, tab):
    return f"tab_{number:02d}_{tab}_opened.png"


def expected(manifest, models):
    """The pictures of one example, in order: (file name, what it shows)."""
    out = []
    for number, tab in enumerate(manifest["tabs"], start=1):
        out.append((tab_name(number, tab["id"]),
                    f"the tab \"{tab['label']}\" as it opens"))
        if browsers_of(manifest, tab["id"]):
            out.append((opened_name(number, tab["id"]),
                        f"the tab \"{tab['label']}\" with the first line of its table opened"))
    out += LEVELS
    if manifest.get("tool_pictures"):
        out.append(TOOL)
    out += [(name, shows) for name, _key, shows in events_of(models)]
    if manifest.get("partly_covered"):
        out += PARTLY
    out.append((FINAL, "the printed final report, page by page: findings of every tab, one row excluded with a "
                       "made-up reason, and included drawings with captions"))
    out.append((SCREEN, "the upper part of the final report on the screen: the handle and the arrows that move its parts, "
                        "drawings and rows"))
    out.append((TABLETS, "the small variants of the final report on the screen: which sources are printed, for all variants and "
                         "for one"))
    out.append((IGV, "an IGV page that the report links"))
    return out


def plan_of(report, manifest, models):
    """What is opened and drawn, chosen from the example itself: a gene with a
    change inside it and a junction, a region of the panel without a gene, one event
    of every kind, and what the final report is made of."""
    sys.path.insert(0, str(REPO / "bin" / "report_builder"))
    import column_store
    data = report / "data"
    specs = {t["id"]: t for t in manifest["tables"]}
    spec = specs["cn_changes"]
    cells = column_store.read_columns(data, spec["id"], spec["files"], spec["rows"])
    base = called((data / "drawing" / "base.js").read_text())
    genes = {}
    for file in manifest["drawings"]["files"]["genes"].values():
        genes.update(called((data / "drawing" / Path(file).name).read_text()))
    placed = {r["name"]: r for r in base["regions"] if r["t2t"] and r["hg38"]}
    row = next(r for r in range(spec["rows"]) if cells["region"][r] in genes and cells["region"][r] in placed)
    gene, events = cells["region"][row], events_of(models)
    exons = [int(n) for n in cells["exons"][row].split("-")]
    fused = next(k for n, k, _s in events if n.startswith("event_between") and "element" not in n and "settled" not in n)
    tool = next(([t["id"], p["id"]] for t in manifest["tabs"] for p in t["parts"] if ["panel", "tool_pictures"] in p["items"]), None)
    partly = [x["gene"] for x in manifest.get("partly_covered") or []][:1]
    return {"partly": partly,
            "tool": tool if manifest.get("tool_pictures") else None, "gene": gene, "exon": sum(exons) // len(exons), "region": next(n for n in placed if n not in genes),
            "events": [[n, k] for n, k, _s in events], "change": "|".join(cells[k][row] for k in spec["key"]),
            "drawings": [["genome", "A caption the reader wrote (made up for this picture)"], ["circle", ""], [f"event:{EVENTS}|{fused}", ""],
                         [f"gene:{gene}|{gene}", "The exons that are missing"]]
            + [["chart:" + c["id"], ""] for c in manifest["charts"][:1] if c["status"] == "built"]}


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
    plan = json.loads(os.environ["REPORT_PICTURES"])
    manifest = manifest_of((report / "data" / "manifest.js").read_text())
    errors, outside = [], []
    base = "file://" + str(report)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": width, "height": 820},
                                  device_scale_factor=scale)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.on("request", lambda r: outside.append(r.url)
                if not r.url.startswith((base, "data:", "blob:")) else None)
        page.goto(base + "/index.html")
        page.wait_for_selector("section.cr-tab:not([hidden])")

        def open_tab(tab):
            page.click(f'.cr-tablink[data-tab="{tab}"]')
            page.wait_for_selector(f'section.cr-tab[data-tab="{tab}"]:not([hidden])')
            page.wait_for_timeout(1500)      # frames have their page, figures are drawn

        # ---- every tab as it opens; a browser once more, a line opened ---
        for number, tab in enumerate(manifest["tabs"], start=1):
            open_tab(tab["id"])
            page.screenshot(path=str(out_dir / tab_name(number, tab["id"])), full_page=True)
            for table in browsers_of(manifest, tab["id"])[:1]:
                root = f'.rt[data-table="{table}"] '
                page.click(root + "tr.vb-card >> nth=0 >> th.vb-title")
                page.wait_for_selector(root + ".vb-detail-cells dl.rt-cells")
                page.wait_for_timeout(1000)      # the answers of the services are drawn
                page.evaluate("() => window.scrollTo(0, 0)")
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

        # ---- under the genome: a chromosome, a gene, a region without one -----
        def panel(name, tab):
            return page.locator(f'.cr-tab[data-tab="{tab}"] .cr-part:not([hidden]) .cr-panel[data-panel="{name}"]').first

        open_tab("copy_number")
        page.evaluate("(r) => window.REPORT_PAGE.panels.openGene(r, null, true)", plan["gene"])
        page.wait_for_timeout(900)
        panel("chromosome", "copy_number").screenshot(path=str(out_dir / LEVELS[0][0]))
        page.evaluate("""(n) => document.querySelector('.cr-tab[data-tab="copy_number"] [data-go="exon:' + n + '"]')
                         .dispatchEvent(new MouseEvent('click', { bubbles: true }))""", plan["exon"])
        page.wait_for_timeout(600)
        panel("gene", "copy_number").screenshot(path=str(out_dir / LEVELS[1][0]))
        page.evaluate("(r) => window.REPORT_PAGE.panels.openGene(r, null, true)", plan["region"])
        page.wait_for_timeout(900)
        panel("gene", "copy_number").screenshot(path=str(out_dir / LEVELS[2][0]))

        # ---- the pictures of the methylation tool ------------------------------
        if plan["tool"]:
            page.evaluate("([t, p]) => window.REPORT_PAGE.showTab(t, p)", plan["tool"])
            page.wait_for_selector(".cr-tool svg")
            page.wait_for_timeout(900)
            # the head of the page stays in view when it is scrolled: not over a picture
            page.evaluate("() => { document.querySelector('.cr-header').style.position = 'static'; }")
            panel("tool_pictures", plan["tool"][0]).screenshot(path=str(out_dir / TOOL[0]))
            page.evaluate("() => { document.querySelector('.cr-header').style.position = ''; }")

        # ---- a gene that is read in part, in a page of its own ------------------
        for gene in plan["partly"]:
            own = browser.new_context(viewport={"width": width, "height": 1000}, device_scale_factor=scale).new_page()
            own.on("pageerror", lambda e: errors.append("read in part: " + str(e)[:200]))
            own.goto(base + "/index.html")
            own.click('.cr-tablink[data-tab="genes"]')
            own.wait_for_selector('.cr-tab[data-tab="genes"] tr[data-entry]')
            own.click('[data-act="genes-all"]')
            own.click(f'tr[data-entry="{gene}"]')
            own.wait_for_timeout(600)
            own.evaluate("""(g) => { const box = document.querySelector('tr[data-entry="' + g + '"]').closest('.cr-box');
              box.scrollTop = document.querySelector('tr[data-entry="' + g + '"]').offsetTop - 120; window.scrollTo(0, 0); }""", gene)
            own.screenshot(path=str(out_dir / PARTLY[0][0]), full_page=True)
            for box in own.locator(".cr-variations .cr-states input[type=checkbox]").all():
                box.check()
            own.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", "cn_changes")
            own.wait_for_timeout(900)
            line = own.locator(f'.rt[data-table="cn_changes"] tr[data-key^="{gene}:"]').first
            line.scroll_into_view_if_needed()
            line.locator("input.rt-box").check()
            own.wait_for_timeout(600)
            line.evaluate("(tr) => tr.scrollIntoView({ block: 'center' })")
            own.wait_for_timeout(300)
            own.locator('.rt[data-table="cn_changes"]').first.screenshot(path=str(out_dir / PARTLY[1][0]))
            own.click("#final-open")
            own.wait_for_selector("#final-body .fr-part", state="attached")
            own.wait_for_timeout(900)
            own.locator("#final-body").screenshot(path=str(out_dir / PARTLY[2][0]))
            own.context.close()

        # ---- one event of every kind ------------------------------------------
        open_tab("rearrangements")
        for name, key in plan["events"]:
            page.evaluate("([t, k]) => window.REPORT_PAGE.panels.openEvent(t, k)", [EVENTS, key])
            page.wait_for_selector(f'.cr-panel[data-panel="event"][data-row={json.dumps(key)}]')
            page.wait_for_timeout(400)
            panel("event", "rearrangements").screenshot(path=str(out_dir / name))

        # ---- the final report: two rows of every table with a card, one row
        # excluded with a reason, drawings with captions, printed -------------
        included, excluded = 0, 0
        for card in manifest["case_cards"]:
            box = f'.rt[data-table="{card["table"]}"] '
            page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", card["table"])
            page.wait_for_timeout(700)
            for n in range(min(2, page.locator(box + "tr[data-key] input.rt-box").count())):
                page.check(box + f"tr[data-key] input.rt-box >> nth={n}")
                page.wait_for_timeout(200)
                included += 1
            if not excluded and page.locator(box + 'tr.vb-card >> nth=2 >> [data-act="exclude"]').count():
                page.click(box + 'tr.vb-card >> nth=2 >> [data-act="exclude"]')
                page.keyboard.type(REASON)
                excluded += 1
        page.evaluate("(id) => { window.REPORT_PAGE.showTable(id); }", "cn_changes")
        page.wait_for_timeout(700)
        page.check(f'.rt[data-table="cn_changes"] tr[data-key={json.dumps(plan["change"])}] input.rt-box')
        included += 1
        page.evaluate("""(list) => { const s = window.REPORT_PAGE.selection();
          list.forEach(d => { s.setDrawing(d[0], true); s.setCaption(d[0], d[1]); }); }""", plan["drawings"])
        page.click("#final-open")
        page.wait_for_selector("#final-body[data-drawings]", state="attached")
        page.wait_for_timeout(800)
        # what the reader ticks and types on the page itself, made up here
        if page.locator(".fr-tools input[data-final-of]").count():
            page.check(".fr-tools input[data-final-of]")
            page.wait_for_timeout(900)
        for name, text in WRITTEN:
            page.fill(f'[data-writes="{name}"]', text)
        page.wait_for_timeout(300)
        page.screenshot(path=str(out_dir / SCREEN), full_page=True, clip={"x": 0, "y": 0, "width": page.viewport_size["width"], "height": 1500})
        part = page.locator("#final-body [data-block]:has(.fr-switches)").first
        part.locator(".fr-below").last.locator("[role=button][aria-pressed=true]").nth(1).click()
        page.wait_for_timeout(900)
        part.screenshot(path=str(out_dir / TABLETS))
        part.locator(".fr-below").last.locator("[role=button]").nth(1).click()
        page.wait_for_timeout(900)
        page.pdf(path=str(out_dir / "final.pdf"), format="A4", prefer_css_page_size=True, print_background=True)
        subprocess.run(["pdftoppm", "-png", "-r", "96", str(out_dir / "final.pdf"), str(out_dir / "page")], check=True)
        sheets = sorted(out_dir.glob("page-*.png"))
        pages = browser.new_context(viewport={"width": 3 * 794 + 80, "height": 1123}, device_scale_factor=1).new_page()
        (out_dir / "sheets.html").write_text(
            "<body style='margin:20px;background:#8a8f94;display:flex;flex-wrap:wrap;gap:20px'>"
            + "".join(f"<img src='{f.name}' width='794'>" for f in sheets))
        pages.goto((out_dir / "sheets.html").as_uri())
        pages.wait_for_timeout(500)
        pages.screenshot(path=str(out_dir / FINAL), full_page=True)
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
    names = expected(zip_manifest(), zip_drawings())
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
    ap.add_argument("--width", type=int, default=1440, help="width of the page in page pixels")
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
        def count(start, end=""):
            return sum(1 for name in want if name.startswith(start) and name.endswith(end + ".png"))
        opened = count("tab_", "_opened")
        print(f"report_pictures: {len(want)} picture(s) of the constructed example: "
              f"one of each of its {count('tab_') - opened} tab(s), {opened} of a tab with the first card "
              f"of its table opened, {len(LEVELS)} of the levels under the genome, {count('event_')} of the kinds of "
              f"events, the printed final report and an IGV page")
        return 0

    env_dir = Path(args.env)
    python = env_dir / "bin" / "python"
    if not python.is_file() or not (env_dir / "browsers").is_dir():
        return fail(f"the test environment is not there: {env_dir} (docs/REPORT_TESTS.md says how it is made)")
    manifest = zip_manifest()
    if shutil.which("pdftoppm") is None:
        return fail("pdftoppm is not there; it makes the pages of the printed report into a picture")
    models = zip_drawings()
    names = expected(manifest, models)
    with tempfile.TemporaryDirectory(prefix="report_pictures_") as tmp:
        report = unzip(Path(tmp))
        taken = Path(tmp) / "taken"
        taken.mkdir()
        plan = plan_of(report, manifest, models)
        done = subprocess.run([str(python), str(Path(__file__).resolve()), "--drive", str(report),
                               str(taken), str(args.scale), str(args.width)],
                              capture_output=True, text=True, timeout=900,
                              env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"),
                                       REPORT_PICTURES=json.dumps(plan)))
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
