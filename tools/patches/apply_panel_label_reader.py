#!/usr/bin/env python3
"""
apply_panel_label_reader.py

Every script reads a panel label through the shared reader.

What
----
  * bin/panel_labels.py gains components() (the entries a label joins
    with ',', '/' or '+', each left whole), token_list() (the tokens of
    norm_tokens in label order) and flat_label() (a label as one word).
  * bin/filter_al_somatic_candidates.py split a label at '/' and '+'
    itself and so never at ','. A gene in a comma-joined interval of
    aWGS_AL_v2 counted as off panel and its variants left the somatic
    table. It now uses components() and flat_label().
  * bin/call_gene_cnv.py, bin/build_panel_t2t.py and
    bin/build_gene_model.py each had a split of their own; they use the
    shared reader. On every panel BED of the repository the result is the
    same as before (no label has a '+'; the legacy labels have no ',').
  * bin/check_code_symbols.py (0.2.0): a pattern row may be limited to
    lines of code and may exempt files, so that a label split outside
    the shared reader fails the gate. assets/code_scan_patterns.tsv gets
    the two columns; the pattern rows themselves are added through the
    row applier.
  * tools/apply_review_rows.py knows the two tables of the code gate.

Usage
-----
    python3 tools/patches/apply_panel_label_reader.py --check
    python3 tools/patches/apply_panel_label_reader.py
    python3 tools/patches/apply_panel_label_reader.py --revert

Backup: <file>.labelreader.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/code_scan_patterns.tsv': [('# (a disease scope, a placeholder) and is not looked for.\n#\n', '# (a disease scope, a placeholder) and is not looked for.\n# kind label_split: a panel label split or re-joined outside the shared\n# reader, bin/panel_labels.py. Looked for in lines of code only (where =\n# code), not in the files named in except_files.\n#\n'), ('kind\tpattern\tmeaning\n', 'kind\tpattern\tmeaning\twhere\texcept_files\n')], 'bin/build_gene_model.py': [('from pathlib import Path\n\n', 'from pathlib import Path\n\nimport panel_labels\n\n'), ('            if "/" in name or name.upper() not in wanted:\n', '            if len(panel_labels.components(name)) > 1 or name.upper() not in wanted:\n')], 'bin/build_panel_t2t.py': [('\n__version__ = "0.1.0"\n', '\nimport panel_labels\n\n__version__ = "0.1.0"\n'), ('SUFFIX = {"LOCUS", "CLUSTER", "ENHANCER", "REGION", "INTERVAL"}\n', ''), ('    up = label.upper().replace("+", "/").replace("_", "/")\n    return {t for t in up.split("/") if t and t not in SUFFIX}\n', '    return set(panel_labels.norm_tokens(label))\n'), ('                         if want in [c.strip().upper()\n                                     for c in r.name.split("/")]]\n', '                         if want in panel_labels.components(r.name)]\n')], 'bin/call_gene_cnv.py': [('    A comma-joined label is a merged aWGS_AL_v2 interval and is read with\n    the shared tokeniser. Any other label keeps the split it has always\n    had, so output on the legacy panels does not move."""\n', '    Read with the shared reader. A comma-joined label, a merged interval,\n    gives its tokens sorted, as it always has; any other label gives them\n    in the order it names them."""\n'), ('    return name.upper().replace("_", "/").split("/")\n', '    return panel_labels.token_list(name)\n')], 'bin/check_code_symbols.py': [('\nExceptions\n', '\nA pattern row may carry two more columns: where ("code": looked for in\nlines of code only, as written; anything else: code and comments) and\nexcept_files (files the pattern does not apply to, comma separated).\nThis is how the rule "a panel label is split only by the shared reader"\nis checked.\n\nExceptions\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('                patterns.append((kind, re.compile(text)))\n', '                where = (row.get("where") or "").strip().lower()\n                skip = frozenset(x.strip() for x in\n                                 (row.get("except_files") or "").split(",")\n                                 if x.strip())\n                patterns.append((kind, re.compile(text), where, skip))\n'), ('            for part in (code, comment):\n                for n in sorted(part):\n                    for kind, prx in patterns:\n                        m = prx.search(part[n])\n                        if m:\n', '            lines = text.split("\\n")\n            for kind, prx, where, skip in patterns:\n                if rel in skip:\n                    continue\n                if where == "code":\n                    if only_labels:\n                        continue\n                    for n in sorted(code):\n                        line = lines[n - 1] if n <= len(lines) else ""\n                        if prx.search(line):\n                            hits.append((rel, n, kind, kind, line.strip()))\n                    continue\n                for part in (code, comment):\n                    for n in sorted(part):\n                        if prx.search(part[n]):\n')], 'bin/filter_al_somatic_candidates.py': [('import sys\n\n', 'import sys\n\nimport panel_labels\n\n'), ('    return raw_name.strip().replace("/", "_").replace("+", "_")\n', '    return panel_labels.flat_label(raw_name)\n'), ("    Each BED col-4 label may be compound ('FCRL5/FCRL4', 'TP53+TNFSF12').\n", "    Each BED col-4 label may be compound: entries joined with '/', '+' or,\n    in a merged interval, ','. The label is read with the shared reader\n    (bin/panel_labels.py), never split here.\n"), ('            # Split compound region names into their component symbols.\n            for component in raw_name.replace("+", "/").split("/"):\n                component = component.strip().upper()\n                if component:\n                    symbol_to_label[component] = label\n', '            for component in panel_labels.components(raw_name):\n                symbol_to_label[component] = label\n')], 'bin/panel_labels.py': [('\ndef split_compound(label) -> List[str]:\n', '\ndef token_list(name) -> List[str]:\n    """The tokens of norm_tokens, in the order the label gives them."""\n    raw = (str(name).strip().upper()\n           .replace("+", "/").replace("_", "/").replace(COMPOUND_SEPARATOR, "/"))\n    out: List[str] = []\n    for t in raw.split("/"):\n        t = t.strip()\n        if t and t not in SUFFIX_TOKENS and t not in out:\n            out.append(t)\n    return out\n\n\ndef components(label) -> List[str]:\n    """The entries a label joins, upper-cased, each left whole.\n\n    A label joins entries with \',\', \'/\' or \'+\'. Unlike norm_tokens, an\n    entry is not split at \'_\' and keeps its suffix, so it is the name a\n    table or an annotation would use for that entry.\n\n        \'GENEA,GENEB\'      -> [\'GENEA\', \'GENEB\']\n        \'GENEA/GENEB\'      -> [\'GENEA\', \'GENEB\']\n        \'GENEA+GENEB\'      -> [\'GENEA\', \'GENEB\']\n        \'GENEA_LOCUS\'      -> [\'GENEA_LOCUS\']\n    """\n    if label is None:\n        return []\n    raw = str(label).upper().replace("+", "/").replace(COMPOUND_SEPARATOR, "/")\n    return [p.strip() for p in raw.split("/") if p.strip()]\n\n\ndef flat_label(label) -> str:\n    """A label as one word for a table cell or a file name: the joiners\n    \'/\' and \'+\' become \'_\'. A comma-joined label keeps its commas."""\n    return str(label).strip().replace("/", "_").replace("+", "_")\n\n\ndef split_compound(label) -> List[str]:\n')], 'tools/apply_review_rows.py': [('                (by default: dictionary, anchors, lesion, exceptions)\n', '                (by default: dictionary, anchors, lesion, exceptions,\n                code_patterns, code_exceptions)\n'), ('    "exceptions": "assets/panel_consistency_exceptions.tsv",\n}\n', '    "exceptions": "assets/panel_consistency_exceptions.tsv",\n    "code_patterns":   "assets/code_scan_patterns.tsv",\n    "code_exceptions": "assets/code_symbol_exceptions.tsv",\n}\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "def components", ".labelreader.bak", EDITS))
