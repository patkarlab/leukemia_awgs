#!/usr/bin/env python3
"""
The data the drawings of the report are made from.

The builder writes data/drawing/: the bands of both references, the regions of
the panel, the changes of every hypothesis, the allele sites and the bins of
each chromosome, the exons of the genes and a model of every event; the check
makes them again. The workflow hands the reference files over. The constructed
example gains genes and events at the scale of chromosomes.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/build_report.py': [
        (
            '                              each row that can be chosen there\n'
            '  <outdir>/data/figure_*/     the values of each track of each figure the\n',
            '                              each row that can be chosen there\n'
            '  <outdir>/data/drawing/      what the page draws the genome, the chromosomes,\n'
            '                              the genes and the rearrangements from\n'
            '                              (drawings.py)\n'
            '  <outdir>/data/figure_*/     the values of each track of each figure the\n',
        ),
        (
            'import charts  # noqa: E402\n'
            'import overview  # noqa: E402\n',
            'import charts  # noqa: E402\n'
            'import drawings  # noqa: E402\n'
            'import overview  # noqa: E402\n',
        ),
        (
            '    try:\n'
            '        blocks = overview.read(args.assets, cfg)\n',
            '    try:\n'
            '        drawn, drawing_files = drawings.make(cfg, inputs, held, rule_files, args.case)\n'
            '    except drawings.DrawingError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '    if drawn is not None:\n'
            '        cfg.files["drawing_rules"] = args.assets / drawings.RULES_FILE\n'
            '        drawings.write(drawing_files, out)\n'
            '    try:\n'
            '        blocks = overview.read(args.assets, cfg)\n',
        ),
        (
            '    for rel in ("css/report.css", "js/report_engine.js", "js/report_page.js"):\n',
            '    for rel in ("css/report.css", "js/report_engine.js", "js/report_drawings.js", "js/report_page.js"):\n',
        ),
        (
            '                              f"{shown[\'source\'][\'sha256\']}\\n".encode())\n'
            '    published = (getattr(args, "published", None) or "").strip()\n',
            '                              f"{shown[\'source\'][\'sha256\']}\\n".encode())\n'
            '    for name in sorted(drawing_files):\n'
            '        digest.update(f"drawing {name}\\t{column_store.sha256_file(out / \'data\' / drawings.FOLDER / name)}\\n".encode())\n'
            '    published = (getattr(args, "published", None) or "").strip()\n',
        ),
        (
            '        "tables": tables, "figures": figures, "page_views": views,\n'
            '        "published": published}\n',
            '        "tables": tables, "figures": figures, "page_views": views,\n'
            '        "drawings": drawn,\n'
            '        "published": published}\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            'import charts  # noqa: E402\n'
            'import overview  # noqa: E402\n',
            'import charts  # noqa: E402\n'
            'import drawings  # noqa: E402\n'
            'import overview  # noqa: E402\n',
        ),
        (
            '\n'
            'def check_page_views(report, manifest, cfg, inputs, problems):\n',
            '\n'
            'def check_drawings(report, manifest, cfg, inputs, held, rule_files, problems):\n'
            '    """What the page draws from is made again from the sources and has to be\n'
            '    what the files hold, byte for byte; the folder holds no other file.\n'
            '    Returns the number of events, sites and bins held to their sources."""\n'
            '    try:\n'
            '        entry, files = drawings.make(cfg, inputs, held, rule_files or {}, manifest.get("case"))\n'
            '    except (drawings.DrawingError, KeyError, ValueError) as exc:\n'
            '        problems.add("drawings", f"cannot be made again: {exc}")\n'
            '        return {}\n'
            '    if json.loads(json.dumps(entry)) != manifest.get("drawings"):\n'
            '        problems.add("drawings", "the entry of the report is not the one its sources give")\n'
            '    folder = Path(report) / "data" / drawings.FOLDER\n'
            '    there = {p.name for p in folder.iterdir()} if folder.is_dir() else set()\n'
            '    if there != set(files):\n'
            '        problems.add("drawings", f"the files are {len(there)}, the sources give {len(files)} "\n'
            '                                 f"({\', \'.join(sorted(there ^ set(files))[:4])})")\n'
            '    for name in sorted(there & set(files)):\n'
            '        if (folder / name).read_text() != drawings.file_text(*files[name]):\n'
            '            problems.add("drawings", f"{name} is not what its sources give")\n'
            '    return (entry or {}).get("counts") or {}\n'
            '\n'
            '\n'
            'def check_page_views(report, manifest, cfg, inputs, problems):\n',
        ),
        (
            '                                                 wording, problems)\n'
            '    check_page_views(report, manifest, cfg, inputs, problems)\n',
            '                                                 wording, problems)\n'
            '    manifest["drawing_counts"] = check_drawings(report, manifest, cfg, inputs, held, rule_files, problems)\n'
            '    check_page_views(report, manifest, cfg, inputs, problems)\n',
        ),
        (
            '          f"{sum((t[\'pages\'] or {}).get(\'count\', 0) for t in built)} linked page(s); "\n',
            '          + "".join(f"{manifest[\'drawing_counts\'][n]} {n} drawn as their sources give them; "\n'
            '                    for n in ("events", "sites", "bins") if n in manifest["drawing_counts"])\n'
            '          + f"{sum((t[\'pages\'] or {}).get(\'count\', 0) for t in built)} linked page(s); "\n',
        ),
    ],
    'nextflow.config': [
        (
            '    cytoband_bed_t2t = "${projectDir}/assets/chm13v2.0_cytobands_allchrs.bed"\n'
            '\n',
            '    cytoband_bed_t2t = "${projectDir}/assets/chm13v2.0_cytobands_allchrs.bed"\n'
            '\n'
            '    // The exons of one transcript of every gene on each reference, numbered\n'
            '    // on the whole transcript as the gene-level copy number step numbers them\n'
            '    // (bin/derive_transcript_exons.py): the report of a case draws genes and\n'
            '    // joined genes from them. No caller reads them.\n'
            '    transcript_exons_t2t  = "${projectDir}/assets/transcript_exons_t2t.tsv.gz"\n'
            '    transcript_exons_hg38 = "${projectDir}/assets/transcript_exons_hg38.tsv.gz"\n'
            '\n',
        ),
    ],
    'tests/test_report_case_step.py': [
        (
            'import final_report  # noqa: E402\n'
            'import follow_columns  # noqa: E402\n',
            'import final_report  # noqa: E402\n'
            'import drawings  # noqa: E402\n'
            'import follow_columns  # noqa: E402\n',
        ),
        (
            '        read.update(page["kind"] for page in view["pages"])\n'
            '    # the records of the run and of the panel, handed to every case, and the\n',
            '        read.update(page["kind"] for page in view["pages"])\n'
            '    # the files the drawings are made from\n'
            '    read.update((drawings.SITES, drawings.BINS, drawings.KARYOTYPES))\n'
            '    # the records of the run and of the panel, handed to every case, and the\n',
        ),
        (
            '    named = set(re.findall(r"^\\s+([a-z_]+)\\s*:\\s*params\\.\\1,?$", function, re.M))\n'
            '    from_panel = re.search(r"\\(\\[((?:\'[a-z_]+\',?\\s*)+)\\] \\+ report_interval_keys\\)", function)\n',
            '    named = set(re.findall(r"^\\s+([a-z0-9_]+)\\s*:\\s*params\\.\\1,?$", function, re.M))\n'
            '    from_panel = re.search(r"\\(\\[((?:\'[a-z0-9_]+\',?\\s*)+)\\] \\+ report_interval_keys\\)", function)\n',
        ),
        (
            '    check("17 it hands over the rules files every table with such columns needs",\n'
            '          named == set(follow_columns.RULE_FILES), str(sorted(named)))\n',
            '    drawn = {file for files in drawings.REFERENCES.values() for file in files.values()}\n'
            '    named.update(re.findall(r"\'([a-z0-9_]+)\'", from_panel.group(1)) if from_panel else [])\n'
            '    check("17 it hands over the rules files every table with such columns and the drawings need",\n'
            '          named == set(follow_columns.RULE_FILES) | drawn - set(interval_keys), str(sorted(named)))\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '\n'
            'def gene_at(contig, position):\n'
            '    """(gene, source, distance) the way the annotation states them."""\n'
            '    best = None\n',
            '\n'
            '# Made-up genes at the scale of chromosomes, for the drawings of the report:\n'
            '# (chromosome, first base, strand, exons, bases of an exon, bases between two,\n'
            '# first and last coding exon or none). They lie on the first reference; on the\n'
            '# second every gene lies SHIFT bases further, with the same exons.\n'
            'SHIFT = 250_000\n'
            'CHROMOSOME_GENES = {\n'
            '    "GENE11": ("chr2", 60_000_000, "+", 10, 120, 4_000, (2, 10)),\n'
            '    "GENE12": ("chr12", 48_000_000, "-", 12, 120, 5_000, (1, 12)),\n'
            '    "GENE13": ("chr17", 31_000_000, "+", 30, 150, 3_000, (1, 30)),\n'
            '    "GENE14": ("chr11", 118_000_000, "+", 24, 120, 2_500, (1, 24)),\n'
            '    "GENE15": ("chrX", 48_000_000, "+", 6, 200, 2_000, (1, 6)),\n'
            '    "GENE16": ("chrX", 100_000_000, "-", 1, 1_800, 0, (1, 1)),\n'
            '    "GENE17": ("chr4", 54_000_000, "+", 14, 130, 3_500, (2, 14)),\n'
            '    "GENE18": ("chr4", 54_400_000, "+", 18, 121, 3_000, (1, 18)),\n'
            '    "GENE19": ("chr7", 102_000_000, "+", 20, 140, 6_000, (1, 20)),\n'
            '}\n'
            '# A region of the made-up panel that holds no gene, and how far a region\n'
            '# reaches beyond its gene.\n'
            'ARRAY_REGION = ("ARRAY_REGION", "chr10", 130_000_000, 40_000)\n'
            'REGION_MARGIN = 5_000\n'
            '\n'
            '\n'
            'def made_exons(gene, reference):\n'
            '    """The exons of a made-up gene in the order of the reference."""\n'
            '    if gene in CHROMOSOME_GENES:\n'
            '        _chrom, start, _strand, count, size, gap, _coding = CHROMOSOME_GENES[gene]\n'
            '        start += SHIFT if reference == "hg38" else 0\n'
            '        return [(start + n * (size + gap), start + n * (size + gap) + size) for n in range(count)]\n'
            '    return CONTIG_EXONS[gene]\n'
            '\n'
            '\n'
            '# The exons of the made-up genes on the made-up contigs, so that a segment or a\n'
            '# duplication of the tables covers the exons its row names.\n'
            'CONTIG_EXONS = {\n'
            '    "GENE1": [(26000, 26300), (28500, 28700), (30500, 30800), (33500, 34000)],\n'
            '    "GENE2": [(15000, 15300), (22500, 22800), (23700, 24000)],\n'
            '    "GENE3": [(44000, 44300), (46000, 46200), (48500, 48800), (50000, 50300), (52500, 53000)],\n'
            '    "GENE4": [(8000, 8200), (9500, 9700), (11000, 11200), (13500, 14000)],\n'
            '    "GENE5": [(38000, 38200), (39950, 40250), (42500, 43000)],\n'
            '    "GENE6": [(8000, 8300), (11500, 12000)],\n'
            '    "GENE7": [(22000, 22300), (24000, 24300), (26500, 27000)],\n'
            '    "GENE8": [(29000, 29200), (30400, 30700), (32300, 32600), (33800, 34000)],\n'
            '}\n'
            '\n'
            '\n'
            'def chromosome_band(chrom, position):\n'
            '    for line in (REPO / "assets" / "chm13v2.0_cytobands_allchrs.bed").read_text().splitlines():\n'
            '        cells = line.split("\\t")\n'
            '        if cells[0] == chrom and int(cells[1]) < position <= int(cells[2]):\n'
            '            return chrom[3:] + cells[3]\n'
            '    raise SystemExit(f"make_report_example: no band at {chrom}:{position}")\n'
            '\n'
            '\n'
            'def gene_at(contig, position):\n'
            '    """(gene, source, distance) the way the annotation states them."""\n'
            '    if contig not in GENES:\n'
            '        for name, (chrom, *_rest) in CHROMOSOME_GENES.items():\n'
            '            exons = made_exons(name, "t2t")\n'
            '            distance = max(exons[0][0] - position, position - exons[-1][1], 0)\n'
            '            if chrom == contig and distance <= 200_000:\n'
            '                return name, "panel", str(distance)\n'
            '        return chromosome_band(contig, position), "cytoband", ""\n'
            '    best = None\n',
        ),
        (
            'def band(contig, position):\n'
            '    arm = "p" if position < dict(CONTIGS)[contig] // 2 else "q"\n',
            'def band(contig, position):\n'
            '    if contig not in GENES:\n'
            '        return chromosome_band(contig, position)\n'
            '    arm = "p" if position < dict(CONTIGS)[contig] // 2 else "q"\n',
        ),
        (
            '                     "support below the default view", page=False))\n'
            '    # 9. A named translocation of the defining tier with two molecules: it\n',
            '                     "support below the default view", page=False))\n'
            '    rows += chromosome_rows(view, named, anchored)\n'
            '    # 9. A named translocation of the defining tier with two molecules: it\n',
        ),
        (
            '                     page=False))\n'
            '    return rows\n',
            '                     page=False))\n'
            '    return rows\n'
            '\n'
            '\n'
            'def intron(gene, after):\n'
            '    """The middle of the stretch between two exons of a made-up gene, by the\n'
            '    number of the exon before it on the transcript."""\n'
            '    chrom, _s, strand, count, *_rest = CHROMOSOME_GENES[gene]\n'
            '    exons = made_exons(gene, "t2t")\n'
            '    if strand == "-":\n'
            '        after = count - after\n'
            '    return chrom, (exons[after - 1][1] + exons[after][0]) // 2\n'
            '\n'
            '\n'
            'def chromosome_rows(view, named, anchored):\n'
            '    """One event of each kind the drawings know, at the scale of chromosomes.\n'
            '    No page of the alignments is made for them: the made-up reads lie on the\n'
            '    contigs."""\n'
            '    rows, number = [], 120\n'
            '\n'
            '    def event(kind, strands, a, b, callers, reads, **more):\n'
            '        nonlocal number\n'
            '        number += 1\n'
            '        return junction_row(number, kind, strands, a, b, callers, reads, junction_id=f"J{number:04d}", **more)\n'
            '\n'
            '    def kept(row, molecules):\n'
            '        return view(row, molecules, "yes", "support", page=False)\n'
            '\n'
            '    # a joined gene with its reciprocal junction; the second gene runs the\n'
            '    # other way, so both ends keep the part before their break\n'
            '    five, three = intron("GENE11", 4), intron("GENE12", 6)\n'
            '    row = event("TRA", "++", five, three, CALLERS, 22, exchange_id="E0002")\n'
            '    rows.append(kept(anchored(named(row, "t(2;12)(p16;q13), constructed", "Constructed entity with a GENE11::GENE12 fusion",\n'
            '                                    "recurrent", "in GENE11; in GENE12"), "GENE11", "a"), 20))\n'
            '    row = event("TRA", "--", (five[0], five[1] + 12), (three[0], three[1] + 9), ("Severus", "SAVANA"), 11, exchange_id="E0002")\n'
            '    rows.append(kept(anchored(named(row, "t(2;12)(p16;q13), constructed", "Constructed entity with a GENE11::GENE12 fusion",\n'
            '                                    "recurrent", "in GENE11; in GENE12"), "GENE11", "a"), 11))\n'
            '    # exons missing inside a gene\n'
            '    rows.append(kept(event("DEL", "+-", intron("GENE13", 14), intron("GENE13", 28), CALLERS, 15,\n'
            '                           lesion="GENE13-del (fraction of gene deleted 47%)"), 14))\n'
            '    # exons repeated inside a gene\n'
            '    rows.append(kept(event("DUP", "-+", intron("GENE14", 1), intron("GENE14", 8), ("Sniffles", "CuteSV", "SAVANA"), 12), 12))\n'
            '    # a stretch turned round, both junctions seen\n'
            '    row = event("INV", "++", intron("GENE19", 10), ("chr7", 103_400_000), ("Sniffles", "Severus", "SAVANA"), 8)\n'
            '    row.update(orientation_severus="++; --", orientation_sniffles="inversion (++ or --)")\n'
            '    rows.append(kept(row, 8))\n'
            '    # two genes joined by the loss of what lies between them\n'
            '    rows.append(kept(event("DEL", "+-", intron("GENE17", 9), intron("GENE18", 6), CALLERS, 13), 13))\n'
            '    # a partner that is an element: a gene at a distance and a place without a gene\n'
            '    row = event("TRA", "+-", ("chrX", 48_060_000), ("chr14", 95_000_000), ("Sniffles", "CuteSV", "Severus"), 9)\n'
            '    row.update(orientation_sniffles="one strand (+- or -+)")\n'
            '    row = anchored(row, "GENE15", "a", "window", int(row["gene_a_dist"]))\n'
            '    row["anchor_class"] = "enhancer_hijack"\n'
            '    rows.append(kept(row, 9))\n'
            '    # callers that do not agree on the orientation\n'
            '    row = event("TRA", "+-", ("chr3", 170_000_000), ("chr8", 60_000_000), ("Severus", "SAVANA"), 7)\n'
            '    row.update(orientation_savana="++", caller_orientations_agree="no")\n'
            '    rows.append(kept(row, 7))\n'
            '    # an exchange whose records end at more than two places\n'
            '    for place in (30_000_000, 34_000_000):\n'
            '        rows.append(kept(event("TRA", "+-", ("chr6", 26_000_000), ("chr20", place), ("Sniffles", "SAVANA"), 6,\n'
            '                               exchange_id="E0003"), 6))\n'
            '    # an insertion\n'
            '    rows.append(kept(event("INS", "+-", intron("GENE19", 3), intron("GENE19", 3), ("Sniffles", "CuteSV"), 6, length=318), 6))\n'
            '    # both ends keep the start of their gene: no joined gene\n'
            '    rows.append(kept(event("TRA", "++", intron("GENE17", 3), intron("GENE13", 5), ("Sniffles", "CuteSV", "Severus"), 5), 5))\n'
            '    return rows\n',
        ),
        (
            'REGION_STATE = {"LOSS": "#257de0", "GAIN": "#ec4647"}\n'
            '\n',
            'REGION_STATE = {"LOSS": "#257de0", "GAIN": "#ec4647"}\n'
            '# The same for the regions at the scale of chromosomes: a segment is given by the\n'
            '# exons it covers, with the junction that ends at its edges or none.\n'
            'CHROMOSOME_SEGMENTS = {\n'
            '    "GENE13": [(15, 28, -0.62, "shown by the sample\'s own depth",\n'
            '                ("ID_123_1", "DEL", "both edges", "210;180", 15, 14, "Sniffles,CuteSV,Severus,SAVANA"))],\n'
            '    "GENE14": [(2, 8, 0.45, "shown by the sample\'s own depth",\n'
            '                ("ID_124_1", "DUP", "both edges", "150;90", 12, 12, "Sniffles,CuteSV,SAVANA"))],\n'
            '    "GENE19": [(4, 5, 0.38, "mirror of a change in a run-mate", None)],\n'
            '}\n'
            'BIN_COLUMNS = """region chrom start end depth covered depth_over_autosomal_median log2_own reference_value\n'
            'reference_used log2_reference_adjusted run_mate_1 run_mate_2 reference_kind reference_n""".split()\n'
            '\n'
            '\n'
            'def panel_intervals(reference):\n'
            '    """[(chromosome, start, end, name)] of the regions of the made-up panel."""\n'
            '    out = []\n'
            '    for contig, genes in GENES.items():\n'
            '        out += [(contig, start, end, gene) for start, end, gene in genes] if reference == "t2t" else []\n'
            '    if reference == "hg38":\n'
            '        out += [(chrom, start, start + 200_000, gene) for gene, (chrom, start) in REGION_INTERVALS.items()]\n'
            '    for gene, (chrom, *_rest) in CHROMOSOME_GENES.items():\n'
            '        exons = made_exons(gene, reference)\n'
            '        out.append((chrom, exons[0][0] - REGION_MARGIN, exons[-1][1] + REGION_MARGIN, gene))\n'
            '    name, chrom, start, size = ARRAY_REGION\n'
            '    start += SHIFT if reference == "hg38" else 0\n'
            '    return out + [(chrom, start, start + size, name)]\n'
            '\n',
        ),
        (
            '    regions, segments, chroms = [], [], []\n'
            '    for contig, genes in GENES.items():\n',
            '    regions, segments, chroms, published_bins = [], [], [], []\n'
            '    places = {contig: list(genes) for contig, genes in GENES.items()}\n'
            '    for chrom, start, end, name in panel_intervals("t2t"):\n'
            '        if chrom not in GENES:\n'
            '            places.setdefault(chrom, []).append((start, end, name))\n'
            '    inside_of = dict(REGION_SEGMENTS)\n'
            '    for gene, held in CHROMOSOME_SEGMENTS.items():\n'
            '        exons, first_base = made_exons(gene, "t2t"), made_exons(gene, "t2t")[0][0] - REGION_MARGIN\n'
            '        inside_of[gene] = [((exons[a - 1][0] - first_base) // REGION_BIN, (exons[b - 1][1] - exons[a - 1][0]) // REGION_BIN + 1,\n'
            '                            departure, own, f"{a}-{b}", junction) for a, b, departure, own, junction in held]\n'
            '    for contig, genes in places.items():\n',
        ),
        (
            '            for first, count, departure, own, exons, junction in REGION_SEGMENTS.get(gene, ()):\n',
            '            for first, count, departure, own, exons, junction in inside_of.get(gene, ()):\n',
        ),
        (
            '                    row.update(junction_match="a junction at one edge", junctions=sv,\n',
            '                    row.update(junction_match="a junction at both edges" if edge.startswith("both") else "a junction at one edge", junctions=sv,\n',
        ),
        (
            '                segments.append(row)\n'
            '            depth = 80 * 2 ** level\n',
            '                segments.append(row)\n'
            '            for i, value in enumerate(bins):\n'
            '                mate_values = [2 ** (rng.gauss(m, 0.05)) for m in mates]\n'
            '                middle = sum(mate_values) / 2\n'
            '                published_bins.append(dict(\n'
            '                    region=gene, chrom=contig, start=start + i * REGION_BIN, end=start + (i + 1) * REGION_BIN,\n'
            '                    depth=f"{80 * 2 ** value:.2f}", covered="yes", depth_over_autosomal_median=f"{2 ** value:.4f}",\n'
            '                    log2_own=f"{value:.4f}", reference_value=f"{middle:.4f}", reference_used="yes",\n'
            '                    log2_reference_adjusted=f"{value - math.log2(middle):.4f}", run_mate_1=f"{mate_values[0]:.4f}",\n'
            '                    run_mate_2=f"{mate_values[1]:.4f}", reference_kind="run-mates", reference_n=2))\n'
            '            depth = 80 * 2 ** level\n',
        ),
        (
            '            for first, count, departure, *_ in REGION_SEGMENTS.get(gene, ()):\n',
            '            for first, count, departure, *_ in inside_of.get(gene, ()):\n',
        ),
        (
            '    write_table(Path(f"{name}.chrom_cnv.tsv"), CHROMOSOME_COLUMNS, chroms, notes=(made,))\n'
            '\n',
            '    write_table(Path(f"{name}.chrom_cnv.tsv"), CHROMOSOME_COLUMNS, chroms, notes=(made,))\n'
            '    with gzip.GzipFile(f"{name}.gene_cnv_bins.tsv.gz", "wb", mtime=0) as fh:\n'
            '        fh.write((f"# {made}\\n" + "\\t".join(BIN_COLUMNS) + "\\n" + "".join(\n'
            '            "\\t".join(str(r[c]) for c in BIN_COLUMNS) + "\\n" for r in published_bins)).encode())\n'
            '\n',
        ),
        (
            '        f"{chrom}\\t{start}\\t{start + 200_000}\\t{gene}\\n"\n'
            '        for gene, (chrom, start) in REGION_INTERVALS.items()))\n',
            '        f"{chrom}\\t{start}\\t{end}\\t{gene}\\n" for chrom, start, end, gene in panel_intervals("hg38")))\n'
            '    make_references(work)\n',
        ),
        (
            '    return len(regions), len(list(plots.iterdir()))\n'
            '\n',
            '    return len(regions), len(list(plots.iterdir()))\n'
            '\n'
            '\n'
            'def make_references(work):\n'
            '    """What the drawings read of the two references, in rules/: the intervals of\n'
            '    the made-up panel on the first one, its bands (those of T2T-CHM13, and two\n'
            '    bands and a centromere for each made-up contig), and the exons of the\n'
            '    made-up genes on both, in the layout of bin/derive_transcript_exons.py."""\n'
            '    rules = work / "rules"\n'
            '    (rules / f"{PANEL}_t2t_intervals.bed").write_text("".join(\n'
            '        f"{chrom}\\t{start}\\t{end}\\t{gene}\\n" for chrom, start, end, gene in panel_intervals("t2t")))\n'
            '    lines = (REPO / "assets" / "chm13v2.0_cytobands_allchrs.bed").read_text().rstrip("\\n").splitlines()\n'
            '    for contig, length in CONTIGS:\n'
            '        half = length // 2\n'
            '        edges = [(0, half // 2, "p2", "gneg"), (half // 2, half - 1000, "p1", "gpos50"), (half - 1000, half, "p1", "acen"),\n'
            '                 (half, half + 1000, "q1", "acen"), (half + 1000, half + half // 2, "q1", "gneg"), (half + half // 2, length, "q2", "gpos75")]\n'
            '        lines += [f"{contig}\\t{a}\\t{b}\\t{name}\\t{stain}" for a, b, name, stain in edges]\n'
            '    (rules / f"{PANEL}_t2t_cytobands.bed").write_text("\\n".join(lines) + "\\n")\n'
            '    columns = "chrom start end strand gene transcript basis exons exon_starts exon_ends coding_start coding_end".split()\n'
            '    for reference in ("t2t", "hg38"):\n'
            '        rows = []\n'
            '        for gene, exons in ([(g, e) for g, e in CONTIG_EXONS.items()] if reference == "t2t" else []) \\\n'
            '                + [(g, made_exons(g, reference)) for g in CHROMOSOME_GENES]:\n'
            '            if gene in CHROMOSOME_GENES:\n'
            '                chrom, _s, strand, _n, _size, _gap, coding = CHROMOSOME_GENES[gene]\n'
            '            else:\n'
            '                chrom, strand, coding = next(c for c, held in GENES.items() if any(g == gene for *_x, g in held)), "+", (1, len(exons))\n'
            '            ordered = exons if strand == "+" else exons[::-1]\n'
            '            inner = [ordered[n - 1] for n in coding]\n'
            '            low, high = min(a for a, _ in inner), max(b for _, b in inner)\n'
            '            if gene in CHROMOSOME_GENES:\n'
            '                low, high = low + 60, high - 60\n'
            '            rows.append(dict(chrom=chrom, start=exons[0][0], end=exons[-1][1], strand=strand, gene=gene, transcript=f"TX_{gene}.1",\n'
            '                             basis="made-up transcript", exons=len(exons), exon_starts=",".join(str(a) for a, _ in ordered),\n'
            '                             exon_ends=",".join(str(b) for _, b in ordered), coding_start=low, coding_end=high))\n'
            '        write_table(rules / f"{PANEL}_transcript_exons_{reference}.tsv", columns, rows,\n'
            '                    notes=("constructed example: every exon of this table is made up",))\n'
            '\n',
        ),
        (
            '                                     "T-ALL main-cluster candidate": ""}}\n',
            '                                     "T-ALL immature high-confidence": "", "T-ALL main-cluster candidate": "", "T-ALL immature candidate": ""}}\n',
        ),
        (
            'RULE_FILES = {"copy_state_columns": "copy_state_columns.tsv",\n',
            'RULE_FILES = {"copy_number_cytobands": "hg38_cytobands_ucsc.bed",\n'
            '              "copy_state_columns": "copy_state_columns.tsv",\n',
        ),
        (
            'INTERVAL_FILES = {"hg38": f"{PANEL}_copy_number_intervals.bed",\n',
            'INTERVAL_FILES = {"cytoband_bed_t2t": f"{PANEL}_t2t_cytobands.bed",\n'
            '                  "hg38": f"{PANEL}_copy_number_intervals.bed",\n'
            '                  "t2t_chr": f"{PANEL}_t2t_intervals.bed",\n'
            '                  "transcript_exons_hg38": f"{PANEL}_transcript_exons_hg38.tsv",\n'
            '                  "transcript_exons_t2t": f"{PANEL}_transcript_exons_t2t.tsv",\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            '// its rows up (rule copy_state of assets/report_forms.tsv).\n',
            '// its rows up (rule copy_state of assets/report_forms.tsv). The drawings of\n'
            '// the report read the bands of both references, the regions of the panel on\n'
            '// both and the exons of the genes on both (bin/report_builder/drawings.py).\n',
        ),
        (
            '        karyotype_sex_complement : params.karyotype_sex_complement,\n'
            '    ]\n'
            "    (['copy_state_columns'] + report_interval_keys).each { key ->\n",
            '        karyotype_sex_complement : params.karyotype_sex_complement,\n'
            '        copy_number_cytobands    : params.copy_number_cytobands,\n'
            '        cytoband_bed_t2t         : params.cytoband_bed_t2t,\n'
            '        transcript_exons_t2t     : params.transcript_exons_t2t,\n'
            '        transcript_exons_hg38    : params.transcript_exons_hg38,\n'
            '    ]\n'
            "    (['copy_state_columns', 't2t_chr'] + report_interval_keys).each { key ->\n",
        ),
        (
            "                               'overview', 'final', 'tab_blocks', 'charts'].collect { name ->\n",
            "                               'overview', 'final', 'tab_blocks', 'charts',\n"
            "                               'drawing_rules'].collect { name ->\n",
        ),
        (
            '            gene_segments           : T2T_TRACK.out.gene_cnv_segments,\n'
            '            junction_depth_support  : T2T_TRACK.out.sv_depth_support,\n',
            '            gene_segments           : T2T_TRACK.out.gene_cnv_segments,\n'
            '            gene_bins               : T2T_TRACK.out.gene_cnv_bins,\n'
            '            junction_depth_support  : T2T_TRACK.out.sv_depth_support,\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_drawing_data_v1', '.reportdrawingdata.bak', EDITS))
