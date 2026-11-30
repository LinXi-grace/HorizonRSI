"""Prepare an isolated task copy, preserving its original verifier and solution."""
import difflib
import hashlib
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

HARBOR_VERSION = "0.27.0"
TBS_COMMIT = "50cbed2961c727f85e5af38b0e4fb6b00a28eff0"
BUDGETS = (2, 4, 8, 16, 24)
CONDITIONS = ("native", "horizonrsi")
ITERATION_PROMPT = """Treat the available time as a budget for iterative scientific research rather than a single attempt at producing an answer.

When useful, conduct successive research iterations. Use the observations, experimental results, successes, and failures from earlier iterations to inform subsequent research decisions. You may revisit your assumptions, revise your hypotheses, improve your methods, investigate unexpected results, and validate your conclusions.

Maintain useful research notes and experimental records in your workspace so that knowledge acquired during the research process remains available to you, including after context compaction or session transitions.

Use your growing understanding of the problem to improve not only the current solution, but also your subsequent research strategy.

Allocate your time autonomously. Do not perform unnecessary iterations merely to consume the available budget. Ensure that all required deliverables are saved before the deadline."""
CLOCK = ("Your research deadline is supplied at execution start. Use `date -u +%s` "
         "to obtain the current Unix time in seconds. Save required deliverables before "
         "the deadline. You may finish early. Optional research records can be kept under /logs/artifacts/research-notes/.")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_task(checkout, task_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", task_id):
        raise ValueError("Use a task slug without slashes")
    version = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if version != TBS_COMMIT:
        raise ValueError(f"TBS commit {version} does not match {TBS_COMMIT}")
    matches = list((checkout / "tasks").glob("*/*/" + task_id + "/task.toml"))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one task matching {task_id}")
    task = matches[0].parent
    status = subprocess.check_output(["git", "-C", str(checkout), "status", "--porcelain",
                                      "--untracked-files=all", "--ignored", "--", str(task.relative_to(checkout))])
    if status:
        raise ValueError("Upstream task contains local changes or extra files")
    return task


def prepare(source, dest, budget, condition, *, static_network=False):
    if budget <= 0 or condition not in CONDITIONS:
        raise ValueError("Unknown condition or nonpositive budget")
    # Do not follow links from a task onto the host or out of its build context.
    if any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("Review symbolic links before using this task")
    shutil.copytree(source, dest)
    upstream = (source / "instruction.md").read_text()
    text, matches = re.subn(r'(?<=You have )28800(?= seconds to complete this task)|(?<=whole task has a )28,800(?=-second cap)', str(budget), upstream, flags=re.I)
    if not matches:
        text += f"\nYou have {budget} seconds to complete this task.\n"
    text = text.rstrip() + "\n\n" + CLOCK + "\n"
    if condition == "horizonrsi":
        text += "\n" + ITERATION_PROMPT + "\n"
    cfg = (source / "task.toml").read_text()
    def agent_section(match):
        section = match.group()
        section = re.sub(r'(?m)^network_mode\s*=.*$', "", section)
        section = section.replace("[agent]", '[agent]\nnetwork_mode = "no-network"', 1)
        return re.sub(r'(?m)^(timeout_sec\s*=\s*)[0-9.]+', lambda m: m[1]+str(budget), section)
    cfg_new = re.sub(r'(?ms)^\[agent\].*?(?=^\[\[?[a-zA-Z_][\w.\-]*\]\]?[^\S\n]*(?:#.*?\n|$)|\Z)', agent_section, cfg)
    if static_network:
        def offline_section(match):
            block = re.sub(r'(?m)^network_mode\s*=.*$', "", match.group())
            return block.replace(match[1], match[1]+'\nnetwork_mode = "no-network"', 1)
        cfg_new = re.sub(r'(?ms)^(\[environment\]|\[verifier\.environment\]).*?(?=^\[\[?[a-zA-Z_][\w.\-]*\]\]?[^\S\n]*(?:#.*?\n|$)|\Z)', offline_section, cfg_new)
    parsed = tomllib.loads(cfg_new)
    if parsed["agent"]["timeout_sec"] != budget:
        raise ValueError("Unrecognized agent timeout syntax")
    if parsed.get("steps"):
        raise ValueError("V0.1 supports single-step tasks")
    for name, old, new in (("instruction.md", upstream, text), ("task.toml", cfg, cfg_new)):
        (dest / name).write_text(new)
        (dest.parent / (name + ".diff")).write_text("".join(difflib.unified_diff(
            old.splitlines(True), new.splitlines(True), "upstream/"+name, "experiment/"+name)))
    return parsed
