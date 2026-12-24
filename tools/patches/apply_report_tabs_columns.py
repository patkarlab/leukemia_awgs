#!/usr/bin/env python3
"""
The table of tabs gains two columns, and the builder folder is named back into the repository.

assets/report_tabs.tsv now says which tab the report opens on (first) and what a tab says while
no table of it is in the report (empty). Its one reader, bin/report_inputs.py, reads the two
columns and holds the table to one first tab; its test follows. The ignore rule that keeps run
output out of the repository ("report_*/") also hid bin/report_builder/; the folder is named
back in by its full path.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'.gitignore': [('report_*/\nreport_*.zip\n', 'report_*/\n!/bin/report_builder/\nreport_*.zip\n')], 'bin/report_inputs.py': [('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('TAB_COLUMNS = ("tab", "order", "title")\n', 'TAB_COLUMNS = ("tab", "order", "title", "first", "empty")\nYES_NO = ("yes", "no")\n'), ('    """The tabs of the report in their order: a list of dicts."""\n', '    """The tabs of the report in their order: a list of dicts.\n\n    first is "yes" on the one tab the report opens on; empty is what a tab\n    says while no table of it is in the report.\n    """\n'), ('                             % (where, row["order"]))\n        seen.add(row["tab"])\n', '                             % (where, row["order"]))\n        if row["first"] not in YES_NO:\n            raise ValueError("%s: first is %r, not yes or no"\n                             % (where, row["first"]))\n        seen.add(row["tab"])\n'), ('        raise ValueError("%s: no tab" % path)\n    tabs.sort(key=lambda row: int(row["order"]))\n', '        raise ValueError("%s: no tab" % path)\n    opened = [row["tab"] for row in tabs if row["first"] == "yes"]\n    if len(opened) != 1:\n        raise ValueError("%s: one tab is first, not %d (%s)"\n                         % (path, len(opened), ", ".join(opened) or "none"))\n    tabs.sort(key=lambda row: int(row["order"]))\n')], 'tests/test_report_inputs.py': [('TABS_GOOD = ["# tabs", "tab\\torder\\ttitle", "two\\t2\\tSecond tab", "one\\t1\\tFirst (tab)",\n             "files\\t3\\tFiles"]\n', 'TABS_GOOD = ["# tabs", "tab\\torder\\ttitle\\tfirst\\tempty",\n             "two\\t2\\tSecond tab\\tno\\tNothing yet.",\n             "one\\t1\\tFirst (tab)\\tyes\\tNothing yet.",\n             "files\\t3\\tFiles\\tno\\tNothing yet."]\n'), ('    check("10 a title is kept as written", tabs[0]["title"] == "First (tab)")\n    for name, lines in (\n', '    check("10 a title is kept as written", tabs[0]["title"] == "First (tab)")\n    check("10 the tab the report opens on",\n          [t["tab"] for t in tabs if t["first"] == "yes"] == ["one"])\n    for name, lines in (\n'), ('            ("a key twice", TABS_GOOD + ["one\\t4\\tAgain"]),\n            ("an order twice", TABS_GOOD + ["four\\t2\\tFourth"]),\n            ("an order that is no number", TABS_GOOD + ["four\\tlast\\tFourth"]),\n            ("a key that is not a key", TABS_GOOD + ["Four\\t4\\tFourth"]),\n', '            ("a key twice", TABS_GOOD + ["one\\t4\\tAgain\\tno\\tNothing."]),\n            ("an order twice", TABS_GOOD + ["four\\t2\\tFourth\\tno\\tNothing."]),\n            ("an order that is no number", TABS_GOOD + ["four\\tlast\\tFourth\\tno\\tNothing."]),\n            ("a key that is not a key", TABS_GOOD + ["Four\\t4\\tFourth\\tno\\tNothing."]),\n            ("a second first tab", TABS_GOOD + ["four\\t4\\tFourth\\tyes\\tNothing."]),\n            ("no first tab", TABS_GOOD[:3] + TABS_GOOD[4:]),\n            ("first that is not yes or no", TABS_GOOD + ["four\\t4\\tFourth\\tmaybe\\tNothing."]),\n            ("the columns of before", ["tab\\torder\\ttitle", "one\\t1\\tFirst"]),\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "report_tabs_columns_v1", ".tabscols.bak", EDITS))
