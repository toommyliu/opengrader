import json
import os
import statistics
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

OUT = Path(__file__).resolve().parents[2] / "tmp/load-test"
STUDENTS, GRADERS = int(sys.argv[1]), int(sys.argv[2])
folder = OUT / f"c{STUDENTS}-run1"
home = folder / "server-home"

server = subprocess.Popen(
    [sys.executable, "-m", "opengrader", "serve", "--port", "0", "--workspace", str(folder)],
    env={**os.environ, "OPENGRADER_SERVER_HOME": str(home)},
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    for _ in range(150):
        try:
            info = json.loads((home / "run/server.json").read_text())
            headers = {"Authorization": f"Bearer {info['token']}"}
            workspaces = httpx.get(f"{info['url']}/api/workspaces", headers=headers).raise_for_status()
            break
        except (OSError, ValueError, httpx.HTTPError):
            time.sleep(0.2)
    else:
        sys.exit("The Opengrader service did not start.")
    course = f"{info['url']}/courses/{workspaces.json()[0]['id']}"
    client = httpx.Client(headers=headers, timeout=30)
    assignment = client.get(f"{course}/api/assignments").json()[0]["id"]
    submissions = [s["id"] for s in client.get(f"{course}/api/assignments/{assignment}/submissions").json()]
    first = client.get(f"{course}/api/assignments/{assignment}/submissions/{submissions[0]}/answers").json()
    questions = [answer["question"]["id"] for answer in first if answer["question"]["rubric"]][:3]

    def grade(http, question, submission):
        url = f"{course}/api/assignments/{assignment}/submissions/{submission}/answers/{question}"
        started = time.perf_counter()
        answer = http.get(url).raise_for_status().json()
        if answer["response_image_url"]:
            http.get(course + answer["response_image_url"]).raise_for_status()
        opened = time.perf_counter()
        http.put(url, json={
            "request_id": str(uuid.uuid4()),
            "expected_context_revision": answer["context_revision"],
            "expected_revision": answer["revision"],
            "rubric_labels": [answer["question"]["rubric"][0]["label"]],
            "analysis": "",
        }).raise_for_status()
        return (opened - started) * 1000, (time.perf_counter() - opened) * 1000

    def grader(index):
        with httpx.Client(headers=headers, timeout=30) as http:
            return [grade(http, q, s) for q in questions for s in submissions[index::GRADERS]]

    with ThreadPoolExecutor(GRADERS) as pool:
        samples = [sample for chunk in pool.map(grader, range(GRADERS)) for sample in chunk]
finally:
    server.terminate()
    server.wait()


def summary(values):
    ordered = sorted(values)
    return {"n": len(ordered), "p50_ms": round(statistics.median(ordered), 1),
            "p95_ms": round(ordered[int(0.95 * len(ordered)) - 1], 1), "max_ms": round(ordered[-1], 1)}


result = {"students": len(submissions), "questions": questions, "graders": GRADERS,
          "open_answer": summary([opened for opened, _ in samples]),
          "save_grade": summary([saved for _, saved in samples])}
print(json.dumps(result))
with (OUT / "latency.jsonl").open("a") as out:
    out.write(json.dumps(result) + "\n")
