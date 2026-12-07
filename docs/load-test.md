# Load test

How long Opengrader takes to process and grade a whole class, and how much memory it uses while doing it.

## Setup

- Machine: Apple M4 Pro, 14 cores, 48 GB of memory, macOS, Tesseract 5.5.2.
- Classes of 100 students (300 pages) and 500 students (1,500 pages), built by `scripts/load-test/make_class.py` from `samples/cs146-quiz1`, a real 3-page quiz scanned for 2 students. Every copied page is tilted by up to 0.25° and brightened or darkened by up to 3%, then saved as a new JPEG. No two pages are identical, so no cache can skip work.
- Processing: `opengrader run --no-llm --auto-grade --split find-starts --force`, timed stage by stage. Memory is the macOS `footprint` of the whole process tree, sampled every second. `--force` is there because the scan check raises false alarms on these pages (see Findings).
- Grading: `scripts/load-test/grading_latency.py` starts `opengrader serve` on the 500-student class and grades 3 questions for every student the way the web app does: load the answer and its cropped image, then save a rubric item. It runs once with 1 grader and once with 4 graders at the same time.

## Results

| Metric | Target | Actual | Met? |
| --- | --- | --- | --- |
| p95 time to open an answer and save a grade in the web app (500 students) | < 100 ms | 1 grader: open 5 ms, save 3 ms. 4 graders: open 12 ms, save 8 ms | Yes |
| Processing time per exam (500-exam class) | < 10 s | 1.9 s (946 s for 500 exams) | Yes |
| Time to split a 100-student scan (300 pages) | ≤ 60 s | 36 to 37 s | Yes |
| Full processing round, 100 students (scan check through auto-grade) | < 5 min | 3.2 to 3.5 min | Yes |
| Peak memory (500-exam class) | < 8 GB | 10.0 GB | No |

### Processing time by stage

| Stage | 100 students (3 runs) | 500 students (1 run) |
| --- | --- | --- |
| Scan check | 136 to 154 s | 673 s |
| Split | 36 to 37 s | 183 s |
| Extract | 17 to 19 s | 81 s |
| Auto-grade | 0.1 s | 0.5 s |
| Total | 192 to 213 s | 946 s |

Two of the 100-student runs took 192 s. The third took 213 s, and 18 s of the difference was in the scan check. Extracting one student's paper took 1.3 s at the median and 1.4 to 1.7 s at p95, with 14 papers extracted at a time. Every question on this quiz is free response, so without AI the auto-grade stage has nothing to score.

### Peak memory by stage

| Stage | 100 students | 500 students |
| --- | --- | --- |
| Scan check | 2.0 GB | 2.0 GB |
| Split | 4.0 GB | 5.2 GB |
| Extract (main process + 14 workers) | 9.6 GB (3.7 GB main) | 10.0 GB (4.0 GB main) |
| Auto-grade | 3.8 GB | 4.2 GB |

### Grading in the web app

| Graders | Requests | Open answer p50 / p95 / max | Save grade p50 / p95 / max |
| --- | --- | --- | --- |
| 1 | 1,500 | 4 / 5 / 67 ms | 3 / 3 / 65 ms |
| 4 at once | 1,500 | 7 / 12 / 74 ms | 4 / 8 / 72 ms |

## Findings

- Processing time grows in line with class size: 192 s for 100 students, 946 s for 500.
- The scan check is 70% of the processing time because it reads one page at a time on one core. On the 300-page scan it used 147 s of CPU in 139 s of wall time on a 14-core machine. Extraction runs 14 workers and takes 17 s for the same class.
- Memory peaks at 10 GB during extraction: about 4 GB in the main process plus about 440 MB per worker. The main process grows during the split, from 4.0 GB at 100 students to 5.2 GB at 500.
- The scan check flagged 9% of these clean pages as rotated 180° or out of order (28 of 300 pages, 146 of 1,500). Without `--force` that stops the run and asks the grader to fix a scan that is fine. Every one of the 500 students was still split into the right three pages.
- Opening an answer and saving a grade stay far under 100 ms with 500 students and 4 graders at once.

## Limits

- One machine. Fewer cores means fewer extraction workers: slower extraction and less memory.
- No AI. Reading handwriting or suggesting grades with a local model changes every number.
- Every student is a copy of one of the 2 students in the sample, so handwriting variety is not tested.
- The 500-student class ran once.

## Running it

```bash
scripts/load-test/run.sh
```

It runs the 100-student class 3 times, the 500-student class once, then the grading test with 1 and 4 graders. It needs macOS for `footprint` and takes about 40 minutes on the machine above. Class folders and results go to `tmp/load-test/`: `results.jsonl` has one line per processing run, `latency.jsonl` one line per grading run.
