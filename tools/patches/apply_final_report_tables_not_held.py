#!/usr/bin/env python3
"""
The final report lists every row of a selection whose table the report does not hold.

finalReport() of the report's engine listed a row as missing only when its table was one of the
report's tables. A saved selection can name a table the report no longer holds, or one whose step
did not run this time; those rows were left out without a word. They are now listed as missing,
table by table in the order of the names, as the command-line final report lists them. The
engine's test checks it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/report_builder/assets/js/report_engine.js': [('   * listed and not silently dropped or shown as unchanged. */\n', '   * listed and not silently dropped or shown as unchanged. So is every row\n   * of a table the selection names and the report does not hold. */\n'), ('    });\n    return { sections: sections, missing: missing, changed: changed };\n', '    });\n    var held = Object.create(null);\n    specs.forEach(function (spec) { held[spec.id] = true; });\n    Object.keys(selection.tables).sort().forEach(function (t) {\n      if (held[t]) { return; }\n      selection.keys(t).forEach(function (key) { missing.push({ table: t, key: key }); });\n    });\n    return { sections: sections, missing: missing, changed: changed };\n')], 'tests/test_report_engine.py': [(' 12. a row that is gone; a cell that has changed   listed, not dropped\n', ' 12. a row that is gone; a cell that has changed;  listed, not dropped\n     a table the report does not hold\n'), ('out.stale = E.finalReport(later, specs, back);\nsel.set(jobs.final.spec.id, t1.key(jobs.final.include[0]), false);\n', 'out.stale = E.finalReport(later, specs, back);\nconst elsewhere = E.Selection.fromJSON(JSON.parse(JSON.stringify(saved)), { case: "CASE_ONE" });\nelsewhere.set("a_table_not_held", "k9", true, {});\nelsewhere.set("a_table_not_held", "k1", true, {});\nout.elsewhere = E.finalReport(tables, specs, elsewhere);\nsel.set(jobs.final.spec.id, t1.key(jobs.final.include[0]), false);\n'), ('              [r["key"] for r in stale["sections"][0]["rows"]] == ["r3", "r4"])\n\n', '              [r["key"] for r in stale["sections"][0]["rows"]] == ["r3", "r4"])\n        elsewhere = out["elsewhere"]\n        check("12 every row of a table the report does not hold is listed",\n              elsewhere["missing"] == [{"table": "a_table_not_held", "key": "k9"},\n                                       {"table": "a_table_not_held", "key": "k1"}],\n              str(elsewhere["missing"]))\n        check("12 and the rows of the tables it holds are in the report as before",\n              elsewhere["sections"] == report["sections"] and elsewhere["changed"] == [])\n\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "final_report_tables_not_held_v1", ".notheld.bak", EDITS))
