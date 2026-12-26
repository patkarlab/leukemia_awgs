#!/usr/bin/env python3
"""
apply_variant_browser_example.py

The constructed example of a case report holds what the browser of the two
variant tabs shows.

  tools/make_report_example.py   every made-up variant lists its transcripts
                                 in the column of every transcript, as the
                                 pipeline writes that column: the reported
                                 one with its flags, and up to two made-up
                                 others; one made-up row carries a protein
                                 change of CAVA that is not the one of VEP,
                                 and one a second description at the other
                                 end of a repeat, so that the two marks of
                                 those columns stand on a card and in the
                                 final report of the example.
"""

import sys

import patchlib

EDITS = {
    'tools/make_report_example.py': [
        (
            '        population_status=("absent from the made-up population table" if population is None\n'
            '                           else "listed in the made-up population table"))\n'
            '    for at, (key, _name) in enumerate(called):\n',
            '        population_status=("absent from the made-up population table" if population is None\n'
            '                           else "listed in the made-up population table"))\n'
            '    # Every transcript of the variant, as the pipeline lists them\n'
            '    # (all_transcripts of bin/merge_variant_annotations.py): the reported\n'
            '    # one with its flags, then up to two made-up others.\n'
            '    listed = ["|".join((transcript, "protein_coding", consequence,\n'
            '                        "" if coding == "." else described,\n'
            '                        "" if protein == "." else protein_described,\n'
            '                        f"REPORTED+MANE:{transcript}+CANONICAL+PICK"))]\n'
            '    for extra in range(number % 3):\n'
            '        listed.append("|".join((f"MADEUP_{number:04d}_{extra + 2}.1",\n'
            '                                ("protein_coding", "retained_intron")[extra],\n'
            '                                ("intron_variant", "non_coding_transcript_exon_variant")[extra],\n'
            '                                "", "", "")))\n'
            '    cells["VEP_Transcripts"] = ";".join(listed)\n'
            '    for at, (key, _name) in enumerate(called):\n',
        ),
        (
            '    benign = of("GENE7", 10_330_000, "C")\n'
            '    benign.update(ClinVar="Benign", clinvar_CLNSIG="Benign", clinvar_CLNREVSTAT="made up")\n',
            '    benign = of("GENE7", 10_330_000, "C")\n'
            '    benign.update(ClinVar="Benign", clinvar_CLNSIG="Benign", clinvar_CLNREVSTAT="made up")\n'
            '    # What CAVA says of two rows: a protein change that is not the one of\n'
            '    # VEP, and a second description at the other end of a repeat.\n'
            '    differs = of("GENE4", 30_310_000, "G")\n'
            '    differs.update(CAVA_HGVSp="p.(Gly12Cys)", CAVA_CSN="c.35G>T_p.(Gly12Cys)", CAVA_HGVSp_Match="DIFFER")\n'
            '    repeat = of("GENE3", 90_380_000, "TG")\n'
            '    repeat.update(CAVA_AltAnn="c.263del_p.(Gly88AlafsTer4)")\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'variant_browser_example_v1', '.vbexample.bak', EDITS))
