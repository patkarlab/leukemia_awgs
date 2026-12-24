#!/usr/bin/env python3
"""
igv_pages.py

Puts the IGV pages of a case into its report folder so that they open
without a network.

A page made by igv-reports holds its reads and its stretch of the reference
inside itself, but loads the viewer (igv.js) from an internet address. The
report carries one copy of the viewer per case, under igv/viewer/, and each
page is rewritten to load that copy by a path relative to the page. A report
folder that is moved or zipped therefore still opens.

The copy of the viewer is the one file kept in the repository
(assets/vendor/), with its version, licence and checksum in VENDORED.tsv.
A page that asks for another version than the one carried stops the
builder: the page and the viewer were made for each other.

The viewer, when it starts, asks a host for a list of genomes unless the
page tells it not to (loadDefaultGenomes); the pages name their own stretch
of reference and need no such list. The rewritten page tells it not to, so
that opening a page contacts no host, and opens without the wait for an
answer that does not come on a machine without a network.

Any other internet address left in a page (igv-reports writes two, in
comments of its own script) loses its scheme, so that the page holds no
address a browser could load; each one is recorded in the manifest of the
report.
"""

from __future__ import annotations

import csv
import hashlib
import re
import shutil
from pathlib import Path

VIEWER_FOLDER = "igv/viewer"
VENDORED = "VENDORED.tsv"
VIEWER_TAG = re.compile(
    r'<script\s+src="https://cdn\.jsdelivr\.net/npm/igv@([0-9][0-9A-Za-z.\-]*)/dist/(igv(?:\.min)?\.js)"\s*>')
ADDRESS = re.compile(r"https?://[^\s\"'<>)]*")
OPTIONS = re.compile(r"(const\s+options\s*=\s*\{)")
NO_GENOME_LIST = ("\n                loadDefaultGenomes: false,  "
                  "// the report asks no host for a list of genomes")


class PagesError(Exception):
    pass


def vendored(vendor: Path) -> dict:
    """{name: row} of VENDORED.tsv; each file is checked against its
    checksum."""
    path = vendor / VENDORED
    if not path.is_file():
        raise PagesError(f"no {VENDORED} in {vendor}")
    with open(path, newline="") as fh:
        rows = list(csv.DictReader((ln for ln in fh if not ln.startswith("#")),
                                   delimiter="\t"))
    out = {}
    for row in rows:
        target = vendor / row["file"]
        if not target.is_file():
            raise PagesError(f"{VENDORED} lists {row['file']}, which is not there")
        found = hashlib.sha256(target.read_bytes()).hexdigest()
        if found != row["sha256"]:
            raise PagesError(f"{row['file']} is not the file {VENDORED} records "
                             f"(sha256 {found[:12]}..., recorded "
                             f"{row['sha256'][:12]}...)")
        out[row["name"]] = row
    return out


def copy_viewer(vendor: Path, report: Path, rows=None) -> dict:
    """Copies the viewer and its licence into the report, once, and returns
    its row of VENDORED.tsv."""
    rows = vendored(vendor) if rows is None else rows
    if "igv.js" not in rows:
        raise PagesError(f"{VENDORED} records no igv.js")
    out = report / VIEWER_FOLDER
    out.mkdir(parents=True, exist_ok=True)
    viewer = rows["igv.js"]
    shutil.copyfile(vendor / viewer["file"], out / Path(viewer["file"]).name)
    licence = rows.get("igv.js licence")
    if licence:
        shutil.copyfile(vendor / licence["file"], out / Path(licence["file"]).name)
    return viewer


def rewrite(text: str, viewer: dict, depth: int):
    """(the page with the viewer loaded from the report, the other addresses
    that lost their scheme). `depth` is how many folders the page lies under
    the report folder."""
    found = VIEWER_TAG.findall(text)
    if len(found) > 1:
        raise PagesError(f"the page loads the viewer {len(found)} times from "
                         f"the address igv-reports writes; expected once")
    if found:
        version, name = found[0]
        if version != viewer["version"] or name != Path(viewer["file"]).name:
            raise PagesError(f"the page asks for {name} {version}; the report "
                             f"carries {Path(viewer['file']).name} "
                             f"{viewer['version']}")
        local = "../" * depth + VIEWER_FOLDER + "/" + name
        text = VIEWER_TAG.sub(f'<script src="{local}">', text)
        if len(OPTIONS.findall(text)) != 1:
            raise PagesError("the page does not set the options of the viewer "
                             "the way igv-reports writes them (const options "
                             "= {); it cannot be told to ask no host for a "
                             "list of genomes")
        text = OPTIONS.sub(lambda m: m.group(1) + NO_GENOME_LIST, text)
    # A page without the viewer (the list of the pages, or the page that
    # says there was nothing to draw) is carried as it is.
    dropped = sorted(set(ADDRESS.findall(text)))
    text = re.sub(r"https?://", "", text)
    return text, dropped


def copy_pages(pages, report: Path, folder: str, viewer: dict) -> dict:
    """Copies pages into report/folder, rewritten. Returns {page name:
    [addresses dropped]}. Two pages of one name stop the builder."""
    out = report / folder
    out.mkdir(parents=True, exist_ok=True)
    depth = len(Path(folder).parts)
    done = {}
    for page in sorted(pages, key=lambda p: p.name):
        if page.name in done:
            raise PagesError(f"two pages named {page.name} for {folder}")
        try:
            text, dropped = rewrite(page.read_text(), viewer, depth)
        except PagesError as exc:
            raise PagesError(f"{page.name}: {exc}") from exc
        (out / page.name).write_text(text)
        done[page.name] = dropped
    return done
