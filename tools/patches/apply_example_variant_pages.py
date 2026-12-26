#!/usr/bin/env python3
"""
apply_example_variant_pages.py

The constructed example draws the IGV pages of the rows of its clinical
table of small variants, by the script the pipeline runs for them
(bin/igv_table_pages.py, step IGV_VARIANT_PAGES).

The made-up variants lie on the made-up genome of the copy number part,
where the made-up reads of the junctions are not. The example therefore
makes up a reference and reads of their own for these pages: a stretch of
bases around each row of the clinical table and nothing else, and reads
that carry the row's change in about the share its counts state. Neither
is kept; the pages are.

Pages are drawn for the first rows of the starting view only
(VARIANT_PAGE_ROWS), so that the example holds both a row with a page and
a row that says it has none and gives its position.
"""

import sys

import patchlib

EDITS = {
    'tools/make_report_example.py': [
        (
            'def made_up_description(chrom, change):\n',
            '# The pages of the small variants. They are drawn for this many rows of the\n'
            '# clinical table, so that the example holds both a row with a page and a\n'
            '# row that says it has none; a run draws them up to params.igv_max_events.\n'
            '# A page holds half of the flanking on each side of its window, as\n'
            '# params.igv_variant_flanking says in a run, and opens by the rules row of\n'
            '# these pages.\n'
            'VARIANT_PAGE_ROWS = 10\n'
            'VARIANT_PAGE_FLANKING = 400\n'
            'VARIANT_PAGE_RULE = "igv_variant_open_flank_bp"\n'
            'VARIANT_PAGE_SEED = 20261226\n'
            'VARIANT_PAGE_REACH = 1500        # made-up bases on each side of a row\n'
            'VARIANT_PAGE_READS = 12          # made-up reads over a row\n'
            'VARIANT_PAGE_LINE = 100_000      # bases in a line of the made-up reference\n'
            '\n'
            '\n'
            'def make_variant_pages(work, tools, python):\n'
            '    """The pages of the rows of the clinical table of small variants, by\n'
            '    the script the pipeline runs for them. The rows lie on the made-up\n'
            '    genome of the copy number part, where the made-up reads of the\n'
            '    junctions are not. A reference and reads of their own are made up\n'
            '    here: a stretch of bases around each row and N elsewhere, and reads\n'
            '    over each row that carry its change in about the share its counts\n'
            '    state. Neither is kept. Returns the number of pages."""\n'
            '    published = work / "published"\n'
            '    table = published / "hg38" / "calls" / "small_variants" / CASE / f"{CASE}.small_variants.pass.tsv"\n'
            '    with open(table) as fh:\n'
            '        lines = [line.rstrip("\\n").split("\\t") for line in fh if not line.startswith("#")]\n'
            '    rows = [dict(zip(lines[0], cells)) for cells in lines[1:]]\n'
            '    rng = random.Random(VARIANT_PAGE_SEED)\n'
            '    folder = work / "reads" / "variant_pages"\n'
            '    folder.mkdir(parents=True)\n'
            '    bases = set("ACGT")\n'
            '\n'
            '    def number(cell, otherwise):\n'
            '        return int(cell) if cell.isdigit() else otherwise\n'
            '\n'
            '    by_contig = {}\n'
            '    for row in rows:\n'
            '        by_contig.setdefault(row["Chr"], []).append(row)\n'
            '    contigs = sorted(by_contig, key=lambda name: (len(name), name))\n'
            '    lengths = {name: max(int(r["End"]) for r in by_contig[name]) + 2 * VARIANT_PAGE_REACH\n'
            '               for name in contigs}\n'
            '    fasta = folder / "constructed_variant_reference.fa"\n'
            '    sam = folder / "constructed_variant_reads.sam"\n'
            '    count = 0\n'
            '    with open(fasta, "wb") as ref, open(sam, "w") as out:\n'
            '        out.write("@HD\\tVN:1.6\\tSO:unsorted\\n")\n'
            '        for name in contigs:\n'
            '            out.write(f"@SQ\\tSN:{name}\\tLN:{lengths[name]}\\n")\n'
            '        for name in contigs:\n'
            '            sequence = bytearray(b"N") * lengths[name]\n'
            '            for row in by_contig[name]:\n'
            '                start, end = int(row["Start"]), int(row["End"])\n'
            '                for at in range(start - 1 - VARIANT_PAGE_REACH, end + VARIANT_PAGE_REACH):\n'
            '                    if sequence[at] == ord("N"):\n'
            '                        sequence[at] = rng.choice(b"ACGT")\n'
            '                if set(row["Ref"]) <= bases:\n'
            '                    sequence[start - 1:start - 1 + len(row["Ref"])] = row["Ref"].encode()\n'
            '            ref.write(f">{name}\\n".encode())\n'
            '            for at in range(0, len(sequence), VARIANT_PAGE_LINE):\n'
            '                ref.write(bytes(sequence[at:at + VARIANT_PAGE_LINE]) + b"\\n")\n'
            '            text = sequence.decode()\n'
            '            for row in by_contig[name]:\n'
            '                start, end = int(row["Start"]), int(row["End"])\n'
            '                stated = set(row["Ref"]) <= bases and set(row["Alt"]) <= bases\n'
            '                span = len(row["Ref"]) if stated else 1\n'
            '                alt, ref_reads = number(row["ALT_COUNT"], 1), number(row["REF_COUNT"], 1)\n'
            '                changed = max(1, round(VARIANT_PAGE_READS * alt / max(1, alt + ref_reads)))\n'
            '                for index in range(VARIANT_PAGE_READS):\n'
            '                    left, right = rng.randint(300, 900), rng.randint(300, 900)\n'
            '                    first = start - 1 - left                    # 0-based\n'
            '                    before = text[first:start - 1]\n'
            '                    if index >= changed:\n'
            '                        read, cigar = before + text[start - 1:start - 1 + span + right], f"{left + span + right}M"\n'
            '                    elif not stated:\n'
            "                        # a stretch written twice: the bases after the row's\n"
            '                        # position, up to its end\n'
            '                        again = text[start:end]\n'
            '                        read = before + text[start - 1:end] + again + text[end:end + right]\n'
            '                        cigar = f"{left + 1 + len(again)}M{len(again)}I{right}M"\n'
            '                    else:\n'
            '                        after = text[start - 1 + span:start - 1 + span + right]\n'
            '                        read = before + row["Alt"] + after\n'
            '                        shared = min(len(row["Ref"]), len(row["Alt"]))\n'
            '                        gone, more = len(row["Ref"]) - shared, len(row["Alt"]) - shared\n'
            '                        cigar = f"{left + shared}M{gone}D{right}M" if gone else \\\n'
            '                            f"{left + shared}M{more}I{right}M" if more else f"{left + shared + right}M"\n'
            '                    count += 1\n'
            '                    out.write(f"constructed_variant_read_{count:05d}\\t{rng.choice((0, 16))}\\t{name}\\t"\n'
            '                              f"{first + 1}\\t60\\t{cigar}\\t*\\t0\\t0\\t{read}\\t{\'I\' * len(read)}\\n")\n'
            '    # As for the reads of the junctions: relative paths and no program\n'
            '    # line, so that no path of this machine is in a page.\n'
            '    bam = folder / "constructed_variant_reads.bam"\n'
            '    run([str(tools / "samtools"), "faidx", fasta.name], cwd=folder)\n'
            '    run([str(tools / "samtools"), "sort", "--no-PG", "-o", bam.name, sam.name], cwd=folder)\n'
            '    run([str(tools / "samtools"), "index", bam.name], cwd=folder)\n'
            '    out_dir = published / "igv_pages" / CASE / "variants"\n'
            '    env = dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ.get(\'PATH\', \'\')}",\n'
            '               PYTHONDONTWRITEBYTECODE="1")\n'
            '    run([python, str(REPO / "bin" / "igv_table_pages.py"), "--sample", CASE,\n'
            '         "--table", "variants_pass", "--assets", str(work / "assets"),\n'
            '         "--source", f"variants_pass={table}",\n'
            '         "--alignment", f"variants_pass={bam},{fasta},{CN_BUILD}",\n'
            '         "--rules", str(RULES), "--open-rule", VARIANT_PAGE_RULE,\n'
            '         "--flanking", str(VARIANT_PAGE_FLANKING), "--max-rows", str(VARIANT_PAGE_ROWS),\n'
            '         "--out-dir", str(out_dir)], env=env)\n'
            '    shutil.rmtree(folder)\n'
            '    return len(list(out_dir.glob("*.html")))\n'
            '\n'
            '\n'
            'def made_up_description(chrom, change):\n',
        ),
        (
            '    variants, variant_rows = make_variants(work, python)\n',
            '    variants, variant_rows = make_variants(work, python)\n'
            '    variant_pages = make_variant_pages(work, tools, python)\n',
        ),
        (
            '          f"with {pictures} pictures; small variants {variants} in the clinical table of {variant_rows}; "\n',
            '          f"with {pictures} pictures; small variants {variants} in the clinical table of {variant_rows}, "\n'
            '          f"{variant_pages} pages of them; "\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'example_variant_pages_v1', '.examplevariantpages.bak', EDITS))
