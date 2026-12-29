#!/usr/bin/env python3
"""
addon_status.py

One-row status table of an optional add-on step that calls a pinned external
tool. The row says whether the add-on assessed the sample and, when it did
not, why. Of the tool's result it carries only what the report of a case
shows of every add-on side by side: the call, its level, its score and a
short list of further values, each copied from the tool's summary as the
tool wrote it. Everything else stays in the tool's own files, named in the
row.

  status   the text of the input gate when the gate did not pass
           ("not assessed: ..."), otherwise
           "not assessed: <the tool's own message>" when the tool's summary
           says its quality check failed, otherwise "assessed".

  tool_options   what the step asked of the tool beyond its defaults, in the
           step's own words (--tool-options): an option that switches a part
           of the tool off, a result of another step handed to it. "none"
           when the step asked nothing.

  class_call, call_level, call_score
           the tool's call, the level it is made at and its score, copied
           from the summary by the dotted paths the step names (--call-field,
           --level-field, --score-field). A path may be several paths joined
           by |: the first that holds a value is taken. Where the score to
           show depends on the level, --score-by-level LEVEL=PATH names the
           path for that level. "not assessed" when the tool did not run or
           its quality check failed, "not stated" when the step names no
           path or the summary holds no value there.

  tool_facts   further values of the summary, as "label: value" joined by
           "; " (--fact LABEL=PATH, in the order given). "none" when the
           step names none, "not assessed" when the tool did not run.

The tool's summary is a JSON file; which of its fields hold the verdict of
its quality check and the message is given on the command line as dotted
paths (for example qc.gate.passed), so nothing about a tool is written in
this script. The version is given as a value (--tool-version) or as a dotted
path of the summary (--version-field).

No cell is empty: a value that is not there reads ".".
"""
import argparse
import json
import sys
from pathlib import Path

__version__ = "0.3.0"

COLUMNS = ["sample", "addon", "status", "input_gate", "reads_examined", "reads_with_modified_bases",
           "modifications", "tool_quality_check", "tool_message", "class_call", "call_level", "call_score",
           "tool_facts", "tool_version", "tool_state", "resources_state", "tool_options", "tool_summary",
           "use_note"]

NOT_ASSESSED = "not assessed"
NOT_STATED = "not stated"


def dotted(obj, path):
    for key in path.split("."):
        if not isinstance(obj, dict) or key not in obj:
            return None
        obj = obj[key]
    return obj


def clean(value):
    text = " ".join(str(value).split()) if value is not None else ""
    return text if text else "."


def stated(summary, paths):
    """The first value the summary holds at one of the dotted paths joined
    by |, as text; NOT_STATED when none holds one. true and false read yes
    and no."""
    for path in (paths or "").split("|"):
        value = dotted(summary, path.strip()) if path.strip() else None
        if isinstance(value, bool):
            return "yes" if value else "no"
        if isinstance(value, (dict, list)):
            continue
        if value is not None and clean(value) != ".":
            return clean(value)
    return NOT_STATED


def pairs(items, what):
    """[(name, path)] of NAME=PATH arguments; a malformed one stops."""
    found = []
    for item in items:
        name, equals, path = item.partition("=")
        if not equals or not name.strip() or not path.strip():
            sys.exit(f"addon_status: {what} is NAME=PATH, not {item!r}")
        found.append((name.strip(), path.strip()))
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--addon", required=True, help="name of the add-on as the pipeline calls it")
    ap.add_argument("--gate", required=True, type=Path, help="table of the input gate (one row)")
    ap.add_argument("--summary", type=Path, help="the tool's summary JSON (absent when the tool was not run)")
    ap.add_argument("--passed-field", help="dotted path of the tool's own quality verdict (true or false)")
    ap.add_argument("--message-field", help="dotted path of the tool's message for that verdict")
    ap.add_argument("--version-field", help="dotted path of the tool's version in its summary")
    ap.add_argument("--call-field", help="dotted path of the tool's call (several joined by |: the first with a value)")
    ap.add_argument("--level-field", help="dotted path of the level the call is made at")
    ap.add_argument("--score-field", help="dotted path of the score of the call")
    ap.add_argument("--score-by-level", action="append", default=[], metavar="LEVEL=PATH",
                    help="the path of the score when the level reads LEVEL (repeatable); otherwise --score-field")
    ap.add_argument("--fact", action="append", default=[], metavar="LABEL=PATH",
                    help="a further value of the summary for the column tool_facts (repeatable)")
    ap.add_argument("--tool-version", help="the tool's version, when its summary does not hold it")
    ap.add_argument("--tool-state", default=".", help="result of the pin check of the tool")
    ap.add_argument("--resources-state", default=".", help="result of the checksum check of its resources")
    ap.add_argument("--tool-options", default="none",
                    help="what the step asked of the tool beyond its defaults (default: none)")
    ap.add_argument("--use-note", required=True, help="statement of use written on the row")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    lines = [ln.rstrip("\n").split("\t") for ln in open(args.gate) if ln.strip() and not ln.startswith("#")]
    if len(lines) != 2:
        sys.exit(f"addon_status: {args.gate}: one header line and one row are expected")
    gate = dict(zip(lines[0], lines[1]))
    for col in ("status", "reads_examined", "reads_with_modified_bases", "modifications"):
        if col not in gate:
            sys.exit(f"addon_status: {args.gate}: no column {col}")

    quality = message = summary_name = "."
    call = level = score = facts = NOT_ASSESSED
    by_level = dict(pairs(args.score_by_level, "--score-by-level"))
    fact_paths = pairs(args.fact, "--fact")
    version = clean(args.tool_version)
    status = gate["status"]
    if not status.startswith("not assessed"):
        if args.summary is None:
            sys.exit("addon_status: the input gate passed but no summary of the tool was given")
        try:
            summary = json.loads(args.summary.read_text())
        except (OSError, ValueError) as exc:
            sys.exit(f"addon_status: {args.summary} cannot be read: {exc}")
        summary_name = args.summary.name
        if args.version_field:
            version = clean(dotted(summary, args.version_field))
        if args.message_field:
            message = clean(dotted(summary, args.message_field))
        if args.passed_field:
            verdict = dotted(summary, args.passed_field)
            if not isinstance(verdict, bool):
                sys.exit(f"addon_status: {args.summary.name}: {args.passed_field} is not true or false")
            quality = "passed" if verdict else "failed"
            if not verdict:
                status = "not assessed: " + (message if message != "." else "the tool's quality check failed")
            else:
                status = "assessed"
        if status == "assessed":
            call = stated(summary, args.call_field)
            level = stated(summary, args.level_field)
            score = stated(summary, by_level.get(level, args.score_field))
            facts = "; ".join(f"{label}: {stated(summary, path)}" for label, path in fact_paths) or "none"
    elif args.summary is not None:
        sys.exit("addon_status: the input gate did not pass, so no summary of the tool is expected")

    row = {
        "sample": args.sample, "addon": args.addon, "status": status, "input_gate": gate["status"],
        "reads_examined": gate["reads_examined"], "reads_with_modified_bases": gate["reads_with_modified_bases"],
        "modifications": gate["modifications"], "tool_quality_check": quality, "tool_message": message,
        "class_call": call, "call_level": level, "call_score": score, "tool_facts": facts,
        "tool_version": version, "tool_state": clean(args.tool_state),
        "resources_state": clean(args.resources_state),
        "tool_options": clean(args.tool_options) if clean(args.tool_options) != "." else "none",
        "tool_summary": summary_name,
        "use_note": clean(args.use_note),
    }
    with open(args.out, "w") as out:
        out.write("\t".join(COLUMNS) + "\n")
        out.write("\t".join(clean(row[c]) for c in COLUMNS) + "\n")
    sys.stderr.write(f"addon_status: {args.addon}: {status}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
