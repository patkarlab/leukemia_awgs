#!/usr/bin/env python3
"""
test_igv_page_parts.py

Tests bin/igv_page_parts.py, which opens and rewrites what an IGV page made
by igv-reports packs inside itself.

The page, the reference and the reads are made up here: a page of the shape
igv-reports writes, with one session that holds a stretch of a made-up
reference and a BAM file of made-up reads whose header carries a program
line with the names of two files of a machine. No patient data.

Reading a page
--------------
  1. sessions()                          the sessions of a page; none for a
                                         page without them
  2. alignment_headers()                 the header of each packed alignment
Finishing a page
----------------
  3. the place a session opens at        the given bases on each side of its
                                         site; never before base 1; a session
                                         of two places keeps both
  4. soft-clipped bases                  shown on alignment tracks, and on no
                                         other track
  5. the header of the packed reads      no program line, no comment line;
                                         the other lines as they were
  6. the reads                           the same records, read back by pysam
  7. the place named after #             the script is in the page once,
                                         before the end of its body, with
                                         the bases on each side
  8. what is left alone                  without a flank: where it opens and
                                         no script; without strip: the header
  9. a page is finished once             a second time is refused
 10. a page without sessions             carried as it is
The blocked gzip
----------------
 11. bgzf()                              blocks a BAM reader accepts, the end
                                         block, the bytes back
The search for a path of the machine
------------------------------------
 12. texts() and server_paths()          the path in the header before, none
                                         after; a path in the page; not an
                                         address, not a word; the packed
                                         reads are not searched
What is refused
---------------
 13. two session lines; a session that is not a data address; an alignment
     track that is not a BAM file; a place that is not read
The command
-----------
 14. igv_page_parts.py PAGE              exit 1 with a program line or a
                                         path, exit 0 after finishing

Usage
-----
    python3 tests/test_igv_page_parts.py
Exit status 0 when every check passes, 1 otherwise. Needs pysam (the awgs_sv
environment); without it the test fails and says so.
"""

from __future__ import annotations

import base64
import gzip
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"
sys.path.insert(0, str(BIN))
import igv_page_parts as parts  # noqa: E402

PASSES = 0
FAILURES = []
MADE_UP_PATH = "/made_up_root/work/tmpabcdefgh.sam"
ROOTS = ["made_up_root", "elsewhere"]


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


def address(blob: bytes) -> str:
    return "data:application/gzip;base64," + base64.b64encode(blob).decode("ascii")


def make_bam(folder, pysam):
    """A BAM file of made-up reads on a made-up contig, with a header that
    holds a program line and a comment line. Returns (its bytes, the reads
    as text)."""
    rng = random.Random(7)
    header = pysam.AlignmentHeader.from_dict({
        "HD": {"VN": "1.6", "SO": "coordinate"},
        "SQ": [{"SN": "ctgA", "LN": 5000}],
        "RG": [{"ID": "made_up_group", "SM": "MADE_UP"}],
        "PG": [{"ID": "samtools", "PN": "samtools", "VN": "0.0",
                "CL": f"samtools view -b -o /made_up_root/work/tmpzyxwvuts {MADE_UP_PATH}"}],
        "CO": ["made up: a comment line of a tool"]})
    path = folder / "made_up.bam"
    with pysam.AlignmentFile(str(path), "wb", header=header) as out:
        for number in range(40):
            read = pysam.AlignedSegment(header)
            bases = "".join(rng.choice("ACGT") for _ in range(120))
            read.query_name = f"read{number:03d}"
            read.query_sequence = bases
            read.flag = 0
            read.reference_id = 0
            read.reference_start = 900 + 5 * number
            read.mapping_quality = 60
            read.cigarstring = "20S80M20S" if number % 4 == 0 else "120M"
            read.query_qualities = pysam.qualitystring_to_array("I" * len(bases))
            read.set_tag("RG", "made_up_group")
            out.write(read)
    with pysam.AlignmentFile(str(path)) as bam:
        records = [r.to_string() for r in bam]
    return path.read_bytes(), records


def make_page(bam_bytes, locus="ctgA:1001-1200", extra_tracks=()):
    session = {
        "locus": locus,
        "reference": {"fastaURL": address(gzip.compress(b">ctgA:1-5000 @len=5000\nACGT\n"))},
        "tracks": [{"name": "made_up.bam", "type": "alignment", "format": "bam",
                    "url": address(bam_bytes), "height": 500, "order": 1},
                   {"name": "made_up.bed", "type": "annotation", "format": "bed",
                    "url": address(gzip.compress(b"ctgA\t1000\t1200\tsite\n")), "order": 2},
                   *extra_tracks]}
    packed = {"0": address(gzip.compress(json.dumps(session).encode()))}
    return ("<html>\n<head>\n<title>made up</title>\n"
            "    <script src=\"https://cdn.jsdelivr.net/npm/igv@0.0.0/dist/igv.min.js\"></script>\n"
            "</head>\n<body>\n<div id=\"igvDiv\"></div>\n<script type=\"text/javascript\">\n"
            "    const tableJson = {\"headers\": [\"CHROM\"], \"rows\": [[\"ctgA\"]]}\n"
            f"    const sessionDictionary = {json.dumps(packed)}\n"
            "    let igvBrowser\n"
            "    function initIGV() {\n"
            "        const options =\n            {\n                sessionURL: sessionDictionary[\"0\"]\n            }\n"
            "        igv.createBrowser(document.getElementById(\"igvDiv\"), options)\n"
            "            .then(function (b) { igvBrowser = b })\n    }\n"
            "</script>\n</body>\n</html>\n")


def records_of(text, pysam, folder):
    out = []
    for name, session in parts.sessions(text)[0].items():
        for track in session["tracks"]:
            if track["type"] != "alignment":
                continue
            path = folder / f"read_back_{len(out)}.bam"
            path.write_bytes(parts.from_address(track["url"]))
            with pysam.AlignmentFile(str(path), check_sq=False) as bam:
                out.append(([r.to_string() for r in bam], str(bam.header)))
    return out


def main():
    try:
        import pysam
    except ImportError as exc:
        check("pysam can be imported (run this test in the awgs_sv environment)", False, str(exc))
        print(f"\n{PASSES} passed, {len(FAILURES)} failed")
        return 1

    with tempfile.TemporaryDirectory(prefix="igv_page_parts_") as tmp:
        tmp = Path(tmp)
        bam_bytes, records = make_bam(tmp, pysam)
        page = make_page(bam_bytes)

        print("reading a page")
        found, match = parts.sessions(page)
        check("1 the sessions of a page", list(found) == ["0"] and match is not None
              and found["0"]["locus"] == "ctgA:1001-1200" and len(found["0"]["tracks"]) == 2)
        check("1 a page without sessions has none",
              parts.sessions("<html><body>nothing to draw</body></html>") == ({}, None))
        headers = parts.alignment_headers(page)
        kinds = [line[:3] for line in headers[0][2].split("\n") if line] if headers else []
        check("2 the header of the packed alignment, by session and track",
              len(headers) == 1 and headers[0][:2] == ("0", "made_up.bam")
              and kinds == ["@HD", "@SQ", "@RG", "@PG", "@CO"], str(kinds))

        print("finishing a page")
        done_text, done = parts.finish(page, flank=150, soft_clips=True, strip=True)
        after, _match = parts.sessions(done_text)
        check("3 the session opens with the bases on each side of its site",
              after["0"]["locus"] == "ctgA:851-1350", after["0"]["locus"])
        check("3 never before base 1",
              parts.widened("ctgA:100-120", 500) == "ctgA:1-620"
              and parts.widened("ctgA:40", 10) == "ctgA:30-50")
        check("3 a session of two places keeps both",
              parts.widened("ctgA:1000-1100 ctgB:5000", 200) == "ctgA:800-1300 ctgB:4800-5200")
        shown = {t["name"]: t.get("showSoftClips") for t in after["0"]["tracks"]}
        check("4 soft-clipped bases are shown on the alignment track, and on no other",
              shown == {"made_up.bam": True, "made_up.bed": None}, str(shown))
        headers = parts.alignment_headers(done_text)
        lines = [line for line in headers[0][2].split("\n") if line] if headers else []
        check("5 the header has no program line and no comment line",
              [line[:3] for line in lines] == ["@HD", "@SQ", "@RG"], str(lines))
        check("5 the other lines are as they were",
              lines == ["@HD\tVN:1.6\tSO:coordinate", "@SQ\tSN:ctgA\tLN:5000",
                        "@RG\tID:made_up_group\tSM:MADE_UP"], str(lines))
        check("5 it says what it did",
              done == {"sessions": 1, "alignments": 1, "lines_dropped": 2, "opened": 1}, str(done))
        back = records_of(done_text, pysam, tmp)
        check("6 the reads are the same records, read back by pysam",
              len(back) == 1 and back[0][0] == records and len(records) == 40)
        check("6 and pysam reads the header without the two lines",
              bool(back) and "@PG" not in back[0][1] and "@CO" not in back[0][1]
              and "@RG\tID:made_up_group" in back[0][1])
        other = [t for t in after["0"]["tracks"] if t["type"] != "alignment"]
        before = [t for t in found["0"]["tracks"] if t["type"] != "alignment"]
        check("6 a track that is not an alignment is carried as it was, and so is the reference",
              other == before and after["0"]["reference"] == found["0"]["reference"])
        script_at = done_text.find(parts.OPEN_AT_MARK)
        check("7 the script for the place named after # is in the page once, before the end "
              "of its body", done_text.count(parts.OPEN_AT_MARK) == 1
              and 0 < script_at < done_text.rfind("</body>")
              and done_text.count("</body>") == 1)
        check("7 with the bases on each side, and it reads at=chromosome:position",
              "var flank = 150;" in done_text and "at=([^:&]+):(\\d+)" in done_text
              and "igvBrowser.search(" in done_text and "hashchange" in done_text)
        check("7 the rest of the page is as it was",
              done_text.startswith(page[:page.find("const sessionDictionary")])
              and "let igvBrowser" in done_text and "sessionURL: sessionDictionary[\"0\"]" in done_text)

        only_strip, done = parts.finish(page, flank=None, soft_clips=False, strip=True)
        left, _match = parts.sessions(only_strip)
        check("8 without a flank: it opens where it did, and no script is added",
              left["0"]["locus"] == "ctgA:1001-1200" and parts.OPEN_AT_MARK not in only_strip
              and done["opened"] == 0 and done["lines_dropped"] == 2)
        check("8 without soft clips asked for: the track does not show them",
              all("showSoftClips" not in t for t in left["0"]["tracks"]))
        only_open, done = parts.finish(page, flank=150, soft_clips=False, strip=False)
        check("8 without strip: the header is as it was",
              [line[:3] for line in parts.alignment_headers(only_open)[0][2].split("\n") if line]
              == ["@HD", "@SQ", "@RG", "@PG", "@CO"] and done["lines_dropped"] == 0)
        try:
            parts.finish(done_text, flank=150, soft_clips=True, strip=True)
            again = "not refused"
        except parts.PartsError as exc:
            again = str(exc)
        check("9 a page is finished once: a second time is refused", "finished before" in again, again)
        plain = "<html><body><p>nothing to draw</p></body></html>"
        check("10 a page without sessions is carried as it is",
              parts.finish(plain, flank=150, soft_clips=True, strip=True)
              == (plain, {"sessions": 0, "alignments": 0, "lines_dropped": 0, "opened": 0}))
        target = tmp / "page.html"
        target.write_text(page)
        done = parts.finish_file(target, flank=150, soft_clips=True, strip=True)
        check("10 finish_file writes the page in place", target.read_text() == done_text
              and done["lines_dropped"] == 2)

        print("the blocked gzip")
        rng = random.Random(11)
        big = bytes(rng.randrange(256) for _ in range(200000))
        blocked = parts.bgzf(big)
        sizes, at = [], 0
        while at < len(blocked):
            size = int.from_bytes(blocked[at + 16:at + 18], "little") + 1
            sizes.append(size)
            ok_head = blocked[at:at + 4] == b"\x1f\x8b\x08\x04" and blocked[at + 12:at + 14] == b"BC"
            if not ok_head:
                sizes = []
                break
            at += size
        check("11 every block has the head of a BGZF block and its own length, none above 64 KiB",
              len(sizes) == 5 and at == len(blocked) and max(sizes) <= 65536, str(sizes))
        check("11 it ends with the end block, and the bytes come back",
              blocked.endswith(parts.BGZF_EOF) and parts.gunzip(blocked) == big
              and parts.gunzip(parts.bgzf(b"")) == b"")

        print("the search for a path of the machine")
        found_before = sorted({p for _what, text in parts.texts(page)
                               for p in parts.server_paths(text, ROOTS)})
        check("12 the paths of the header are found before",
              found_before == ["/made_up_root/work/tmpabcdefgh.sam", "/made_up_root/work/tmpzyxwvuts"],
              str(found_before))
        found_after = sorted({p for _what, text in parts.texts(done_text)
                              for p in parts.server_paths(text, ROOTS)})
        check("12 and none after", found_after == [], str(found_after))
        check("12 a path in the page itself is found, also written with escaped strokes",
              parts.server_paths("<p>made at /elsewhere/run_1/out</p>", ROOTS) == ["/elsewhere/run_1/out"]
              and parts.server_paths('{"file": "\\/elsewhere\\/run_1"}', ROOTS) == ["/elsewhere/run_1"])
        check("12 an address, a kind of file and a longer word are not paths",
              parts.server_paths("cdn.host.net/elsewhere/npm text/elsewhere/x "
                                 "scheme://elsewhere/b scheme://host/elsewhere/b "
                                 "word/elsewhere/c </elsewhere> /elsewhere /elsewhere/", ROOTS) == [])
        check("12 a path that follows the tag of a header line, or file://, is found",
              parts.server_paths("@SQ\tSN:ctgA\tLN:9\tUR:/elsewhere/ref/genome.fa", ROOTS)
              == ["/elsewhere/ref/genome.fa"]
              and parts.server_paths("UR:file:///elsewhere/ref/genome.fa", ROOTS)
              == ["/elsewhere/ref/genome.fa"])
        check("12 a folder that is not one of the roots is not found, and no roots finds nothing",
              parts.server_paths("/another/place/file", ROOTS) == []
              and parts.server_paths("/elsewhere/run_1", []) == [])
        whats = [what for what, _text in parts.texts(page)]
        check("12 the parts searched: the page, the session, the reference, the header; "
              "not the packed reads",
              whats == ["the page", "session 0", "session 0, packed part 1",
                        "session 0, alignment header", "session 0, packed part 3"]
              and all("read000" not in text for _what, text in parts.texts(page))
              and b"read000" in parts.gunzip(bam_bytes), str(whats))
        check("12 the page without its data addresses is small",
              len(next(parts.texts(page))[1]) < 1500)
        roots = parts.machine_roots()
        check("12 the folders at the top of this machine are names, the temporary one among them "
              "where it is one", all("/" not in r for r in roots)
              and (not Path("/tmp").is_dir() or "tmp" in roots), str(roots[:8]))

        print("what is refused")

        def refused(text, **how):
            try:
                parts.finish(text, flank=100, soft_clips=True, strip=True, **how)
            except parts.PartsError as exc:
                return str(exc)
            return "not refused"

        line = page[page.find("    const sessionDictionary"):].split("\n", 1)[0] + "\n"
        check("13 two session lines", "more than once" in refused(page.replace(line, line + line)))
        check("13 a session that is not a data address",
              "not a data address" in refused(page.replace(line, '    const sessionDictionary = {"0": "session.json"}\n')))
        not_bam = make_page(gzip.compress(b"not a BAM file"))
        check("13 an alignment track that is not a BAM file",
              "not a BAM file" in refused(not_bam), refused(not_bam))
        check("13 a place that is not read",
              "which is not chromosome:position" in refused(make_page(bam_bytes, locus="all")))

        print("the command")
        raw = tmp / "raw.html"
        raw.write_text(page)
        run = subprocess.run([sys.executable, str(BIN / "igv_page_parts.py"), str(raw)],
                             capture_output=True, text=True)
        check("14 a page with a program line: exit 1, and the lines are counted",
              run.returncode == 1 and "@PG 1" in run.stdout and "alignments 1" in run.stdout,
              run.stdout + run.stderr)
        run = subprocess.run([sys.executable, str(BIN / "igv_page_parts.py"), str(target)],
                             capture_output=True, text=True)
        check("14 the finished page: exit 0",
              run.returncode == 0 and "@PG" not in run.stdout
              and "header lines @HD 1, @RG 1, @SQ 1" in run.stdout, run.stdout + run.stderr)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for failure in FAILURES:
        print(f"  failed: {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
