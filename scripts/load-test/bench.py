import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil

from make_class import PAGES_PER_STUDENT, make_class

OUT = Path(__file__).resolve().parents[2] / "tmp/load-test"
STUDENTS, RUN = int(sys.argv[1]), int(sys.argv[2])
MIB = {"KB": 1 / 1024, "MB": 1, "GB": 1024}

folder = OUT / f"c{STUDENTS}-run{RUN}"
shutil.rmtree(folder, ignore_errors=True)
make_class(folder, STUDENTS)
log_path = folder / "run.log"
env = {**os.environ, "OPENGRADER_SERVER_HOME": str(folder / "server-home")}


def footprint(pids):
    out = subprocess.run(["footprint", *map(str, pids)], capture_output=True, text=True).stdout
    main = re.search(rf"\[{pids[0]}\]: 64-bit\s+Footprint: ([\d.]+) (KB|MB|GB)", out)
    total = re.search(r"^Summary Footprint: ([\d.]+) (KB|MB|GB)", out, re.M) or main
    if main:
        return float(main[1]) * MIB[main[2]], float(total[1]) * MIB[total[2]]


started = time.monotonic()
process = psutil.Popen(
    [sys.executable, "-m", "opengrader", "run", str(folder), "--no-llm", "--auto-grade",
     "--split", "find-starts", "--force"],
    stdout=log_path.open("w"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env,
)
memory = {}
while process.poll() is None:
    try:
        tree = [process.pid, *(child.pid for child in process.children(recursive=True))]
    except psutil.Error:
        break
    stages = re.findall(r"^▸ (\S+)", log_path.read_text(), re.M)
    if sizes := footprint(tree):
        peak = memory.setdefault(stages[-1] if stages else "start", {"main_mib": 0, "total_mib": 0})
        peak["main_mib"] = max(peak["main_mib"], round(sizes[0]))
        peak["total_mib"] = max(peak["total_mib"], round(sizes[1]))
    time.sleep(1)
elapsed = time.monotonic() - started

server = json.loads((folder / "server-home/run/server.json").read_text())
httpx.post(f"{server['url']}/api/shutdown", headers={"Authorization": f"Bearer {server['token']}"})

text = log_path.read_text()
stage_s, stage = {}, None
for line in text.splitlines():
    if line.startswith("▸ "):
        stage = line[2:].strip()
    elif stage and (match := re.match(r"^  [✓●] .*\((\d+\.\d+)s\)$", line)):
        stage_s[stage] = float(match[1])
        stage = None
splits = re.findall(r"^\s+- submission-(\d+): scan pages ([\d, ]+)$", text, re.M)
expected = lambda n: [PAGES_PER_STUDENT * (n - 1) + i for i in range(1, PAGES_PER_STUDENT + 1)]
result = {
    "students": STUDENTS, "pages": STUDENTS * PAGES_PER_STUDENT, "run": RUN, "exit": process.returncode,
    "total_s": round(elapsed, 1), "stage_s": stage_s,
    "peak_memory_mib": memory,
    "splits": len(splits),
    "splits_wrong": sum(list(map(int, pages.split(", "))) != expected(int(n)) for n, pages in splits),
    "submissions": len(list((folder / "submissions").glob("*/*.submission.md"))),
    "graded": text.count("Successfully graded"),
    "high_findings": int(m[1]) if (m := re.search(r"checked — (\d+) high", text)) else 0,
    "extract_per_file_s": sorted(
        float(s) for s in re.findall(r"^\s+\[\d+/\d+\] \S+\.pdf \((\d+\.\d+)s\)", text, re.M)),
}
print(json.dumps(result))
with (OUT / "results.jsonl").open("a") as out:
    out.write(json.dumps(result) + "\n")
