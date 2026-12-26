#!/usr/bin/env python3
"""
apply_pictures_opened_card.py

The pictures of the constructed example show what a table shown as a browser
(cards beside a panel of filters: the two variant tabs) adds to the report.

  tools/report_pictures.py      a tab with such a table is taken a second
                                time, with the first card of the table
                                opened (tab_NN_ID_opened.png): the marks,
                                the links and buttons, every column of the
                                row, the answers of the services. For the
                                picture of the final report the second row
                                of each such table is excluded with a
                                made-up reason, so that the picture shows
                                the rows that were reviewed and are not
                                reported. Which tabs have such a table is
                                read from the manifest of the example.
  tests/test_report_pictures.py the set of pictures it expects follows.

The tool still opens the constructed example of its own checkout and nothing
else.
"""

import sys

import patchlib

EDITS = {
    'tools/report_pictures.py': [
        (
            'Takes the pictures of the report that the repository keeps: one of every tab,\n'
            'one of the final report and one of an IGV page.\n',
            'Takes the pictures of the report that the repository keeps: one of every tab,\n'
            'one more of a tab whose table is shown as cards, with a card opened, one of\n'
            'the final report and one of an IGV page.\n',
        ),
        (
            '  final_report.png  the final report after the first row that every table\n'
            '                    shows was included; nothing enters it by itself\n',
            '  tab_NN_ID_opened.png\n'
            '                    a tab with a table shown as a browser (cards beside a\n'
            '                    panel of filters), once more, with the first card of the\n'
            '                    table opened: the marks, the links and buttons, every\n'
            '                    column of the row, the answers of the services\n'
            '  final_report.png  the final report after the first row that every table\n'
            '                    shows was included, and the second row of each table\n'
            '                    shown as a browser excluded with a made-up reason;\n'
            '                    nothing enters it by itself\n',
        ),
        (
            'VERSION = "0.1.0"\n',
            'VERSION = "0.2.0"\n',
        ),
        (
            'PNG = b"\\x89PNG\\r\\n\\x1a\\n"\n',
            'PNG = b"\\x89PNG\\r\\n\\x1a\\n"\n'
            'REASON = "a reason the reader wrote (made up for this picture)"\n',
        ),
        (
            'def expected(manifest):\n'
            '    """The pictures of one example, in order: (file name, what it shows)."""\n'
            '    out = []\n'
            '    for number, tab in enumerate(manifest["tabs"], start=1):\n'
            '        out.append((f"tab_{number:02d}_{tab[\'id\']}.png",\n'
            '                    f"the tab \\"{tab[\'label\']}\\" as it opens"))\n'
            '    out.append((FINAL, "the final report after the first row that every table shows was included"))\n',
            'def browsers_of(manifest, tab):\n'
            '    """The tables of a tab that are shown as a browser, as the manifest\n'
            '    lists them."""\n'
            '    return [t["id"] for t in manifest["tables"]\n'
            '            if t.get("tab") == tab and t.get("status") == "built"\n'
            '            and (t.get("form") or {}).get("shape") == "browser"]\n'
            '\n'
            '\n'
            'def tab_name(number, tab):\n'
            '    return f"tab_{number:02d}_{tab}.png"\n'
            '\n'
            '\n'
            'def opened_name(number, tab):\n'
            '    return f"tab_{number:02d}_{tab}_opened.png"\n'
            '\n'
            '\n'
            'def expected(manifest):\n'
            '    """The pictures of one example, in order: (file name, what it shows)."""\n'
            '    out = []\n'
            '    for number, tab in enumerate(manifest["tabs"], start=1):\n'
            '        out.append((tab_name(number, tab["id"]),\n'
            '                    f"the tab \\"{tab[\'label\']}\\" as it opens"))\n'
            '        if browsers_of(manifest, tab["id"]):\n'
            '            out.append((opened_name(number, tab["id"]),\n'
            '                        f"the tab \\"{tab[\'label\']}\\" with the first card of its table opened"))\n'
            '    out.append((FINAL, "the final report after the first row that every table shows was included, and "\n'
            '                       "the second row of each table shown as a browser excluded with a made-up reason"))\n',
        ),
        (
            '    manifest = manifest_of((report / "data" / "manifest.js").read_text())\n'
            '    names = expected(manifest)\n'
            '    errors, outside = [], []\n',
            '    manifest = manifest_of((report / "data" / "manifest.js").read_text())\n'
            '    errors, outside = [], []\n',
        ),
        (
            '        # ---- every tab as it opens ----------------------------------------\n'
            '        for (name, _), tab in zip(names, manifest["tabs"]):\n'
            '            open_tab(tab["id"])\n'
            '            page.screenshot(path=str(out_dir / name), full_page=True)\n',
            '        # ---- every tab as it opens; a tab of cards once more, a card opened --\n'
            '        for number, tab in enumerate(manifest["tabs"], start=1):\n'
            '            open_tab(tab["id"])\n'
            '            page.screenshot(path=str(out_dir / tab_name(number, tab["id"])), full_page=True)\n'
            '            for table in browsers_of(manifest, tab["id"])[:1]:\n'
            '                root = f\'.rt[data-table="{table}"] \'\n'
            '                page.click(root + "tr.vb-card >> nth=0 >> td.vb-body")\n'
            '                page.wait_for_selector(root + ".vb-detail-cells dl.rt-cells")\n'
            '                page.wait_for_timeout(1000)      # the answers of the services are drawn\n'
            '                page.screenshot(path=str(out_dir / opened_name(number, tab["id"])), full_page=True)\n'
            '                page.click(root + \'[data-act="detail-close"]\')\n',
        ),
        (
            '        # ---- the final report: the first row every table shows --------------\n'
            '        included = 0\n',
            '        # ---- the final report: the first row every table shows; of a table\n'
            '        # with three states per row, the second row excluded with a reason ----\n'
            '        included, excluded = 0, 0\n',
        ),
        (
            '                    return n;\n'
            '                }""", tab["id"])\n'
            '        page.click("#final-open")\n',
            '                    return n;\n'
            '                }""", tab["id"])\n'
            '            for table in browsers_of(manifest, tab["id"]):\n'
            '                second = f\'.rt[data-table="{table}"] tr.vb-card >> nth=1\'\n'
            '                page.wait_for_timeout(500)       # the cards are drawn again with the included row\n'
            '                if page.locator(second).count():\n'
            '                    page.click(second + \' >> [data-act="exclude"]\')\n'
            '                    page.keyboard.type(REASON)\n'
            '                    excluded += 1\n'
            '        page.click("#final-open")\n',
        ),
        (
            '    print(json.dumps({"errors": errors, "outside": sorted(set(outside)), "included": included,\n'
            '                      "igv": links[0]}))\n',
            '    print(json.dumps({"errors": errors, "outside": sorted(set(outside)), "included": included,\n'
            '                      "excluded": excluded, "igv": links[0]}))\n',
        ),
        (
            '        print(f"report_pictures: {len(want)} picture(s) of the constructed example: "\n'
            '              f"one of each of its {len(want) - 2} tab(s), the final report and an IGV page")\n',
            '        opened = sum(1 for name in want if name.endswith("_opened.png"))\n'
            '        print(f"report_pictures: {len(want)} picture(s) of the constructed example: "\n'
            '              f"one of each of its {len(want) - 2 - opened} tab(s), {opened} of a tab with the first card "\n'
            '              f"of its table opened, the final report and an IGV page")\n',
        ),
        (
            '    print(f"report_pictures: {len(want)} picture(s), {total} bytes; {seen[\'included\']} row(s) included "\n'
            '          f"for the final report; IGV page {seen[\'igv\']}; 0 page errors, 0 requests outside the example")\n',
            '    print(f"report_pictures: {len(want)} picture(s), {total} bytes; {seen[\'included\']} row(s) included "\n'
            '          f"and {seen[\'excluded\']} excluded with a made-up reason for the final report; "\n'
            '          f"IGV page {seen[\'igv\']}; 0 page errors, 0 requests outside the example")\n',
        ),
    ],
    'tests/test_report_pictures.py': [
        (
            'The pictures of the report that the repository keeps are one of every tab of\n'
            'the constructed example, one of its final report and one of an IGV page, and\n'
            'nothing else; and the tool that takes them cannot be pointed at any other\n'
            'report.\n',
            'The pictures of the report that the repository keeps are one of every tab of\n'
            'the constructed example, one more of a tab whose table is shown as cards\n'
            '(with a card opened), one of its final report and one of an IGV page, and\n'
            'nothing else; and the tool that takes them cannot be pointed at any other\n'
            'report.\n',
        ),
        (
            " 2. the pictures are named after the tabs of the example's own manifest, in\n"
            '    the order of the page, with the final report and the IGV page after them\n',
            " 2. the pictures are named after the tabs of the example's own manifest, in\n"
            '    the order of the page, a tab whose table is shown as cards followed by\n'
            '    its picture with a card opened, with the final report and the IGV page\n'
            '    after them\n',
        ),
        (
            '        want = [f"tab_{n:02d}_{tab}.png" for n, tab in enumerate(tabs, start=1)]\n'
            '        want += ["final_report.png", "igv_page.png"]\n',
            '        cards = {t["tab"] for t in manifest["tables"] if t.get("status") == "built"\n'
            '                 and (t.get("form") or {}).get("shape") == "browser"}\n'
            '        want = []\n'
            '        for n, tab in enumerate(tabs, start=1):\n'
            '            want.append(f"tab_{n:02d}_{tab}.png")\n'
            '            if tab in cards:\n'
            '                want.append(f"tab_{n:02d}_{tab}_opened.png")\n'
            '        want += ["final_report.png", "igv_page.png"]\n',
        ),
        (
            '        check("2. one picture of every tab of the example, the final report and an IGV page",\n'
            '              bool(tabs) and all(n in have for n in want), f"missing {[n for n in want if n not in have]}")\n',
            '        check("2. one picture of every tab of the example, one more of a tab of cards with a card opened, "\n'
            '              "the final report and an IGV page",\n'
            '              bool(tabs) and bool(cards) and all(n in have for n in want),\n'
            '              f"missing {[n for n in want if n not in have]}")\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'pictures_opened_card_v1', '.picopen.bak', EDITS))
