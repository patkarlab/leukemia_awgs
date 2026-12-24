#!/usr/bin/env python3
"""
igv_page_parts.py

Opens and rewrites what an IGV page made by igv-reports packs inside itself.

A page holds one session per row of its table (the line that sets
sessionDictionary). A session is a gzip of a JSON text: where the page
opens (locus), its stretch of the reference, and its tracks. The reads of an
alignment track are a BAM file written into the session as a data address.

Two uses.

finish()    for the step that draws a page, right after create_report:

  * the session opens with a given number of bases on each side of its
    site (the rules row igv_open_flank_bp), not on the whole stretch that
    the page holds;
  * the alignment tracks show the soft-clipped bases;
  * the header of every packed alignment loses its program lines (@PG) and
    its comment lines (@CO). igv-reports drops those of the alignment it
    reads, but converts its slice with samtools, which writes a program
    line of its own with the names of two temporary files of the machine;
  * the page learns to open at a place named after # in its address
    (at=chromosome:position), with the same number of bases on each side,
    so that a link from a row of a table opens the page at that row.

The reads themselves are not touched: the alignment records are carried
byte for byte, and only the header text before them is rewritten.

alignment_headers(), texts() and server_paths()   for the check of a report:
what the page holds as text, part by part, and the paths of the machine in
it. The packed reads are not searched as text: their bytes are not text,
and a search of a hundred megabytes of them finds a path by chance.

Standard library only.
"""

from __future__ import annotations

import base64
import json
import os
import re
import struct
import sys
import zlib

__version__ = "0.1.0"

SESSIONS = re.compile(r"^([ \t]*const[ \t]+sessionDictionary[ \t]*=[ \t]*)(\{.*\})[ \t]*$",
                      re.M)
DATA = re.compile(r"data:application[/:][A-Za-z.\-]+;base64,([A-Za-z0-9+/=]*)")
BAM_MAGIC = b"BAM\x01"
DROPPED_LINES = (b"@PG", b"@CO")
OPEN_AT_MARK = "report_open_at_v1"
BODY_END = re.compile(r"</body\s*>", re.I)
LOCUS = re.compile(r"^([^:\s]+):(\d+)(?:-(\d+))?$")
BGZF_BLOCK = 0xff00
BGZF_EOF = bytes.fromhex("1f8b08040000000000ff0600424302001b0003000000000000000000")

OPEN_AT = """<script type="text/javascript">
// %(mark)s: the page opens at the place named after # in its address
// (at=chromosome:position), with %(flank)d bases on each side.
(function () {
    var flank = %(flank)d;
    function place() {
        var found = /(?:^#|&)at=([^:&]+):(\\d+)/.exec(window.location.hash);
        return found ? [decodeURIComponent(found[1]), parseInt(found[2], 10)] : null;
    }
    function go() {
        var at = place();
        if (!at) { return; }
        if (typeof igvBrowser === "undefined" || !igvBrowser) { window.setTimeout(go, 100); return; }
        igvBrowser.search(at[0] + ":" + Math.max(1, at[1] - flank) + "-" + (at[1] + flank));
    }
    window.addEventListener("hashchange", go);
    document.addEventListener("DOMContentLoaded", go);
})();
</script>
"""


class PartsError(Exception):
    pass


def gunzip(blob: bytes) -> bytes:
    """The bytes a gzip of one or more members holds."""
    out, rest = [], blob
    while rest:
        member = zlib.decompressobj(31)
        try:
            out.append(member.decompress(rest))
        except zlib.error as exc:
            raise PartsError(f"not a gzip: {exc}") from None
        if not member.eof:
            raise PartsError("a gzip that ends before its end")
        rest = member.unused_data
    return b"".join(out)


def gzip_text(text: str) -> bytes:
    """One gzip member, written without a time, so that the same text gives
    the same bytes."""
    packer = zlib.compressobj(6, zlib.DEFLATED, 31)
    return packer.compress(text.encode()) + packer.flush()


def bgzf(data: bytes) -> bytes:
    """The bytes as a BGZF file: the blocked gzip a BAM file is written
    in."""
    out = []
    for start in range(0, len(data), BGZF_BLOCK):
        chunk = data[start:start + BGZF_BLOCK]
        packer = zlib.compressobj(6, zlib.DEFLATED, -15)
        body = packer.compress(chunk) + packer.flush()
        size = len(body) + 25
        if size > 0xffff:
            raise PartsError("a block that does not fit a BGZF block")
        out.append(b"\x1f\x8b\x08\x04\x00\x00\x00\x00\x00\xff\x06\x00BC\x02\x00"
                   + struct.pack("<H", size) + body
                   + struct.pack("<II", zlib.crc32(chunk) & 0xffffffff, len(chunk)))
    out.append(BGZF_EOF)
    return b"".join(out)


def from_address(address: str):
    """The bytes of a data address, or None when it is not one."""
    found = DATA.fullmatch(address) if isinstance(address, str) else None
    if not found:
        return None
    try:
        return base64.b64decode(found.group(1))
    except ValueError:
        return None


def to_address(blob: bytes) -> str:
    return "data:application/gzip;base64," + base64.b64encode(blob).decode("ascii")


def bam_header(raw: bytes):
    """(the header text, where the rest of the file begins) of the bytes of
    an unpacked BAM file; None when they are not one."""
    if raw[:4] != BAM_MAGIC or len(raw) < 8:
        return None
    length = struct.unpack("<i", raw[4:8])[0]
    if length < 0 or 8 + length > len(raw):
        raise PartsError("a BAM file whose header is longer than the file")
    return raw[8:8 + length], 8 + length


def without_lines(raw: bytes):
    """(the unpacked BAM file without the program and comment lines of its
    header, the lines dropped)."""
    text, rest = bam_header(raw)
    body = text.rstrip(b"\x00")
    lines = body.split(b"\n")
    kept = [ln for ln in lines if not ln.startswith(DROPPED_LINES)]
    dropped = [ln for ln in lines if ln.startswith(DROPPED_LINES)]
    new = b"\n".join(kept)
    return BAM_MAGIC + struct.pack("<i", len(new)) + new + raw[rest:], dropped


def sessions(text: str):
    """({name: session as read}, the match of the line) of a page; ({}, None)
    for a page without sessions (a list of pages, or a page that says there
    was nothing to draw)."""
    found = SESSIONS.findall(text)
    if not found:
        return {}, None
    if len(found) > 1:
        raise PartsError("the page sets sessionDictionary more than once")
    match = SESSIONS.search(text)
    try:
        packed = json.loads(match.group(2))
    except ValueError as exc:
        raise PartsError(f"sessionDictionary is not read: {exc}") from None
    out = {}
    for name, address in packed.items():
        blob = from_address(address)
        if blob is None:
            raise PartsError(f"session {name} is not a data address")
        try:
            out[name] = json.loads(gunzip(blob).decode())
        except ValueError as exc:
            raise PartsError(f"session {name} is not read: {exc}") from None
    return out, match


def widened(locus: str, flank: int) -> str:
    """The place a session opens at, with `flank` bases on each side of its
    site. A session of two places (two parts joined by a blank) keeps
    both."""
    out = []
    for part in str(locus).split():
        found = LOCUS.match(part)
        if not found:
            raise PartsError(f"a session opens at {locus!r}, which is not "
                             f"chromosome:position or chromosome:first-last")
        first = int(found.group(2))
        last = int(found.group(3) or first)
        out.append(f"{found.group(1)}:{max(1, first - flank)}-{last + flank}")
    return " ".join(out)


def finish(text: str, flank=None, soft_clips=False, strip=False):
    """(the page finished, what was done). `flank`: bases on each side of
    the site a session opens with, and of the place named after #; None
    leaves both as they are."""
    done = {"sessions": 0, "alignments": 0, "lines_dropped": 0, "opened": 0}
    found, match = sessions(text)
    if not found:
        return text, done
    if OPEN_AT_MARK in text:
        raise PartsError("the page was finished before; a page is finished once")
    packed = {}
    for name, session in found.items():
        done["sessions"] += 1
        if flank is not None and session.get("locus"):
            session["locus"] = widened(session["locus"], flank)
            done["opened"] += 1
        for track in session.get("tracks", []):
            if track.get("type") != "alignment":
                continue
            done["alignments"] += 1
            if soft_clips:
                track["showSoftClips"] = True
            blob = from_address(track.get("url")) if strip else None
            if blob is not None:
                raw = gunzip(blob)
                if bam_header(raw) is None:
                    raise PartsError(f"session {name}: an alignment track that "
                                     f"is not a BAM file")
                new, dropped = without_lines(raw)
                done["lines_dropped"] += len(dropped)
                if dropped:
                    track["url"] = to_address(bgzf(new))
        packed[name] = to_address(gzip_text(json.dumps(session)))
    text = text[:match.start(2)] + json.dumps(packed) + text[match.end(2):]
    if flank is not None:
        ends = list(BODY_END.finditer(text))
        if not ends:
            raise PartsError("the page has no end of its body")
        script = OPEN_AT % {"mark": OPEN_AT_MARK, "flank": int(flank)}
        text = text[:ends[-1].start()] + script + text[ends[-1].start():]
    return text, done


def finish_file(path, flank=None, soft_clips=False, strip=False):
    """finish() on a file, in place."""
    with open(path) as handle:
        text = handle.read()
    text, done = finish(text, flank, soft_clips, strip)
    if done["sessions"]:
        with open(path, "w") as handle:
            handle.write(text)
    return done


def alignment_headers(text: str):
    """[(session, track name, header text)] of every alignment packed in a
    page."""
    out = []
    for name, session in sessions(text)[0].items():
        for track in session.get("tracks", []):
            blob = from_address(track.get("url"))
            if blob is None:
                continue
            try:
                header = bam_header(gunzip(blob))
            except PartsError:
                continue
            if header:
                out.append((name, str(track.get("name", "")),
                            header[0].rstrip(b"\x00").decode("utf-8", "replace")))
    return out


def texts(text: str):
    """What a page holds as text, part by part: (what, text). The page
    itself and each session without their data addresses; each packed part
    that is text (the stretch of reference, a table); the header of each
    packed alignment. The packed reads are not among them."""
    yield "the page", DATA.sub("", text)
    for name, session in sessions(text)[0].items():
        parts = []

        def addresses(node):
            if isinstance(node, dict):
                for value in node.values():
                    addresses(value)
            elif isinstance(node, list):
                for value in node:
                    addresses(value)
            elif isinstance(node, str) and DATA.fullmatch(node):
                parts.append(node)

        addresses(session)
        yield f"session {name}", DATA.sub("", json.dumps(session))
        for number, address in enumerate(parts, 1):
            blob = from_address(address)
            if blob is None:
                continue
            try:
                raw = gunzip(blob) if blob[:2] == b"\x1f\x8b" else blob
                header = bam_header(raw)
            except PartsError:
                continue
            if header:
                yield (f"session {name}, alignment header",
                       header[0].rstrip(b"\x00").decode("utf-8", "replace"))
            elif b"\x00" not in raw[:4096]:
                yield (f"session {name}, packed part {number}",
                       raw.decode("utf-8", "replace"))


def machine_roots():
    """The names of the folders at the top of this machine."""
    try:
        return sorted(name for name in os.listdir("/")
                      if os.path.isdir(os.path.join("/", name))
                      and re.match(r"[A-Za-z0-9_.-]+$", name))
    except OSError:
        return []


def server_paths(text: str, roots) -> list:
    """The paths in a text that begin with one of the folders `roots` at the
    top of a machine: /root/name... . A / that follows a letter, a digit or
    one of . @ / - is part of an address or of a longer word, not the
    beginning of a path; after file:// it is one. A path that follows a
    colon is found: the tags of a header are written TAG:value."""
    names = sorted({r for r in roots if r}, key=lambda r: (-len(r), r))
    if not names:
        return []
    pattern = re.compile(r"(?:(?<=file://)|(?<![A-Za-z0-9_.@/\\-]))/(?:"
                         + "|".join(map(re.escape, names))
                         + r")/[A-Za-z0-9_.@+-][A-Za-z0-9_.@+/-]*")
    return sorted(set(pattern.findall(text.replace("\\/", "/"))))


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages", nargs="+", help="pages to read")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    roots = machine_roots()
    bad = 0
    for path in args.pages:
        with open(path) as handle:
            text = handle.read()
        try:
            headers = alignment_headers(text)
            paths = sorted({p for _what, part in texts(text)
                            for p in server_paths(part, roots)})
        except PartsError as exc:
            sys.stderr.write(f"igv_page_parts: {path}: {exc}\n")
            return 1
        kinds = {}
        for _session, _name, header in headers:
            for line in header.split("\n"):
                if line:
                    kinds[line[:3]] = kinds.get(line[:3], 0) + 1
        bad += bool(paths) or any(k in kinds for k in ("@PG", "@CO"))
        print(f"{path}\talignments {len(headers)}\theader lines "
              + (", ".join(f"{k} {n}" for k, n in sorted(kinds.items())) or "none")
              + f"\tpaths of this machine {len(paths)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
