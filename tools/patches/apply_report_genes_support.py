#!/usr/bin/env python3
"""
The rows of the tab Genes meet in one line.

The cells of the column Support had the name, and so the layout, of a block of the tab
Rearrangements. They have a name of their own.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '                  el("td", { class: "cr-support" }, [f.support, el("div", { class: "cr-small", text: f.callers })]), el("td", { class: "cr-reading", style: ink ? "color:" + ink : null, text: f.reading }),\n',
            '                  el("td", { class: "cr-evidence" }, [f.support, el("div", { class: "cr-small", text: f.callers })]), el("td", { class: "cr-reading", style: ink ? "color:" + ink : null, text: f.reading }),\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.cr-variations td.cr-support, .cr-variations td.cr-reading { min-width: 84px; }\n'
            '.cr-variations td.cr-change, .cr-variations td.cr-support, .cr-variations td.cr-reading { overflow-wrap: anywhere; }\n',
            '.cr-variations td.cr-evidence, .cr-variations td.cr-reading { min-width: 84px; }\n'
            '.cr-variations td.cr-change, .cr-variations td.cr-evidence, .cr-variations td.cr-reading { overflow-wrap: anywhere; }\n',
        ),
    ],
    'tests/test_report_browser_genes.py': [
        (
            '     and no column is out of view at 1280 and 1440 points\n',
            '     no column is out of view at 1280 and 1440 points, and the cells of a row meet in\n'
            '     one line at four widths\n',
        ),
        (
            "    known: Array.from(t.querySelectorAll('[data-known]')).map(n => [n.dataset.known, text(n)]), beyond: (n => n ? Number(n.dataset.beyond) : null)(t.querySelector('[data-beyond]')),\n"
            "    over: Array.from(t.querySelectorAll('.cr-box')).map(b => b.scrollWidth - b.clientWidth).concat([document.documentElement.scrollWidth - window.innerWidth]) };\n",
            "    known: Array.from(t.querySelectorAll('[data-known]')).map(n => [n.dataset.known, text(n)]), beyond: (n => n ? Number(n.dataset.beyond) : null)(t.querySelector('[data-beyond]')),\n"
            "    uneven: Array.from(t.querySelectorAll('.cr-variations tr, .cr-genetable tr')).filter(r => { const c = Array.from(r.children).map(e => e.getBoundingClientRect()).filter(b => b.width); return c.some(b => Math.abs(b.top - c[0].top) > 0.6 || Math.abs(b.bottom - c[0].bottom) > 0.6); }).length,\n"
            "    over: Array.from(t.querySelectorAll('.cr-box')).map(b => b.scrollWidth - b.clientWidth).concat([document.documentElement.scrollWidth - window.innerWidth]) };\n",
        ),
        (
            '    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "outside": [], "groups": {}, "genes": {}, "states": {}, "over": {}}\n',
            '    plan, seen = json.loads(os.environ["REPORT_PLAN"]), {"errors": [], "outside": [], "groups": {}, "genes": {}, "states": {}, "over": {}, "uneven": {}}\n',
        ),
        (
            '                seen["over"][f"{name} {width}"] = page.evaluate(VIEW)["over"]\n'
            '            if seen["groups"][name][0]["outside"]:\n',
            '                seen["over"][f"{name} {width}"] = page.evaluate(VIEW)["over"]\n'
            '            for width in (1100, 1280, 1440, 1920):\n'
            '                page.set_viewport_size({"width": width, "height": 900})\n'
            '                page.wait_for_timeout(60)\n'
            '                seen["uneven"][f"{name} {width}"] = page.evaluate(VIEW)["uneven"]\n'
            '            page.set_viewport_size({"width": 1440, "height": 900})\n'
            '            if seen["groups"][name][0]["outside"]:\n',
        ),
        (
            '            check("10 no column is out of view at 1280 and at 1440 points", all(max(v) <= 1 for v in seen["over"].values()) and len(seen["over"]) == 2 * len(plan["groups"]), {k: v for k, v in seen["over"].items() if max(v) > 1})\n'
            '            check("10 nothing is asked of any host", seen["outside"] == [], seen["outside"][:3])\n',
            '            check("10 no column is out of view at 1280 and at 1440 points", all(max(v) <= 1 for v in seen["over"].values()) and len(seen["over"]) == 2 * len(plan["groups"]), {k: v for k, v in seen["over"].items() if max(v) > 1})\n'
            '            check("10 the cells of every row share one top and one bottom line, at every width", not any(seen["uneven"].values()) and len(seen["uneven"]) == 4 * len(plan["groups"]), {k: v for k, v in seen["uneven"].items() if v})\n'
            '            check("10 nothing is asked of any host", seen["outside"] == [], seen["outside"][:3])\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_genes_support_v1', '.reportgenessupport.bak', EDITS))
