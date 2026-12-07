#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
rm -rf tmp/load-test
for run in 1 2 3; do
    uv run --with psutil python scripts/load-test/bench.py 100 "$run"
done
uv run --with psutil python scripts/load-test/bench.py 500 1
for graders in 1 4; do
    uv run python scripts/load-test/grading_latency.py 500 "$graders"
done
