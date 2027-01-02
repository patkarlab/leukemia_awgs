#!/usr/bin/env python3
"""
test_normals.py

The commands for the normals of a panel (tools/normals.py), on made-up data.

  1. the person     the sites are spread over the regions; two readings of one person, of two strangers and of relatives; too few
                    sites are no proof
  2. depth and sex  what is too low or not the sex given stands against the normal
  3. the room       a run that would not leave enough space does not start, and nothing is written but the folder
  4. the results    a sample that fails a check has no row, and its checks stand in a file of another name; a number there is taken
  5. the version    the newest version of a folder, and what came, went and changed in a list
  6. the settings   a setting that is missing stops
  7. the model      reads of another basecalling model are not taken, before anything is run; another software alone is taken, and said
  8. one allele     the stretches with one allele of every normal; a normal is counted once
  9. the processors a run in images is told which it may use

Usage: python3 tests/test_normals.py
"""
import random
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bin")]
import basecalling  # noqa: E402
import cnv_normals  # noqa: E402
import normals  # noqa: E402

PASSES, FAILURES = 0, []
RULES = cnv_normals.read_rules(REPO / "assets" / "normal_admission_rules.tsv", normals.RULES)


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"  FAILED: {name}  {str(detail)[:600]}")


def stopped(act, *given):
    try:
        act(*given)
    except (normals.NormalError, cnv_normals.CnvError) as exc:
        return str(exc)
    return ""


def persons(tmp):
    lines = ["chrom\tpos\tref\talt\taf"] + [f"chrA\t{p}\tA\tG\t0.5" for p in range(10, 2010, 10)] + ["chrA\t505\tAT\tG\t0.5", "chrB\t50\tA\tG\t0.5"]
    (tmp / "sites.tsv").write_text("\n".join(lines) + "\n")
    got = normals.sites_in(tmp / "sites.tsv", [("chrA", 100, 1100, "R1")], 20)
    check("1 the sites lie in the regions, spread evenly, and are single bases", len(got) == 20 and got[0][1] == 109 and got[-1][1] > 1000 and {len(s[2]) for s in got} == {1}, got)
    pick = random.Random(1)

    def person():
        return [(pick.random() < 0.3) + (pick.random() < 0.3) for _ in range(3000)]

    def child(a, b):
        return [(pick.random() * 2 < x) + (pick.random() * 2 < y) for x, y in zip(a, b)]

    def read(a):
        return [None if pick.random() < 0.05 else x if pick.random() > 0.01 else 1 for x in a]
    one, two = person(), person()
    rows, against = normals.person_rows(read(one), {"1": read(one), "2": read(two), "3": read(child(one, two)), "5": read(one)[:400]}, RULES)
    check("1 the same person is not taken, a stranger and a relative are", [r[3] for r in rows] == ["the same person", "another person", "near relatives, by their sites", "cannot be told: too few sites"], rows)
    check("1 what stands against it", against == ["normal 1: the same person", "normal 5: cannot be told: too few sites"], against)


def depth_and_sex():
    good = [{"mean_depth": "45"}] * 99 + [{"mean_depth": "3"}]
    check("2 enough", normals.depth_rows(good, RULES)[1] == [])
    check("2 too low", normals.depth_rows([{"mean_depth": "25"}] * 10, RULES)[1] == ["depth over the panel: too low"])
    check("2 many regions without reads", normals.depth_rows([{"mean_depth": "60"}] * 9 + [{"mean_depth": "0"}], RULES)[1] == ["regions that are read: too few"])
    row = dict(sex_from_depth="male", x_to_autosome="0.53", y_to_autosome="0.42")
    check("2 the sex", normals.sex_rows(row, "male")[1] == [] and normals.sex_rows(row, "female")[1] == ["the sex is not the one given"])


def a_newcomer(tmp, **more):
    for name in ("normals", "new", "runs", "out/t2t/qc/S"):
        (tmp / name).mkdir(parents=True, exist_ok=True)
    (tmp / "normals" / "normals_hg38.tsv").write_text("normal\talignment\tbytes\n1\t/none/1.bam\t1\n")
    cnv_normals.write_table(tmp / "normals" / "basecalling.tsv", {}, basecalling.NORMALS, [("1", *["x"] * len(basecalling.ITEMS), 9)])
    settings = dict.fromkeys(normals.SETTINGS, "x") | dict(normals_folder=str(tmp / "normals"), newcomers=str(tmp / "new"), runs=str(tmp / "runs"), files=str(tmp / "p"))
    a = dict(number=4, sex="male", reads=None, results=None, t2t_alignment=None, without=[], threads=2) | more
    one = normals.Newcomer(SimpleNamespace(**a), settings, RULES)
    one.software = lambda after=False: None          # what lies on the computer of the test is not asked; its own part is software()
    return one


def read_as(**changed):
    """In place of the heads of the sequencer's files: what they would name."""
    return lambda _reads: (dict.fromkeys(basecalling.ITEMS, "x") | changed, 9)


def processors():
    """podman does not keep to the processors the run was started on: in images the run is told them, in the former way nothing is added."""
    given = lambda said, n=48: normals.run_arguments(said, n)          # noqa: E731
    check("9 with images the processors are named", given("-profile gandalf,images --x 'a b'") == ["-profile", "gandalf,images", "--x", "a b", "--image_processors", "0-47"])
    check("9 as many as the run may have", given("-profile images", 8)[-1] == "0-7")
    check("9 what the settings say stays", given("-profile gandalf,images --image_processors 4-9") == ["-profile", "gandalf,images", "--image_processors", "4-9"])
    check("9 nothing is added in the former way", given("-profile conda,docker,gandalf") == ["-profile", "conda,docker,gandalf"])


def model(tmp):
    held = basecalling.read
    for changed, taken in ((dict(basecall_model="y"), False), (dict(modified_model="y"), False), (dict(software="y"), True), (dict(basecall_model=basecalling.NOT_NAMED), False)):
        basecalling.read, one = read_as(**changed), a_newcomer(tmp, reads=tmp, number=5)
        one.start = one.check = one.count = one.record = one.row = lambda: None
        said = stopped(one.all)
        check(f"7 {changed}", (said == "") is taken and (one.folder / "basecalling.tsv").is_file() is taken, said)
        (one.folder / "basecalling.tsv").unlink(missing_ok=True)
    basecalling.read = held


def software(tmp):
    """Another image before the run, another tool after it: not taken, in words that name it. A row of the rules can make it a remark."""
    record, held = normals.software_record, normals.software_record.compare_now
    one = a_newcomer(tmp, number=6)
    ask = lambda after=False: stopped(lambda: normals.Newcomer.software(one, after))          # noqa: E731
    record.compare_now = lambda *_a: [("image", "the image x is another")]
    check("8 another image: not taken, and named", "read with other software: the image x is another" in ask(), ask())
    one.rules = RULES | {"other_image": "said"}
    check("8 as a remark it stops nothing", ask() == "")
    one.rules, record.compare_now = RULES, lambda *_a: []
    check("8 the same software", ask() == "")
    record.compare_now = held
    (tmp / "out/pipeline_info").mkdir()
    one.out = tmp / "out"
    rows = [r for r in record.read_table(normals.REPO / "assets/software.tsv") if r["kind"] == "tool"]

    def versions_of(changed):
        said = "".join(f"S\tS\t{r['name']}\t{changed.get(r['name'], v)}\n" for r in rows if changed.get(r["name"], "") is not None for v in r["version"].split("|"))
        (one.out / "pipeline_info/software_versions.tsv").write_text("step\tstep_path\ttool\tversion\n" + said)
        return ask(True)
    check("8 after the run: the same versions", versions_of({}) == "")
    check("8 after the run: a tool that did not run is no difference", versions_of({rows[0]["name"]: None}) == "")
    said = versions_of({"samtools": "9.9"})
    check("8 after the run: another version, not taken", "samtools 9.9 in place of" in said, said)


def room_and_results(tmp):
    reads = tmp / "reads"
    reads.mkdir()
    check("3 a folder without reads", "holds no BAM file" in stopped(a_newcomer(tmp, reads=reads).all))
    held_read, basecalling.read = basecalling.read, read_as()
    (reads / "a.bam").write_bytes(b"x" * 1000)
    held, normals.free_gb = normals.free_gb, lambda _p: RULES["keep_free_gb"] - 1
    said = stopped(a_newcomer(tmp, reads=reads).all)
    normals.free_gb = held
    check("3 no room, no run", "have to stay" in said and not any((tmp / "runs").iterdir()), said)
    check("4 a number that is there", "there is a normal 1 already" in stopped(a_newcomer(tmp, number=1, results=(tmp / "out", "S")).all))
    qc = tmp / "out/t2t/qc/S"
    (qc / "S.region_coverage.tsv").write_text("region\tmean_depth\nR1\t45\nR2\t50\n")
    (qc / "S.sample_sex.tsv").write_text("sample\tsex_from_depth\tx_to_autosome\ty_to_autosome\nS\tfemale\t1.0\t0.0\n")
    (tmp / "p_hg38_chr.bed").write_text("chrA\t0\t1000\tR1\n")
    (tmp / "sites.tsv").write_text("chrom\tpos\tref\talt\taf\n")
    one = a_newcomer(tmp, results=(tmp / "out", "S"))
    one.s["sites_hg38"] = str(tmp / "sites.tsv")
    held, normals.ProcessPoolExecutor = normals.ProcessPoolExecutor, Serial
    kept, normals.genotypes = normals.genotypes, lambda job: [0, 1, 2] * 300 if "none" in job[0] else [1, 2, 0] * 300
    said = stopped(one.all)
    check("4 another sex: not taken, and no row", "the sex is not the one given" in said and (one.folder / "checks_not_passed.tsv").is_file()
          and not (one.folder / "checks.tsv").exists() and not (one.folder / "normals_cnv.tsv").exists(), said)
    one.a.sex = "female"
    one.check()
    normals.ProcessPoolExecutor, normals.genotypes, basecalling.read = held, kept, held_read
    check("4 passed: the checks stand in their file", [r["said"] for r in normals.table(one.folder / "checks.tsv")] == ["enough", "enough", "as given", "another person"])


class Serial:
    def __init__(self, _n):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_x):
        pass

    def map(self, act, *jobs):
        return [act(*j) for j in zip(*jobs)]


def versions(tmp):
    for n in ("copy_number_v2", "copy_number_v10", "copy_number_v3.part", "lists_v1"):
        (tmp / n).mkdir()
    check("5 the newest", normals.newest(tmp, "copy_number") == (10, tmp / "copy_number_v10") and normals.newest(tmp, "nothing") == (0, None))
    head = "# made up\nchrom\tstart\tend\tref\talt\tgene\tseen_in\tread_in\tclass\tsaid\tcounts\n"
    (tmp / "a.tsv").write_text(head + "chrA\t1\t2\tA\tG\tG1\t1\t1,2\tinherited\tx\tx\nchrA\t5\t6\tA\tG\tG1\t1\t1,2\tinherited\tx\tx\n")
    (tmp / "b.tsv").write_text(head + "chrA\t1\t2\tA\tG\tG1\t1,3\t1,2,3\ttechnical\ty\ty\nchrA\t7\t8\tA\tG\tG1\t3\t1,2,3\tinherited\tx\tx\nchrA\t9\t9\tA\tG\tG1\t3\t1,2,3\tinherited\tx\tx\n")
    check("5 come, gone and of another class", normals.changes(tmp / "a.tsv", tmp / "b.tsv") == (2, 3, 2, 1, 1), normals.changes(tmp / "a.tsv", tmp / "b.tsv"))
    check("5 a list that was not there", normals.changes(tmp / "none.tsv", tmp / "b.tsv") == (0, 3, 3, 0, 0))


def settings(tmp):
    (tmp / "s.tsv").write_text("# made up\nkey\tvalue\n" + "".join(f"{k}\tx\n" for k in normals.SETTINGS[1:]))
    check("6 a setting is missing", "no normals_folder" in stopped(normals.read_settings, tmp / "s.tsv"))


def one_allele(tmp):
    """The table of the stretches is made with every version, and a normal is counted once."""
    asked, kept = [], normals.run

    def told(command, log=None, **more):
        asked.append([str(c) for c in command])
        Path(asked[-1][asked[-1].index("--out") + 1]).write_text("made up " + asked[-1][2])
        return ""
    old, rows = tmp / "one_allele_v1", [dict(number=n, sex=x) for n, x in (("1", "female"), ("2", "male"), ("3", "female"))]
    old.mkdir()
    (old / "normal_1.site_counts.npz").write_text("counted before")
    normals.run = told
    try:
        key = normals.one_allele_version(old, tmp / "one_allele_v2", rows, {n: tmp / n for n in "123"}, dict(one_allele_sites="sites", reference_hg38="ref"), 4)
    finally:
        normals.run = kept
    new = tmp / "one_allele_v2"
    check("8 only the normals that were not counted are counted", [c[c.index("--bam") + 1] for c in asked if c[2] == "count"] == [str(tmp / n / "hg38.cram") for n in "23"], asked)
    check("8 the counts that are there are copied", (new / "normal_1.site_counts.npz").read_text() == "counted before")
    last = asked[-1]
    check("8 the table is made of all of them, in their order, and knows the women", last[2] == "normals" and last[last.index("--women") + 1:last.index("--sites")] == ["1", "3"]
          and [Path(x).name for x in last[last.index("--counts") + 1:last.index("--women")]] == normals.count_names("123"), last)
    check("8 the key is that of the table, and the sums are written", key == normals.md5_of(new / "normals_one_allele.tsv")[:8] and len((new / "MD5SUMS.txt").read_text().splitlines()) == 4)


def main():
    for part in (persons, model, software, room_and_results, versions, settings, one_allele):
        with tempfile.TemporaryDirectory(prefix="normals_") as folder:
            part(Path(folder))
    depth_and_sex()
    processors()
    print(f"{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
