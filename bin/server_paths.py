#!/usr/bin/env python3
"""
server_paths.py

Paths of the machine in the files of a folder that is about to be published:
found, and removed.

A pinned external tool writes absolute paths of its inputs and of its own
outputs into its result files. On a laboratory server such a path names the
work folder and with it the sample. The tool is not edited; the copies the
pipeline publishes are passed through this script, which strikes the folder
part of every such path:

  a path inside the folder itself   becomes the path from that folder
                                    (sample/sample.summary.json)
  any other path                    keeps its last name only (reads.bam)

What counts as a path of the machine is worked out when the script runs and
is written nowhere. The places of the run are the working folder, the home
folder, the folder for temporary files, where every link of the working
folder leads, and each place the step names with --location (the checkout
of a tool, its weights, its environment, a reference). Two kinds of path:

  of the run      an absolute path below the first two folders of one of
                  those places. Nothing else can read like it, so it is
                  found wherever it stands.
  of the machine  any other absolute path whose first folder is the first
                  folder of one of those places. In a page or a script the
                  same letters can be code (a pattern written between two
                  slashes), so such a path is removed from files of data
                  only; in a page or a script it is counted and left.

Two uses:

  --strip   rewrite the files of --folder that hold such a path. Text files
            and gzip-compressed text files are rewritten. Left as they are,
            and named in the table:
              a file of another kind (an archive, a binary table);
              a file whose name matches --never-edit: it is shown to the
              reader as the tool wrote it;
              a page whose wording would change: the text between its tags,
              outside its scripts and styles, and the values of its
              attributes other than links, must be the same before and
              after.
            A file whose name matches --leave-out and that still holds a
            path after all this is taken out of the folder, and the table
            and the printed line say so.
  --check   change nothing; exit 1 when a file of --folder holds such a
            path, naming the file and the number of paths, never the path.
            This is the gate: it runs after --strip, on what is published.

Both write a table (--report): file, kind, paths found, paths removed,
state. The table holds names of files of the folder and counts. --strip
prints one line for the status of the step.

Files of other kinds are searched as bytes; the members of a zip archive
(the arrays of a .npz file among them) are searched unpacked, arrays of
text in their own four-byte form too. A table in Parquet form is searched
as bytes, and through its text columns and its notes where the library that
reads it can be imported.
"""
import argparse
import fnmatch
import gzip
import io
import os
import re
import sys
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path

__version__ = "0.1.0"

COLUMNS = ["file", "kind", "paths_found", "paths_removed", "state"]
# one sign of a path: anything but white space and the marks that end a path in text
SIGN = r"[^\s\"'<>|,;:()\[\]{}\\`]"
SIGN_NO_SLASH = r"[^\s\"'<>|,;:()\[\]{}\\`/]"
# files in which letters between two slashes can be code
PAGE_SUFFIXES = {".html", ".htm", ".xhtml", ".svg"}
SCRIPT_SUFFIXES = {".js", ".mjs", ".r", ".py", ".sh", ".pl", ".rmd", ".ipynb"}
# a pattern of a scripting language written between two slashes, with its flags and one call on it
CODE_SHAPE = re.compile(r"/[^/]+/[dgimsuvy]{0,8}(?:\.[A-Za-z]+)?")


def places(locations):
    """The places the run uses, in the form written and the form resolved."""
    named = [os.getcwd(), str(Path.home()), tempfile.gettempdir(), *locations]
    for one in Path(".").iterdir():
        inner = [one] if one.is_symlink() or not one.is_dir() else [one, *one.iterdir()]
        for entry in inner:
            if entry.is_symlink():
                named.append(os.path.realpath(entry))
    forms = set()
    for place in named:
        for form in (os.path.abspath(place), os.path.realpath(place)):
            if form.startswith("/") and form != "/":
                forms.add(form)
    return sorted(forms)


def expressions(forms):
    """One expression for the path as written and one for the path with
    escaped slashes (as some writers of JSON put it)."""
    roots = sorted({Path(f).parts[1] for f in forms})
    starts = sorted({"/".join(Path(f).parts[1:3]) for f in forms if len(Path(f).parts) >= 3}, key=len, reverse=True)
    made = []
    for slash, sign in (("/", SIGN), (r"\\/", f"(?:{SIGN_NO_SLASH}|\\\\/)")):
        of_run = "|".join(slash + re.escape(s).replace("/", slash) for s in starts) or "(?!)"
        rest = f"(?:{slash}{sign}*)?"
        edge = f"(?={slash}|(?!{SIGN_NO_SLASH}))"
        before = r"(?:(?<=file://)|(?<=[\s\"'=]-[A-Za-z])|(?<![\w./~\\-]))"
        of_machine = f"{before}{slash}(?:{'|'.join(re.escape(r) for r in roots)}){slash}{SIGN_NO_SLASH}{sign}*"
        made.append(re.compile(f"(?P<run>(?:{of_run}){edge}{rest})|(?P<machine>{of_machine})"))
    return made


def shorten(found, inside):
    """The path without its folders: from the folder itself when it lies in
    it, its last name otherwise."""
    path = found.rstrip("/.")
    stops = "." * (len(found) - len(found.rstrip(".")))      # a full stop that ends a sentence stays
    for base in inside:
        if path == base:
            return "." + stops
        if path.startswith(base + "/"):
            return path[len(base) + 1:] + stops
    name = path.rsplit("/", 1)[-1]
    return (name if name else ".") + stops


def strip_text(text, patterns, inside, data_file):
    """The text with its paths shortened; how many were found, how many
    removed. A path of the machine that is not of the run is removed from a
    file of data only, and is not counted where it has the shape of code."""
    found = removed = 0
    for number, pattern in enumerate(patterns):
        escaped = number == 1

        def swap(match):
            nonlocal found, removed
            whole = match.group(0)
            plain = whole.replace("\\/", "/") if escaped else whole
            if match.group("machine") is not None:
                if not data_file and CODE_SHAPE.fullmatch(plain):
                    return whole
                found += 1
                if not data_file:
                    return whole
            else:
                found += 1
            removed += 1
            short = shorten(plain, inside)
            return short.replace("/", "\\/") if escaped else short

        text = pattern.sub(swap, text)
    return text, found, removed


class Wording(HTMLParser):
    """What a reader of a page is shown without its scripts: the text
    between the tags and the values of attributes that are no link."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.words, self.closed = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.closed += 1
        for name, value in attrs:
            if value and name not in ("href", "src") and not name.startswith("data-"):
                self.words.append(value)

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.closed:
            self.closed -= 1

    def handle_data(self, data):
        if not self.closed and data.strip():
            self.words.append(data)


def wording(text):
    reader = Wording()
    reader.feed(text)
    return reader.words


def kind_of(path):
    raw = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".gz":
        try:
            return "gzip text", gzip.decompress(raw).decode("utf-8"), raw
        except (OSError, UnicodeDecodeError, EOFError):
            return "other", None, raw
    if b"\0" in raw[:65536]:
        return "other", None, raw
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return "other", None, raw
    return ("page" if suffix in PAGE_SUFFIXES else "script" if suffix in SCRIPT_SUFFIXES else "text"), text, raw


def count_in_bytes(path, raw, patterns):
    """Paths in a file that is not text: as bytes, in the members of a zip
    archive, and in the text of a Parquet table where it can be read. A
    path of the machine counts here only with two signs of a name after its
    first folder: bytes of numbers can spell a short one by chance."""
    blobs = [raw.decode("latin-1")]
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for name in archive.namelist():
                member = archive.read(name)
                blobs.append(member.decode("latin-1"))
                if name.endswith(".npy") and len(member) <= 64_000_000:
                    blobs.append(member[len(member) % 4:].decode("utf-32-le", errors="ignore"))
    if path.suffix.lower() == ".parquet":
        try:
            import pyarrow.parquet as parquet
            table = parquet.read_table(str(path))
            notes = table.schema.metadata or {}
            blobs += [(key + b"\n" + value).decode("latin-1") for key, value in notes.items()]
            for name in table.column_names:
                column = table.column(name)
                if str(column.type) in ("string", "large_string"):
                    blobs.append("\n".join(v for v in column.to_pylist() if v))
        except ImportError:
            pass
    count = 0
    for blob in blobs:
        for match in patterns[0].finditer(blob):
            if match.group("machine") is None or re.search(r"^/[^/]+/[\w.@+-]{2}", match.group(0)):
                count += 1
    return count


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True, type=Path, help="the folder that is about to be published")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--strip", action="store_true", help="remove the paths from the files that hold one")
    mode.add_argument("--check", action="store_true", help="change nothing; exit 1 when a file holds a path")
    ap.add_argument("--location", action="append", default=[], help="a place the step uses (a tool, its resources)")
    ap.add_argument("--never-edit", action="append", default=[], metavar="PATTERN",
                    help="name pattern of files that are never rewritten (shown as the tool wrote them)")
    ap.add_argument("--leave-out", action="append", default=[], metavar="PATTERN",
                    help="name pattern of files that are taken out of the folder when a path cannot be removed from them")
    ap.add_argument("--report", required=True, type=Path, help="table of what was found in each file")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    if not args.folder.is_dir():
        sys.exit(f"ERROR: {args.folder} is not a folder")
    patterns = expressions(places(args.location))
    inside = sorted({str(args.folder.absolute()), os.path.realpath(args.folder)}, key=len, reverse=True)
    rows, left, gone = [], 0, []
    for path in sorted(p for p in args.folder.rglob("*") if p.is_file() and not p.is_symlink()):
        name = str(path.relative_to(args.folder))
        kind, text, raw = kind_of(path)
        removed = 0
        if text is None:
            found = count_in_bytes(path, raw, patterns)
            state = "no path" if not found else "holds a path: not text, left as it is"
        else:
            new, found, could = strip_text(text, patterns, inside, data_file=kind in ("text", "gzip text"))
            if not found:
                state = "no path"
            elif args.check:
                state = "holds a path"
            elif any(fnmatch.fnmatch(path.name, one) for one in args.never_edit):
                state = "holds a path: never rewritten, left as it is"
            elif kind == "page" and wording(new) != wording(text):
                state = "holds a path: in the wording of the page, left as it is"
            elif not could:
                state = f"holds a path: not of this run, in a {kind}, left as it is"
            else:
                data = new.encode("utf-8")
                if kind == "gzip text":
                    out = io.BytesIO()
                    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as fh:
                        fh.write(data)
                    data = out.getvalue()
                path.write_bytes(data)
                removed = could
                state = "paths removed" if could == found else f"paths removed; {found - could} not of this run, in a {kind}, left"
        if found != removed and args.strip and any(fnmatch.fnmatch(path.name, one) for one in args.leave_out):
            path.unlink()
            gone.append(name)
            state = "left out: " + state.split(": ", 1)[-1].replace(", left as it is", "")
        elif found != removed:
            left += 1
        rows.append([name, kind, str(found), str(removed), state])

    args.report.parent.mkdir(parents=True, exist_ok=True)
    with open(args.report, "w") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for row in rows:
            fh.write("\t".join(row) + "\n")
    changed = sum(1 for r in rows if r[3] != "0")
    held = sum(1 for r in rows if r[2] != "0")
    if args.strip:
        print(f"paths of the server: removed from {changed} of {len(rows)} file(s); "
              f"left out: {', '.join(gone) if gone else 'no file'}; still holding one: {left} file(s)")
    else:
        print(f"paths of the server: found in {held} of {len(rows)} file(s)")
    if left:
        for row in rows:
            if row[2] != row[3] and not row[4].startswith("left out"):
                print(f"  {row[0]}: {int(row[2]) - int(row[3])} path(s) of the machine ({row[4]})", file=sys.stderr)
        if args.check:
            sys.exit(1)


if __name__ == "__main__":
    main()
