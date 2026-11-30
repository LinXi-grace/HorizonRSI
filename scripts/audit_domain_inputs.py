"""Offline audit of the participant files against the frozen benchmark checkout."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from horizonrsi.adapter import resolve_task
from horizonrsi.domain_experience import file_digest, resource_manifest, tasks, verify_pack


def prose(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def inspect(task, resources, checkout):
    pack = resources / task
    fingerprint = verify_pack(task, pack)
    files = resource_manifest(pack)
    # A byte-level screen catches renamed files. Study-specific provenance review
    # separately covers transformations, reused subjects and upstream ancestry.
    target_bytes = set()
    instructions = []
    for target in tasks():
        source = resolve_task(checkout, target)
        target_bytes.update(file_digest(p) for p in source.rglob("*") if p.is_file() and p.stat().st_size >= 128)
        instructions.append(prose((source/"instruction.md").read_text()).split())
    matches = [p for p,info in files.items() if info["sha256"] in target_bytes]
    phrases = set()
    for words in instructions:
        phrases.update(" ".join(words[n:n+18]) for n in range(0,len(words)-17,6))
    suspected = []
    text_count = 0
    for rel in files:
        path = pack/rel
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            text = subprocess.check_output(["pdftotext", "-enc", "UTF-8", str(path), "-"]).decode().lower()
        elif suffix in (".csv", ".tsv"):
            with path.open("rb") as f:
                text = f.readline(16384).decode(errors="replace").lower()
        elif suffix in (".txt", ".html", ".md", ".json", ".py", ".rst") and path.stat().st_size <= 5_000_000:
            text = path.read_text(errors="replace").lower()
        else:
            continue
        text_count += 1
        clean = prose(text)
        if any(name in text for name in tasks()) or "terminal-bench-science" in text or any(s in clean for s in phrases):
            suspected.append(rel)
    if matches or suspected:
        raise ValueError(f"Review possible overlap in {task}: {matches}, {suspected}")
    return dict(task=task, pack_sha256=fingerprint, scanned_files=len(files), scanned_text_pdf_or_table_header=text_count,
                compared_targets=len(instructions), exact_file_matches=matches, flagged_plaintext=suspected)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkout",type=Path,default=Path(".upstream/terminal-bench-science"))
    p.add_argument("--resources",type=Path,default=Path(".runtime/exp02_resources"))
    p.add_argument("--task", choices=tasks(),action="append")
    a=p.parse_args()
    print(json.dumps([inspect(t,a.resources.resolve(),a.checkout.resolve()) for t in a.task or tasks()],indent=2))
