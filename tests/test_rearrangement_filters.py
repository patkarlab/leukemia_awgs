#!/usr/bin/env python3
"""
test_rearrangement_filters.py

Tests the check that bin/check_report_interactive.py makes on the
Rearrangements tab, on the made-up fixture of
bin/dashboard_builder/fixtures/rearrangements. No patient data.

  1. the fixture tab, as built                         every filter acts
  2. the default state of the fixture                  the two rows marked
                                                       default_view
  3. an option whose condition matches no row          reported
  4. an option whose condition matches every row       reported
  5. a threshold bound to a field no row has           reported
  6. a row taken out of the page                       reported
  7. a default that is not the pipeline's default_view reported
  8. the same page on a report, where a filter may     not reported
     have nothing to act on (every_filter off)

Usage
-----
    python3 tests/test_rearrangement_filters.py

Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "bin"))
import check_report_interactive as cri  # noqa: E402

PASSES = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}\n        {detail}")


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"test setup: {old!r} found {text.count(old)} "
                         f"times in the fixture page")
    return text.replace(old, new)


def main() -> int:
    page = cri.build_fixture_tab()
    failures, note = cri.check_rearrangements(page, every_filter=True)
    check("the fixture tab as built: every filter acts", failures == [],
          "; ".join(failures))
    print(f"        ({note})")

    spec = cri.json.loads(cri.RX_SPEC.search(page).group(1))
    rows = [cri.json.loads(cri.html.unescape(m.group(2)))
            for m in cri.RX_ROW.finditer(page)]
    default, _all = cri.rx_states(spec)
    shown = [d for d in rows if cri.rx_pass(d, spec, default)]
    check("the default state shows the two rows marked default_view",
          len(shown) == 2 and all(d["dv"] == 1 for d in shown), str(shown))

    def reported(text, words, every_filter=True):
        found, _ = cri.check_rearrangements(text, every_filter=every_filter)
        return any(words in line for line in found), "; ".join(found)

    broken = swap(page, '[["rule", "eq", "window"]]',
                  '[["rule", "eq", "no such rule"]]')
    ok, said = reported(broken, "rule = window: shows no row")
    check("an option that matches no row is reported", ok, said)

    broken = swap(page, '[["callers", "gt", 3]]', '[["callers", "gt", 0]]')
    ok, said = reported(broken, "callers = gt3: does not change")
    check("an option that matches every row is reported", ok, said)
    ok, said = reported(broken, "does not change", every_filter=False)
    check("... but not on a report, where a filter may have nothing to act "
          "on", not ok, said)

    broken = swap(page, '"field": "reads"', '"field": "no_such_field"')
    ok, said = reported(broken, "reads at least")
    check("a threshold bound to a field no row has is reported", ok, said)

    first = cri.RX_ROW.search(page).group(0)
    ok, said = reported(swap(page, first, "<tr"), "a row is missing")
    check("a row taken out of the page is reported", ok, said)

    broken = re.sub(r'("default": )3(, "exempt": \[\["excl", "eq", 1\]\])',
                    r"\g<1>0\g<2>", page)
    if broken == page:
        raise SystemExit("test setup: the molecules default was not found")
    ok, said = reported(broken, "default_view")
    check("a default that is not the pipeline's default_view is reported",
          ok, said)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
