#!/usr/bin/env python3
"""
test_query_variant_services.py

bin/query_variant_services.py against stand-in services started here on the
local machine (the endpoints are parameters). Made-up gene and coordinates.

  1. selected rows are asked; the answers fill the columns
  2. only position and alleles are sent: no request carries the sample label
  3. rows outside the selection read "not queried" in every column, with the
     reason in the status
  4. a second run finds every answer in the cache and sends nothing
  5. --offline with an empty cache: "not assessed", never an empty cell
  6. a service that cannot be reached: "not assessed" with the reason, and
     the other services are still asked
  7. a credential missing from the environment: "not assessed", no request
  8. the credential never appears in the cache, the table or the messages
  9. the list service is matched by coordinates, not by place in the answer
 10. a service that needs a column of an earlier one says so when it is
     missing
 11. no row is removed; no cell of a service column is empty
 12. what each service assumed (transcript, consequence) is a column, and one
     rule flags a difference from the VEP row: a term VEP does not have, or a
     differently written change on the same transcript; another transcript
     alone is named, not flagged; nothing to compare reads "not compared"
"""

import csv
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "query_variant_services.py"
SECRET = "s3cr3t-value-for-the-test"
passed = failed = 0
seen = []


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = unquote(self.path)
        seen.append(("GET", path, dict(self.headers), ""))
        if path.startswith("/vv/hello"):
            return self.reply({"metadata": {"variantvalidator_version": "9.9", "vvta_version": "ta1"}})
        if path.startswith("/vv/VariantValidator/variantvalidator/GRCh38/"):
            q = path.split("/GRCh38/")[1].split("/")[0]
            c, p, r, a = q.split("-")
            return self.reply({"flag": "gene_variant", "metadata": {},
                               f"NM_1.1:c.{p}{r}>{a}": {
                                   "hgvs_transcript_variant": f"NM_1.1:c.{p}{r}>{a}",
                                   "hgvs_predicted_protein_consequence": {"tlr": "NP_1.1:p.(Xaa1Yaa)" if p != "103" else "NP_1.1:p.(Xaa1Zaa)"},
                                   "primary_assembly_loci": {"grch38": {"hgvs_genomic_description": f"NC_T.1:g.{p}{r}>{a}"}},
                                   "gene_symbol": "GENEQ", "variant_exon_number": None,
                                   "validation_warnings": ["w1", "w2"]}})
        if path.startswith("/mobi/api/variant/exists/"):
            g = path.rsplit("/", 1)[1]
            return self.reply({"mobidetails_id": 5, "url": "u"} if "101" in g else {"mobidetails_warning": "absent"})
        if path.startswith("/mobi/api/variant/5/cli"):
            return self.reply({"gene": {"RefSeqTranscript": "NM_1.1"},
                               "nomenclatures": {"cName": "c.101A>G", "pName": "p.Xaa1Yaa"},
                               "positions": {"proteinType": "missense", "proteinTypeSoAccession": "0001583"}})
        if path.startswith("/okb/info"):
            return self.reply({"dataVersion": {"version": "v0.1"}})
        if path.startswith("/okb/annotate/mutations/byGenomicChange"):
            return self.reply({"oncogenic": "Likely Oncogenic", "mutationEffect": {"knownEffect": "Gain-of-function"},
                               "geneExist": True, "variantExist": False, "highestSensitiveLevel": None,
                               "query": ({"consequence": "missense_variant", "canonicalTranscript": "ENST9", "alteration": "X1Y"}
                                         if ",100," in path else
                                         {"consequence": "intron_variant", "canonicalTranscript": "ENST7", "alteration": ""}
                                         if ",101," in path else {"consequence": None, "canonicalTranscript": None}),
                               "dataVersion": "v0.1"})
        self.reply({"error": "no such path"}, 404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        seen.append(("POST", unquote(self.path), dict(self.headers), body))
        asked = json.loads(body)
        # answer in reverse order, and leave out position 102
        out = [{"chr": v["chr"], "pos": v["pos"], "ref": v["ref"], "alt": v["alt"],
                "acmg_classification": f"class_{v['pos']}", "acmg_score": v["pos"] - 100,
                "acmg_criteria": "PM2", "gene_symbol": "GENEQ", "transcript": "NM_1.1",
                "effect": "missense_variant" if v["pos"] != 101 else "missense_variant,splice_region_variant",
                "consequences": [{"transcript": "NM_2.1", "hgvs_c": "c.9A>G"},
                                 {"transcript": "NM_1.1", "hgvs_c": f"c.{v['pos']}A>G", "hgvs_p": "p.Xaa1Yaa"}]}
               for v in reversed(asked) if v["pos"] != 102]
        self.reply({"variants": out})


server = HTTPServer(("127.0.0.1", 0), Handler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{port}"

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "services.tsv").write_text(
        "order\tservice\tprefix\tadapter\tendpoint\tmin_interval_s\tbatch\tcredentials\tneeds_column\n"
        f"1\tVariantValidator\tvv\tvariantvalidator\thttp://127.0.0.1:1/unused\t0\t1\t\t\n"
        f"2\tGeneBe\tgenebe\tgenebe\t{base}/gb\t0\t100\tGENEBE_USER,GENEBE_KEY\t\n"
        f"3\tMobiDetails\tmobidetails\tmobidetails\t{base}/mobi\t0\t1\t\tvv_hgvs_g\n"
        f"4\tOncoKB\toncokb\toncokb\t{base}/okb\t0\t1\tONCOKB_TOKEN\t\n")
    head = ["sample", "chrom", "pos", "ref", "alt", "in_selection", "selection_reason",
            "Feature", "MANE_SELECT", "Consequence", "HGVSc", "HGVSp"]
    rows = [["PATIENT_LABEL_XYZ", "chrT", str(100 + i), "A", "G", "yes", "selected: consequence",
             "ENST9", "NM_1.4", "missense_variant", f"ENST9.2:c.{100 + i}A>G", "ENSP9.1:p.Xaa1Yaa"] for i in range(4)]
    rows.append(["PATIENT_LABEL_XYZ", "chrT", "200", "C", "T", "no", "not selected: consequence outside the selection",
                 "ENST9", "NM_1.4", "intron_variant", "", ""])
    (tmp / "t.tsv").write_text("# a note\n" + "\t".join(head) + "\n" + "\n".join("\t".join(r) for r in rows) + "\n")

    def run(out, cache, extra=(), env_extra=None, endpoint=True):
        env = dict(os.environ)
        for k in ("GENEBE_USER", "GENEBE_KEY", "ONCOKB_TOKEN"):
            env.pop(k, None)
        env.update(env_extra if env_extra is not None else
                   {"GENEBE_USER": "u", "GENEBE_KEY": SECRET, "ONCOKB_TOKEN": SECRET})
        cmd = [sys.executable, str(SCRIPT), "--table", str(tmp / "t.tsv"), "--out", str(tmp / out),
               "--services-table", str(tmp / "services.tsv"), "--cache", str(tmp / cache), "--max-failures", "2"]
        if endpoint:
            cmd += ["--endpoint", f"VariantValidator={base}/vv"]
        p = subprocess.run(cmd + list(extra), capture_output=True, text=True, env=env)
        lines = (tmp / out).read_text().splitlines() if (tmp / out).exists() else []
        body = [l for l in lines if not l.startswith("#")]
        return p, list(csv.DictReader(body, delimiter="\t")), lines

    p, t, lines = run("o1.tsv", "cache")
    check("exit 0", p.returncode == 0, p.stderr[-400:])
    check("no row removed", [r["pos"] for r in t] == ["100", "101", "102", "103", "200"])
    check("endpoint parameter used", t[0]["vv_hgvs_c"] == "NM_1.1:c.100A>G" and t[0]["vv_hgvs_g"] == "NC_T.1:g.100A>G"
          and t[0]["vv_warnings"] == "w1 | w2" and t[0]["vv_version"] == "9.9_ta1", t[0])
    check("answered status", t[0]["vv_status"] == "answered" and t[0]["oncokb_status"] == "answered")
    check("list service matched by coordinates", t[0]["genebe_acmg_classification"] == "class_100" and
          t[3]["genebe_acmg_classification"] == "class_103" and t[1]["genebe_acmg_score"] == "1", [r["genebe_acmg_classification"] for r in t])
    check("variant the list service left out", t[2]["genebe_acmg_classification"] == "not assessed" and
          "gave no answer" in t[2]["genebe_status"], t[2]["genebe_status"])
    check("later service reads the earlier column", t[1]["mobidetails_id"] == "5" and t[0]["mobidetails_id"] == "not in MobiDetails")
    check("fourth service parsed", t[0]["oncokb_oncogenic"] == "Likely Oncogenic" and t[0]["oncokb_mutation_effect"] == "Gain-of-function"
          and t[0]["oncokb_variant_exists"] == "no" and t[0]["oncokb_highest_sensitive_level"] == "none")
    svc_cols = [c for c in t[0] if c.split("_")[0] in ("vv", "genebe", "mobidetails", "oncokb")]
    check("outside the selection: not queried everywhere", all(
        (t[4][c] == "not queried") != c.endswith("_status") for c in svc_cols) and
        t[4]["vv_status"] == "not queried: not in the selection (not selected: consequence outside the selection)", t[4])
    check("no empty cell", all(r[c] != "" for r in t for c in svc_cols))
    check("assumed transcript and consequence shown as given", t[0]["vv_assumed_transcript"] == "NM_1.1" and
          t[0]["vv_assumed_consequence"] == "c.100A>G p.(Xaa1Yaa)" and t[0]["genebe_assumed_consequence"] == "missense_variant"
          and t[0]["oncokb_assumed_transcript"] == "ENST9" and t[0]["oncokb_assumed_consequence"] == "missense_variant (X1Y)"
          and t[1]["mobidetails_assumed_consequence"] == "c.101A>G p.Xaa1Yaa [missense SO:0001583]", t[0])
    check("agreement: no flag, version of the transcript ignored", all(
        t[0][f"{s}_differs_from_vep"] == "no" and t[0][f"{s}_difference"] == "none" for s in ("vv", "genebe", "oncokb")),
        [t[0][f"{s}_difference"] for s in ("vv", "genebe", "oncokb")])
    check("protein change written differently on the same transcript: flag", t[3]["vv_differs_from_vep"] == "yes" and
          "protein change (service p.Xaa1Zaa; VEP p.Xaa1Yaa)" in t[3]["vv_difference"], t[3]["vv_difference"])
    check("a term VEP does not have: flag", t[1]["genebe_differs_from_vep"] == "yes" and
          "consequence (service missense_variant,splice_region_variant; VEP missense_variant)" in t[1]["genebe_difference"],
          t[1]["genebe_difference"])
    check("other transcript and other term: flag names both", t[1]["oncokb_differs_from_vep"] == "yes" and
          "other transcript (service ENST7, VEP ENST9)" in t[1]["oncokb_difference"] and
          "consequence (service intron_variant; VEP missense_variant)" in t[1]["oncokb_difference"], t[1]["oncokb_difference"])
    check("record of the third service compared", t[1]["mobidetails_differs_from_vep"] == "no" and
          t[1]["mobidetails_assumed_transcript"] == "NM_1.1", t[1]["mobidetails_difference"])
    check("nothing stated: not compared, with the reason", t[2]["oncokb_differs_from_vep"] == "not compared" and
          "states no consequence" in t[2]["oncokb_difference"] and t[0]["mobidetails_differs_from_vep"] == "not compared",
          t[2]["oncokb_difference"])
    sent = " ".join(f"{m} {path} {body}" for m, path, h, body in seen)
    check("sample label never sent", "PATIENT_LABEL_XYZ" not in sent and
          not any("PATIENT_LABEL_XYZ" in str(h) for _, _, h, _ in seen))
    check("requests were made", len(seen) >= 10, len(seen))
    everything = p.stderr + p.stdout + "\n".join(lines) + "".join(
        f.read_text() for f in (tmp / "cache").rglob("*.json"))
    check("credential in no file or message", SECRET not in everything)
    check("credential was sent to the service that needs it",
          any(SECRET in str(h.get("Authorization", "")) for _, path, h, _ in seen if path.startswith("/okb")))
    check("cache by service and version", (tmp / "cache" / "VariantValidator" / "9.9_ta1").is_dir() and
          (tmp / "cache" / "OncoKB" / "v0.1").is_dir())
    check("note line added, earlier note kept", lines[0] == "# a note" and "only position and alleles are sent" in lines[1])

    n = len(seen)
    p, t2, _ = run("o2.tsv", "cache")
    asked = [x for x in seen[n:] if "hello" not in x[1] and "info" not in x[1]]
    check("second run answers from the cache", t2[0]["vv_status"] == "answered (from the cache)" and
          t2[0]["vv_hgvs_c"] == t[0]["vv_hgvs_c"] and t2[3]["oncokb_oncogenic"] == "Likely Oncogenic")
    check("second run asks only for what was never answered", len(asked) == 1 and asked[0][0] == "POST", asked)

    n = len(seen)
    p, t3, _ = run("o3.tsv", "cache", extra=["--offline"])
    check("offline: nothing sent, cache read", len(seen) == n and t3[0]["vv_hgvs_c"] == t[0]["vv_hgvs_c"] and
          t3[2]["genebe_status"] == "not assessed: offline and not in the cache", t3[2]["genebe_status"])
    p, t4, _ = run("o4.tsv", "empty_cache", extra=["--offline"])
    check("offline, empty cache: not assessed, never empty", all(
        t4[0][c] == "not assessed" for c in ("vv_hgvs_c", "genebe_acmg_score", "oncokb_oncogenic")) and
        all(r[c] != "" for r in t4 for c in svc_cols) and "needs vv_hgvs_g" in t4[0]["mobidetails_status"], t4[0])

    n = len(seen)
    p, t5, _ = run("o5.tsv", "cache5", endpoint=False)
    check("unreachable service: not assessed with the reason", p.returncode == 0 and
          t5[0]["vv_hgvs_c"] == "not assessed" and "could not be reached" in t5[0]["vv_status"], t5[0]["vv_status"])
    check("the other services are still asked", t5[0]["genebe_acmg_classification"] == "class_100" and
          t5[0]["oncokb_status"] == "answered")
    check("dependent service says what it lacks", t5[0]["mobidetails_id"] == "not queried" and
          "needs vv_hgvs_g" in t5[0]["mobidetails_status"])

    n = len(seen)
    p, t6, _ = run("o6.tsv", "cache6", env_extra={})
    check("missing credential: not assessed, nothing sent to that service",
          t6[0]["oncokb_oncogenic"] == "not assessed" and "no credential in the environment (ONCOKB_TOKEN)" in t6[0]["oncokb_status"]
          and not any(path.startswith(("/okb", "/gb")) for _, path, _, _ in seen[n:]), t6[0]["oncokb_status"])
    check("services without a credential still answer", t6[0]["vv_status"] == "answered")

server.shutdown()
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
