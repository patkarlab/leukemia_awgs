#!/usr/bin/env python3
"""Validate the interactive controls of every built sample report in a bundle.

Rationale
---------
A dashboard control that is wired to the wrong column does not fail loudly.
It returns a plausible-looking table, and in the case that prompted this
script it returned an empty one, which reads as a genuine absence of events
rather than as a defect. Nothing downstream catches that: the build succeeds,
the zip is produced, the report is signed out.

The specific defect was an index computed against one representation of the
table and applied to another. The supporting-read threshold resolved its
column by scanning thead after DataTables had detached the hidden columns'
<th> elements, so the index enumerated visible columns while the row data
stayed indexed over all of them. Four hidden columns preceded the target, the
threshold was applied to a free-text column four positions earlier, and every
row scored zero.

The parser now supplies the index, so the two representations cannot diverge.
This script asserts that they have not: it reads the index the report will
use and confirms that the header at that position is the supporting-read
column and that the column holds numbers.

Checks per sample report
------------------------
  1. the threshold control markup is present
  2. the emitted supportCol is an integer, or -1 with the disabled path taken
  3. the <th> at that index is the supporting-read header
  4. the <td> cells at that index carry numeric data-order values
  5. the predicate keeps rows it cannot parse rather than dropping them
  6. the index is assigned once, from a literal, and never recomputed
  7. the SV-type filter admits graded rows, so a report whose only findings
     are intrachromosomal does not open on a table that excludes them

Reports with no translocation table are skipped, which is a legitimate
outcome and not a failure.

The Rearrangements tab
----------------------
The filters of the Rearrangements tab are data: the page carries their
specification as JSON and applies it with a small interpreter. This script
reads the same specification and the data of every row from the built page
and evaluates it, so it checks what the page does without a browser (none
is installed where the pipeline runs). When node is on the PATH, the
interpreter is also cut out of the page and run on the same rows, and the
two must agree on every state tried; without node that cross-check is
skipped and the output says so.

On every report that has the tab:
  8. every junction the page declares carries its data, so no row has been
     removed from the page
  9. the default state shows exactly the rows the pipeline marked
     default_view
 10. with every filter at "all" and the excluded switch on, every row shows

On the fixture (bin/dashboard_builder/fixtures/rearrangements, made-up
rows with at least one on each side of every filter), which is built here
through the tab's own parser and template on every run:
 11. every option of every filter, every preset of every threshold, a free
     number, and the excluded switch each change the number of visible
     rows, and none empties the table. A filter that stops acting fails
     the build.

Accepts a build directory, a distributed .zip bundle, or a single report
file, so the artefact that actually reaches a reader can be validated without
being unpacked first.

The report of a case
--------------------
  check_report_interactive.py --case-report DIR --inputs inputs.tsv \\
      --assets DIR --vendor DIR [--case ID] [--builder DIR]

checks the folder of a case report (bin/report_builder/) and nothing else:
the rows of every table equal their sources, every column can be reached,
the starting views are the asset tables', every IGV page loads the report's
own copy of the viewer, and no file the builder wrote holds an internet
address. The checks are bin/report_builder/check_report.py, taken from
--builder where it is given and from beside this script otherwise. Run on
the folder after it was moved, this is the gate of the step that builds
the report. Its exit status is that of check_report.py: 0 passed, 1 not.

Exit status
-----------
  0  every report checked passed, or none contained a translocation table
  1  at least one report failed a check
  2  the path is unusable or holds no sample reports
"""

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path


SUPPORT_HEADER_PATTERN = re.compile(r"supporting[\s-]*reads?", re.I)
SUPPORT_COL_PATTERN = re.compile(r"\bsupportCol\s*=\s*([^;]+);")
IGV_OFFSET_PATTERN = re.compile(r"\bigvOffset\s*=\s*(\d+)")


class TranslocationTableParser(HTMLParser):
    """Collect the header labels and the first body row of table#tx-table.

    A dedicated parser rather than a regex because the cells carry attributes
    that matter (data-order) and nesting has to be tracked to know which row
    a cell belongs to. Standard library only: the builder environment is
    jinja2 plus the standard library and this script must not widen that.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_table = False
        self.depth = 0
        self.section = None          # 'thead' or 'tbody'
        self.headers = []
        self.body_rows = []          # list of list of (text, data_order)
        self.row_tiers = []          # data-tier of each body row, aligned
        self.row_tras = []           # data-translocation, same alignment
        self._cell = None
        self._cell_order = None
        self._row = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            if attrs.get("id") == "tx-table":
                self.in_table = True
                self.depth = 1
            elif self.in_table:
                self.depth += 1
            return
        if not self.in_table or self.depth != 1:
            return
        if tag in ("thead", "tbody"):
            self.section = tag
        elif tag == "tr":
            self._row = []
            self._row_tier = attrs.get("data-tier")
            self._row_tra = attrs.get("data-translocation")
        elif tag in ("th", "td"):
            self._cell = []
            self._cell_order = attrs.get("data-order")

    def handle_endtag(self, tag):
        if tag == "table" and self.in_table:
            self.depth -= 1
            if self.depth == 0:
                self.in_table = False
            return
        if not self.in_table or self.depth != 1:
            return
        if tag in ("th", "td") and self._cell is not None:
            text = " ".join("".join(self._cell).split())
            if self._row is not None:
                self._row.append((text, self._cell_order))
            self._cell = None
            self._cell_order = None
        elif tag == "tr" and self._row is not None:
            if self.section == "thead" and not self.headers:
                self.headers = [text for text, _ in self._row]
            elif self.section == "tbody":
                self.body_rows.append(self._row)
                self.row_tiers.append(getattr(self, "_row_tier", None))
                self.row_tras.append(getattr(self, "_row_tra", None))
            self._row = None
        elif tag in ("thead", "tbody"):
            self.section = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def check_report(text, sample_rows=200):
    """Return a list of failure strings. Empty means the report passed.

    Takes the report text rather than a path so that the same checks apply
    whether the report is being read from a build directory or from inside
    the distributed archive. The archive is what leaves the pipeline, so it
    has to be checkable directly.
    """
    if 'id="tx-table"' not in text:
        return None                            # no table; nothing to check

    failures = []

    # 1. control markup ---------------------------------------------------
    for marker, label in (
        ('id="tx-support-filter"', "threshold button group"),
        ('id="tx-support-min"', "free numeric entry"),
        ('id="tx-support-count"', "row counter"),
        ('id="tx-support-warn"', "disabled-state notice"),
    ):
        if marker not in text:
            failures.append(f"missing {label} ({marker})")

    # 6. regression guard: no post-init DOM index discovery ---------------
    if "__txSuppIdx" in text:
        failures.append(
            "column index is re-derived from the DOM after initialisation "
            "(__txSuppIdx); this is the defect the parser-supplied index "
            "replaced")

    # 5. the predicate must keep rows it cannot parse ---------------------
    if "isFinite(value) ? (value >= minSupport) : true" not in text:
        failures.append(
            "threshold predicate is absent, or drops rows whose value it "
            "cannot parse; a resolver failure must degrade to an "
            "unfiltered table, not an empty one")

    # 2. the emitted index ------------------------------------------------
    # Exactly one assignment, from a literal. More than one means the value
    # is being recomputed somewhere, which is the shape of the original
    # defect regardless of what the recomputation is named: an index derived
    # at runtime can disagree with the data it indexes. A literal supplied by
    # the parser cannot.
    assignments = SUPPORT_COL_PATTERN.findall(text)
    if not assignments:
        failures.append("no supportCol assignment found in the report")
        return failures
    if len(assignments) > 1:
        failures.append(
            f"supportCol is assigned {len(assignments)} times "
            f"({', '.join(repr(a.strip()) for a in assignments)}); it must be "
            "assigned once from the parser and never recomputed")
        return failures

    expression = assignments[0].strip()

    # The offset is whatever the report emits, not whatever the expression
    # mentions. A sample without IGV snapshots renders no IGV column and sets
    # igvOffset to 0, so reading the token rather than its value shifts every
    # such report by one and reports a correct index as wrong.
    if "igvOffset" in expression:
        offset_match = IGV_OFFSET_PATTERN.search(text)
        if not offset_match:
            failures.append(
                "supportCol references igvOffset but no igvOffset assignment "
                "was found; the index cannot be validated")
            return failures
        igv_offset = int(offset_match.group(1))
    else:
        igv_offset = 0

    literal = re.match(r"^(-?\d+)", expression)
    if not literal:
        failures.append(f"supportCol is not a literal index: {expression!r}")
        return failures
    support_col = int(literal.group(1)) + igv_offset

    parser = TranslocationTableParser()
    parser.feed(text)
    headers = parser.headers

    if support_col < 0:
        # Legitimate only when the column genuinely is not in the table.
        if any(SUPPORT_HEADER_PATTERN.search(h) for h in headers):
            failures.append(
                "threshold disabled (supportCol -1) but a supporting-read "
                "header is present in the table")
        return failures

    # 3. the header at that index ----------------------------------------
    if support_col >= len(headers):
        failures.append(
            f"supportCol {support_col} is past the last column "
            f"({len(headers)} headers)")
        return failures

    label = headers[support_col]
    if not SUPPORT_HEADER_PATTERN.search(label):
        actual = [i for i, h in enumerate(headers)
                  if SUPPORT_HEADER_PATTERN.search(h)]
        failures.append(
            f"supportCol {support_col} points at {label!r}; the "
            f"supporting-read header is at {actual or 'no'} index")

    # 4. the cells at that index -----------------------------------------
    numeric = 0
    seen = 0
    for row in parser.body_rows[:sample_rows]:
        if support_col >= len(row):
            continue
        seen += 1
        cell_text, order = row[support_col]
        value = order if order not in (None, "") else cell_text
        try:
            float(value)
            numeric += 1
        except (TypeError, ValueError):
            pass
    if seen and numeric / seen < 0.8:
        failures.append(
            f"column {support_col} holds numbers in only {numeric}/{seen} "
            "sampled rows; the threshold would score the rest as zero")

    # 7. the SV-type filter must admit graded rows ------------------------
    # The tab opens on rearrangements, with other SV types behind an
    # unchecked switch. That is a reasonable default for browsing and a
    # silent failure for reporting: the actionable and defining calls in
    # this assay are frequently intrachromosomal, so a type-only filter can
    # hide every finding a sample has. It did. A row carrying a tier must
    # survive the filter whatever its type.
    #
    # Three conditions, because the weaker two pass vacuously. The attribute
    # must be emitted; the predicate must read it before falling through to
    # the type test; and the report must actually contain a graded row that
    # the type test would otherwise exclude, or the check proves nothing on
    # a sample whose findings happen all to be translocations.
    # Unconditional. Gating this on the presence of graded rows makes the
    # check inert on precisely the reports that carry the defect: one built
    # before the fix has no data-tier attributes at all, so a presence test
    # skips and the report passes while hiding every finding it holds.
    filt = text.find("data-translocation') !== '0'")
    if filt != -1:
        tier_read = text.find("getAttribute('data-tier')")
        if tier_read == -1 or tier_read > filt:
            failures.append(
                "the SV-type predicate excludes on data-translocation without "
                "first consulting data-tier; graded rows of other SV types are "
                "hidden until the switch is enabled, and in this assay the "
                "actionable and defining calls are frequently intrachromosomal")
        elif "data-tier" not in text:
            failures.append(
                "the predicate reads data-tier but no row carries it, so every "
                "row falls through to the SV-type test")

    graded = [i for i, v in enumerate(parser.row_tiers) if v == "1"]
    if graded:
        hidden = [i for i in graded
                  if i < len(parser.row_tras) and parser.row_tras[i] == "0"]
        if not hidden:
            # Every graded row in this sample is a translocation, so the
            # bypass is untested here. Not a failure: a sample's findings
            # are what they are. The condition above still holds for any
            # sample that does carry an intrachromosomal finding.
            pass

    return failures


RX_SPEC = re.compile(r'id="rx-filter-spec">(.*?)</script>', re.S)
RX_ROW = re.compile(r'<tr class="rx-row[^"]*" id="(rx\d+)" data-rx="([^"]*)"')
RX_TOTAL = re.compile(r'id="rx-table" data-rx-total="(\d+)"')
RX_CODE = re.compile(r"// rx-interpreter-begin(.*?)// rx-interpreter-end",
                     re.S)
RX_NODE = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const rxPass = new Function(input.code + '; return rxPass;')();
console.log(JSON.stringify(input.states.map(
  s => input.rows.filter(d => rxPass(d, input.spec, s)).length)));
"""


def rx_cond(data, cond):
    """One condition [field, op, value] on a row's data; mirrors rxCond."""
    value, op = data.get(cond[0]), cond[1]
    if op == "eq":
        return value == cond[2]
    if op == "ne":
        return value != cond[2]
    if value is None:
        return False
    if op == "ge":
        return value >= cond[2]
    if op == "gt":
        return value > cond[2]
    return False


def rx_pass(data, spec, state):
    """Whether a row shows under a state; mirrors rxPass in the template."""
    for f in spec["filters"]:
        chosen = state[f["id"]]
        if f["kind"] == "choice":
            option = next((o for o in f["options"] if o["value"] == chosen),
                          None)
            if option and not all(rx_cond(data, c) for c in option["all"]):
                return False
        elif f["kind"] == "threshold":
            exempt = f["exempt"] and all(rx_cond(data, c)
                                         for c in f["exempt"])
            if chosen > 0 and not exempt \
                    and not rx_cond(data, [f["field"], "ge", chosen]):
                return False
        elif f["kind"] == "switch":
            if not chosen and all(rx_cond(data, c)
                                  for c in f["hide_when_off"]):
                return False
    return True


def rx_states(spec):
    """(default, everything with the switches on) for a specification."""
    default = {f["id"]: f["default"] for f in spec["filters"]}
    everything = {f["id"]: (f["all_value"] if f["kind"] == "choice"
                            else 0 if f["kind"] == "threshold" else 1)
                  for f in spec["filters"]}
    return default, everything


def rx_node_counts(code, spec, rows, states):
    """Row counts per state from the page's own interpreter, or None when
    node is not installed."""
    node = shutil.which("node")
    if not node:
        return None
    run = subprocess.run(
        [node, "-e", RX_NODE], capture_output=True, text=True,
        input=json.dumps({"code": code, "spec": spec, "rows": rows,
                          "states": states}))
    if run.returncode != 0:
        raise RuntimeError(run.stderr.strip()[:300])
    return json.loads(run.stdout)


def check_rearrangements(text, every_filter=False):
    """(failures, note) for the Rearrangements tab of one page, or None
    when the page has no such tab. With every_filter, each filter must
    change the number of visible rows: that is asked of the fixture, not of
    a patient's report, where a filter may have nothing to act on."""
    spec_match = RX_SPEC.search(text)
    if not spec_match:
        return None
    failures = []
    try:
        spec = json.loads(spec_match.group(1))
        rows = [(m.group(1), json.loads(html.unescape(m.group(2))))
                for m in RX_ROW.finditer(text)]
    except ValueError as exc:
        return [f"the tab's specification or row data does not parse: "
                f"{exc}"], ""
    data = [d for _, d in rows]
    total = RX_TOTAL.search(text)
    if not total or int(total.group(1)) != len(rows):
        failures.append(
            f"the page declares {total.group(1) if total else 'no'} "
            f"junctions and {len(rows)} rows carry data: a row is missing "
            f"from the page")
    code = RX_CODE.search(text)
    if not code:
        failures.append("the filter interpreter is not marked in the page")
    for f in spec["filters"]:
        if f'id="rx-f-{f["id"]}"' not in text:
            failures.append(f"filter '{f['id']}' has no control in the page")
        if f["kind"] == "threshold" and f'id="rx-free-{f["id"]}"' not in text:
            failures.append(f"filter '{f['id']}' has no free entry")

    default, everything = rx_states(spec)
    tried = [("default", default), ("all", everything)]
    shown = {i for i, d in rows if rx_pass(d, spec, default)}
    marked = {i for i, d in rows if d.get("dv") == 1}
    if shown != marked:
        failures.append(
            f"the default state shows {len(shown)} rows and the pipeline "
            f"marks {len(marked)} as default_view; {len(shown ^ marked)} "
            f"differ")
    n_all = sum(rx_pass(d, spec, everything) for d in data)
    if n_all != len(rows):
        failures.append(f"with every filter at 'all' and the switches on, "
                        f"{n_all} of {len(rows)} rows show")

    if every_filter:
        def acts(label, state):
            tried.append((label, state))
            n = sum(rx_pass(d, spec, state) for d in data)
            if n == len(rows):
                failures.append(f"{label}: does not change the visible row "
                                f"count ({n} of {len(rows)})")
            elif n == 0:
                failures.append(f"{label}: shows no row of the fixture")
        for f in spec["filters"]:
            if f["kind"] == "choice":
                for o in f["options"]:
                    if o["value"] != f["all_value"]:
                        acts(f"{f['id']} = {o['value']}",
                             dict(everything, **{f["id"]: o["value"]}))
            elif f["kind"] == "threshold":
                # every preset, and 4 for the free entry
                values = sorted({v for v in f["presets"] if v > 0} | {4})
                for v in values:
                    acts(f"{f['id']} at least {v}",
                         dict(everything, **{f["id"]: v}))
            elif f["kind"] == "switch":
                acts(f"{f['id']} off", dict(everything, **{f["id"]: 0}))

    note = "interpreter checked by this script only (node not installed)"
    if code:
        states = [s for _, s in tried]
        try:
            counts = rx_node_counts(code.group(1), spec, data, states)
        except (RuntimeError, ValueError, OSError) as exc:
            counts = None
            failures.append(f"the page's interpreter did not run: {exc}")
        if counts is not None:
            note = f"page interpreter agrees on {len(states)} states (node)"
            for (label, state), n in zip(tried, counts):
                mine = sum(rx_pass(d, spec, state) for d in data)
                if n != mine:
                    failures.append(
                        f"{label}: the page's interpreter shows {n} rows, "
                        f"this script {mine}")
    return failures, note


def build_fixture_tab():
    """The Rearrangements tab built from the fixture through the tab's own
    parser and template."""
    builder = Path(__file__).resolve().parent / "dashboard_builder"
    fixture = builder / "fixtures" / "rearrangements" / "FIXTURE"
    if not fixture.is_dir():
        raise RuntimeError(f"fixture not found: {fixture}")
    sys.path.insert(0, str(builder))
    from jinja2 import Environment, FileSystemLoader
    from parsers import rearrangements
    parsed = rearrangements.parse(str(fixture), "FIXTURE")
    if not parsed.get("found"):
        raise RuntimeError(f"fixture not parsed: {parsed.get('reason')}")
    env = Environment(loader=FileSystemLoader(str(builder / "templates")),
                      trim_blocks=True, lstrip_blocks=True)
    return env.get_template("rearrangements_tab.html.j2").render(
        ctx={"rearrangements": parsed, "translocations": None})


def is_sample_report(name):
    """Sample reports only. The IGV pages are a different artefact."""
    base = name.rsplit("/", 1)[-1]
    return base.endswith("_report.html") and not base.endswith("_igv_report.html")


def iter_reports(root):
    """Yield (display_name, text) for every sample report under root.

    Accepts a build directory, a distributed .zip bundle, or a single report
    file. The archive is accepted because it is the artefact that actually
    reaches a reader, and requiring it to be unpacked first would put a
    manual step between the deliverable and its validation.
    """
    if root.is_dir():
        for path in sorted(root.rglob("*_report.html")):
            if is_sample_report(path.name):
                yield path.name, path.read_text(encoding="utf-8", errors="replace")
        return

    if root.suffix.lower() == ".zip":
        with zipfile.ZipFile(root) as archive:
            for name in sorted(archive.namelist()):
                if is_sample_report(name):
                    with archive.open(name) as handle:
                        yield (name.rsplit("/", 1)[-1],
                               handle.read().decode("utf-8", errors="replace"))
        return

    if root.suffix.lower() in (".html", ".htm"):
        yield root.name, root.read_text(encoding="utf-8", errors="replace")
        return

    raise ValueError(
        "expected a bundle directory, a .zip bundle, or a report .html file")


def case_report(argv):
    """The check of the report of a case: check_report.py of the builder's
    folder, with the arguments as they were given."""
    # No short forms: --case is an argument of the check, not a short
    # form of --case-report.
    ap = argparse.ArgumentParser(prog="check_report_interactive.py --case-report",
                                 add_help=False, allow_abbrev=False)
    ap.add_argument("--case-report", required=True)
    ap.add_argument("--builder", default=str(Path(__file__).resolve().parent / "report_builder"))
    known, rest = ap.parse_known_args(argv)
    builder = Path(known.builder)
    if not (builder / "check_report.py").is_file():
        print(f"check_report_interactive: no check_report.py in {builder}", file=sys.stderr)
        return 2
    sys.path.insert(0, str(builder))
    import check_report                              # noqa: E402
    return check_report.main(["--report", known.case_report] + rest)


def main():
    if "--case-report" in sys.argv[1:]:
        return case_report(sys.argv[1:])
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bundle",
                    help="bundle directory, .zip bundle, or a single report .html")
    ap.add_argument("--quiet", "-q", action="store_true",
                    help="print failures only")
    args = ap.parse_args()

    root = Path(args.bundle)
    if not root.exists():
        print(f"check_report_interactive: no such path: {root}", file=sys.stderr)
        return 2

    try:
        reports = list(iter_reports(root))
    except (ValueError, zipfile.BadZipFile) as exc:
        print(f"check_report_interactive: {root}: {exc}", file=sys.stderr)
        return 2

    if not reports:
        print(f"check_report_interactive: no sample reports found in {root}",
              file=sys.stderr)
        return 2

    failed = 0
    skipped = 0
    passed = 0

    # The fixture first: a filter of the Rearrangements tab that does not
    # act is a defect of the builder, whatever the reports hold.
    try:
        fixture = check_rearrangements(build_fixture_tab(), every_filter=True)
        fixture_failures, fixture_note = fixture if fixture else (
            ["the fixture page has no Rearrangements tab"], "")
    except Exception as exc:                       # noqa: BLE001
        fixture_failures, fixture_note = [f"fixture not built: {exc}"], ""
    if fixture_failures:
        failed += 1
        print("FAIL    Rearrangements tab, fixture")
        for line in fixture_failures:
            print(f"          {line}")
    elif not args.quiet:
        print(f"ok      Rearrangements tab, fixture: every filter acts; "
              f"{fixture_note}")

    for name, text in reports:
        result = check_report(text)
        rx = check_rearrangements(text)
        if rx is not None:
            result = (result or []) + [f"Rearrangements tab: {line}"
                                       for line in rx[0]]
        if result is None:
            skipped += 1
            if not args.quiet:
                print(f"skip    {name}: no translocation table")
            continue
        if result:
            failed += 1
            print(f"FAIL    {name}")
            for line in result:
                print(f"          {line}")
        else:
            passed += 1
            if not args.quiet:
                print(f"ok      {name}")

    print(f"\nchecked {len(reports)} reports: "
          f"{passed} passed, {failed} failed, {skipped} without a table")

    if failed:
        print("\nA control of the reports above is misconfigured: the "
              "supporting-read threshold, or a filter of the Rearrangements "
              "tab. A control applied to the wrong column, or one that does "
              "nothing, returns a plausible table rather than an error, so "
              "this is a blocking failure rather than a warning.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
