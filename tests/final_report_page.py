"""
final_report_page.py: reads the page of the final report for the tests, in the
browser (READ, run in the page of the case report) and from the file that
bin/render_final_report.py writes (read). Both give

  rows      [[table, key, [the text of each cell]]], every included row that
            stands on the page, from the top; a row that stands in the summary
            and in a part of its own is there twice
  notes     [[table, key, text]], what the reader wrote of a finding
  parts     the parts of the page, from the top
  lines     {field or figure or line at the head: text}
  warnings  what is said at the head of a selection that no longer matches
  texts     what the reader wrote: diagnosis, case, reviewer, date

What only the screen has (class fr-screen) is left out.
"""

import re
from html.parser import HTMLParser

READ = r"""() => {
  const root = document.querySelector('article.fr');
  const text = n => { const c = n.cloneNode(true); c.querySelectorAll('.fr-screen, svg').forEach(s => s.remove()); return c.textContent.replace(/\s+/g, ' ').trim(); };
  const all = q => Array.from(root.querySelectorAll(q)).filter(n => !n.closest('.fr-screen')), lines = {};
  ['field', 'figure', 'always'].forEach(k => all('[data-' + k + ']').forEach(n => { lines[k + '.' + n.getAttribute('data-' + k)] = text(n); }));
  const said = id => { const n = root.querySelector('#' + id); return n ? text(n) : null; };
  return { rows: all('[data-table][data-key]').map(n => [n.dataset.table, n.dataset.key, n.tagName === 'TR' ? Array.from(n.children).filter(c => !c.matches('.fr-own')).map(text) : [text(n)]]),
    notes: all('[data-note-of]').map(n => [n.dataset.noteOf, n.dataset.key, text(n)]),
    parts: all('section[data-part]').map(n => n.dataset.part), lines: lines,
    warnings: all('.fr-warning li').map(text),
    texts: { diagnosis: said('final-diagnosis'), case: said('case-interpretation'), reviewer: said('final-reviewer'), date: said('final-date') } };
}"""
EMPTY = ("br", "wbr", "img", "meta", "link", "input", "hr", "col")
TEXTS = {"final-diagnosis": "diagnosis", "case-interpretation": "case", "final-reviewer": "reviewer", "final-date": "date"}


def text_of(node):
    """The text of a node of the tree of final_sheet.py."""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        return node.get("long", "")
    return "".join(text_of(c) for c in node[2])


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


class Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.open = []       # [tag, attributes, the pieces of its text]
        self.found = {"rows": [], "notes": [], "parts": [], "lines": {}, "warnings": [], "texts": dict.fromkeys(TEXTS.values())}
        self.page = False

    def handle_starttag(self, tag, attrs):
        at = {k: v or "" for k, v in attrs}
        self.page = self.page or (tag == "article" and at.get("class") == "fr")
        if not self.page or tag in EMPTY:
            return
        self.open.append([tag, at, []])
        if "data-table" in at and "data-key" in at:
            at["row"] = [at["data-table"], at["data-key"], []]
            self.found["rows"].append(at["row"])
        if tag == "section" and "data-part" in at and "fr-screen" not in at.get("class", "").split():
            self.found["parts"].append(at["data-part"])

    def handle_startendtag(self, tag, attrs):
        if tag not in EMPTY:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_data(self, data):
        if not any(tag == "svg" for tag, _a, _t in self.open):
            for _tag, _at, pieces in self.open:
                pieces.append(data)

    def handle_endtag(self, tag):
        if not self.open or tag in EMPTY:
            return
        opened, at, pieces = self.open.pop()
        assert opened == tag, f"<{opened}> is closed by </{tag}>"
        text, above = flat("".join(pieces)), self.open[-1][1] if self.open else {}
        if tag == "td" and "row" in above:
            above["row"][2].append(text)
        if "row" in at and tag != "tr":
            at["row"][2].append(text)
        if "data-note-of" in at:
            self.found["notes"].append([at["data-note-of"], at["data-key"], text])
        for kind in ("field", "figure", "always"):
            if f"data-{kind}" in at:
                self.found["lines"][f"{kind}.{at[f'data-{kind}']}"] = text
        if tag == "li" and above.get("class") == "fr-warning":
            self.found["warnings"].append(text)
        if at.get("id") in TEXTS:
            self.found["texts"][TEXTS[at["id"]]] = text


def read(page):
    """The same of the text of a page."""
    reader = Reader()
    reader.feed(page)
    reader.close()
    return reader.found


# What the part "Filters, versions, excluded rows" of the tab Files says; run
# in the page of the case report while that part is in view.
RECORD = r"""() => {
  const root = document.querySelector('.cr-part:not([hidden]) [data-panel="record"]');
  const pairs = (q, at) => Array.from(root.querySelectorAll(q)).map(n => [n.getAttribute(at), n.textContent.trim()]);
  return { filters: pairs('dd[data-filters-of]', 'data-filters-of'), versions: pairs('dd[data-item]', 'data-item'),
    titles: Array.from(root.querySelectorAll('[data-part="excluded"] h4')).map(n => n.textContent),
    excluded: Array.from(root.querySelectorAll('table[data-part="excluded"]')).map(t => ({ table: t.dataset.table,
      headings: Array.from(t.querySelectorAll('thead th')).map(th => th.textContent),
      rows: Array.from(t.querySelectorAll('tbody tr[data-key]')).map(tr => [tr.dataset.key, tr.querySelector('[data-cell="reason"]').textContent]) })) };
}"""
