#!/usr/bin/env python3
"""
Part G of docs/layout_drawing/v4/WORK.md: kinds of change are words, depth and length in short form, one full stop between the sentences under a drawing, the summary of copy number names the changes.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/assets/css/report.css": [
        ('''.ev-table td.ev-named { min-width: 10rem; }
''',
         '''.ev-table td.ev-named { min-width: 8.4rem; }
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''    return wording;
''',
         '''    return wording;
  }

  /* A number of bases in words: one decimal from a thousand and from a million on. */
  function sizeWords(text) {
    var t = String(text).trim();
    if (!/^[0-9]+$/.test(t)) { return String(text); }
    var n = Number(t), of = n >= 1000000 ? [1000000, "Mb"] : n >= 1000 ? [1000, "kb"] : null;
    if (!of) { return n + " base" + (n === 1 ? "" : "s"); }
    var tenths = Math.floor((n * 10 + of[0] / 2) / of[0]);
    return thousands(Math.floor(tenths / 10)) + (tenths % 10 ? "." + tenths % 10 : "") + " " + of[1];
'''),
        ('''        if (text === null) { return null; }
      }
''',
         '''        if (text === null) { return null; }
      }
      if (rest === "length") { return sizeWords(text); }
'''),
        ('''      return thousands(text);
''',
         r'''      return thousands(text).replace(/\b([A-Z][A-Za-z0-9.-]*),(?=[A-Z])/g, "$1, ");   /* names in a list without a space */
'''),
        ('''      var under = d.said.map(function (t) { return ". " + t; }).join("") + (d.caption ? ". " + d.caption : "");
''',
         r'''      var said = d.said.concat(d.caption ? [d.caption] : []);
      var under = said.map(function (t, i) { return ". " + t.replace(/\.+$/, i === said.length - 1 ? "." : ""); }).join("");
'''),
        ('''          if (told && x.row.key === chosen.key) { listed.push([["b", {}, [told.head]], ["span", { "class": "fr-small" }, [" " + told.summary]]]); }
''',
         '''          if (told && x.row.key === chosen.key) { listed.push([["b", {}, [told.names]], ", " + told.summary]); }
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        (r'''IN_BRACES = re.compile(r"\{([^{}]+)\}")
''',
         r'''IN_BRACES = re.compile(r"\{([^{}]+)\}")
LENGTH = "length"      # {column:length}: a number of bases, said in kb or Mb
FULL_STOP = re.compile(r"\.+$")
NAMES_LISTED = re.compile(r"\b([A-Z][A-Za-z0-9.-]*),(?=[A-Z])")      # names in a list without a space
'''),
        ('''WORDS = CHANGES + ["copies.none", "copies.one", "copies.several", "chromosomes", "head", "normal",
                   "summary", "summary_one", "summary_parent", "summary_parent_one"]
''',
         '''NAMED = "summary."                                  # before a change, as the summary names it
WORDS = CHANGES + [NAMED + c for c in CHANGES] + ["copies.none", "copies.one", "copies.several", "chromosomes", "head", "normal",
                                                  "summary_normal", "summary_most", "summary_more", "summary_level_unsaid"]
SCOPES = ("whole", "arm", "part")                   # the order in which the summary names the changes
'''),
        ('''    {head, changes, parent, count, summary}."""
''',
         '''    {head, changes, parent, count, names, summary}. `names`: what the summary names, whole
    chromosomes and arms first and up to summary_most of them, the rest counted. A change
    has a name of its own for a number of copies where the words have a row
    summary.CHANGE.COPIES (monosomy, trisomy)."""
'''),
        ('''    listed, parent = [], []
''',
         '''    listed, parent, named = [], [], []
'''),
        ('''        name = f"{a['kind']}.{'part' if a['scope'] == 'part of arm' else a['scope']}"
''',
         '''        scope = "part" if a["scope"] == "part of arm" else a["scope"]
        name = f"{a['kind']}.{scope}"
'''),
        ('''        text = filled(words[name], chrom=short(a["chrom"]), arm=a["arm"], band=band, copies=filled(copies, n=n))
''',
         '''        of = {"chrom": short(a["chrom"]), "arm": a["arm"], "band": band, "copies": filled(copies, n=n)}
        text = filled(words[name], **of)
        named.append((SCOPES.index(scope), filled(words.get(f"{NAMED}{name}.{n}") or words[NAMED + name], **of)))
'''),
        ('''    said = [filled(words["summary_one" if len(listed) == 1 else "summary"], n=len(listed))]
    if parent:
        said.append(filled(words["summary_parent_one" if len(parent) == 1 else "summary_parent"], n=len(parent)))
''',
         '''    most, names = int(words["summary_most"]), [text for _scope, text in sorted(named, key=lambda x: x[0])]
    first = ", ".join(names[:most]) + (" " + filled(words["summary_more"], n=len(names) - most) if len(names) > most else "") if names else words["summary_normal"]
    said = [level.lower()] if level and level.lower() != words["summary_level_unsaid"] else []
'''),
        ('''            "parent": ", ".join(parent), "count": count, "summary": ", ".join(said)}
''',
         '''            "parent": ", ".join(parent), "count": count, "names": first[:1].upper() + first[1:], "summary": ", ".join(said + [count])}
'''),
        (r'''LEAD = re.compile(r"^[\s,;:/–-]+")


''',
         r'''LEAD = re.compile(r"^[\s,;:/–-]+")


def size_words(text) -> str:
    """A number of bases in words: one decimal from a thousand and from a million on
    (sizeWords of report_sheet.js). The exact number stands on the tab."""
    t = str(text).strip()
    if not re.fullmatch(r"[0-9]+", t):
        return str(text)
    n = int(t)
    for least, unit in ((1_000_000, "Mb"), (1_000, "kb")):
        if n >= least:
            tenths = (n * 10 + least // 2) // least
            return f"{thousands(tenths // 10)}{f'.{tenths % 10}' if tenths % 10 else ''} {unit}"
    return f"{n} base{'' if n == 1 else 's'}"


'''),
        ('''            if text is None:
                return None
''',
         '''            if text is None:
                return None
        if rest == LENGTH:
            return size_words(text)
'''),
        ('''        return thousands(text)
''',
         r'''        return NAMES_LISTED.sub(r"\1, ", thousands(text))
'''),
        ('''        under = "".join(f". {t}" for t in d["said"]) + (f". {d['caption']}" if d["caption"] else "")
''',
         '''        said = d["said"] + ([d["caption"]] if d["caption"] else [])
        under = "".join(f". {FULL_STOP.sub('.' if i == len(said) - 1 else '', t)}" for i, t in enumerate(said))
'''),
        ('''                    listed.append([["b", {}, [told["head"]]], ["span", {"class": "fr-small"}, [" " + told["summary"]]]])
''',
         '''                    listed.append([["b", {}, [told["names"]]], ", " + told["summary"]])
'''),
    ],
    "bin/report_builder/overview.py": [
        ('''import re

''',
         '''import re

import final_sheet
'''),
        ('''    unit A|B, A alone is said of a count of 0, and B of any other."""
''',
         r'''    unit A|B, A alone is said of a count of 0, and B of any other. x: a depth, with one
    decimal; length: a number of bases in kb or Mb (final_sheet.size_words)."""
    if unit == "length":
        return final_sheet.size_words(text)
    if unit == "x" and re.fullmatch(r"[0-9]+\.[0-9]+", text):
        text = f"{float(text):.1f}".removesuffix(".0")
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "words, lengths and the summary of copy number", ".words, lengths and the summary of copy number.bak", EDITS))
