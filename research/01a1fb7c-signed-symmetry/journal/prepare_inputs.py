"""Collect six original AIGs from an existing checkout, verified against the run manifest."""
import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("networks.json").read_bytes())
    revision = subprocess.check_output(["git", "-C", str(args.checkout), "rev-parse", "HEAD"], text=True).strip()
    if revision != manifest["epfl_commit"]:
        parser.error("Check out the EPFL revision recorded in networks.json.")
    inputs = {}
    for name, circuit in manifest["circuits"].items():
        filename = name + ".aig"
        for candidate in args.checkout.rglob(filename):
            data = candidate.read_bytes()
            if sha256(data).hexdigest() == circuit["input_sha256"]:
                inputs[filename] = data
                break
        else:
            parser.error("Could not find the recorded original " + filename)
    args.destination.mkdir(parents=True, exist_ok=True)
    for filename, data in inputs.items():
        dest = args.destination / filename
        if dest.exists() and dest.read_bytes() != data:
            parser.error("Conflicting input at " + str(dest))
    for filename, data in inputs.items():
        (args.destination / filename).write_bytes(data)
    (args.destination / "commit.txt").write_text(revision + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
