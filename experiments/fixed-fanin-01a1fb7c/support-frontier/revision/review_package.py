"""Build the anonymous offline referee supplement from the frozen records and EPFL input AIGs."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from application import Aig, DESIGNS
from run import digest
from workload import packed_network, patterns


def cut_panels(net, name, cases):
    """Compute boundary words on the original AIG, packing old words below new words."""
    calibration = packed_network(net, patterns(name, net.inputs, "calibration", 4, 512), 4096)
    field = (1 << 512) - 1
    for case in cases:
        columns = [calibration[i] for i in case["leaves"]]
        case["panels"] = []
        for j in range(4):
            base = 512 * j
            case["panels"].append([hex(((v >> base) & field) | (((v >> (2048 + base)) & field) << 512)) for v in columns])
    del calibration
    for j in range(8):
        held = packed_network(net, patterns(name, net.inputs, f"validation-{j}", 1, 1024), 2048)
        for case in cases:
            case["panels"].append([hex(held[i]) for i in case["leaves"]])


def package(inputs, target):
    evidence = HERE / "evidence"
    by_name = defaultdict(list)
    selection = json.loads((evidence/"cuts"/"selection.json").read_bytes())
    for name, roots in selection["chosen"].items():
        for root in roots:
            raw = json.loads((evidence/"cuts"/f"{name}-{root}.json").read_bytes())
            keys = ("name", "root", "width", "leaves", "truth", "arrivals", "deadline", "source_sha256",
                    "cap_s", "generic_complete", "arms")
            by_name[name].append({k: raw[k] for k in keys})
    for group, names in DESIGNS.items():
        for name in names.split():
            if name in by_name:
                path = inputs / group / (name + ".aig")
                assert all(digest(path) == case["source_sha256"] for case in by_name[name])
                cut_panels(Aig.read(path), name, by_name[name])
    cuts = [case for cases in by_name.values() for case in cases]
    designs = []
    for suite in ("epfl", "iscas85"):
        for path in sorted((evidence/suite).glob("*.json")):
            raw = json.loads(path.read_bytes())
            arms = raw["post"]["arms"]
            designs.append(dict(design=raw["design"], suite=suite, source_sha256=raw["source_sha256"],
                                git_revision=raw["git_revision"], verilog_sha256=raw.get("verilog_sha256"),
                                pre=raw["pre"]["panels"], post=raw["post"]["panels"],
                                areas=[a["gates"] for a in arms], depths=[a["depth"] for a in arms],
                                cec_recorded=["Networks are equivalent" in a["cec"]["output"] for a in arms]))
    data = dict(revision="d5685d7e38b5d1cdfef16fa7fdeb9a76cf76629e", populations=selection["widths"],
                cuts=cuts, designs=designs)
    with ZipFile(target, "x", ZIP_DEFLATED) as archive:
        archive.writestr("records.json", json.dumps(data, separators=(",", ":")))
        for filename in ("review_verify.py", "generic.py", "balance.py"):
            archive.write(HERE/filename, filename)
        archive.write(HERE/"REVIEW_ARTIFACT.md", "README.md")
        archive.write(HERE/"FULL_REPLAY.md", "full/README.md")
        study = HERE.parent
        project = study.parents[2]
        for filename in ("application.py", "workload.py", "audit.py", "run.py", "crosscheck.py",
                         "verify_pareto.py", "synthesize.py", "correlated.py"):
            archive.write(study/filename, "full/experiments/study/frontier/" + filename)
        for filename in ("cuts.py", "whole.py", "generic.py"):
            archive.write(HERE/filename, "full/experiments/study/frontier/revision/" + filename)
        archive.write(study.parent/"build.py", "full/experiments/study/build.py")
        for filename in ("sources.json", "THIRD_PARTY_NOTICES.md", "tools/prepare.py", "tools/windows.mk",
                         "tools/build_variant.py", "tools/joint_trail.h", "tools/repeat_0189.py",
                         "tools/run_case.py", "tools/witness.py", "variants/compositions.patch",
                         "variants/support.patch", "variants/joint-trail.patch", "variants/sat-trail.patch"):
            archive.write(project/filename, "full/" + filename)
        for path in sorted((project/"licenses").iterdir()):
            if path.is_file():
                archive.write(path, "full/licenses/" + path.name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("epfl", type=Path)
    cli.add_argument("zipfile", type=Path)
    args = cli.parse_args()
    package(args.epfl, args.zipfile)
