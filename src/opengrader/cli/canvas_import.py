"""Turn a Canvas "Download Submissions" zip (or its folder) into one PDF per student."""

from __future__ import annotations

import json
import sys
from typing import Callable

import click

from opengrader.cli import CONTEXT_SETTINGS
from opengrader.core.submissions.canvas_download import (
    CanvasImportError,
    CanvasImportReport,
    import_canvas_download,
)

EPILOG = """\
\b
Examples:
  opengrader canvas-import --input submissions.zip --output student-pdfs/
  opengrader canvas-import --input submissions/ --output student-pdfs/ --json

\b
What it does:
  In Canvas, open the assignment and choose "Download Submissions". Canvas
  gives a zip with every student's uploads, each named after the student.
  This writes one PDF per student: a student's several files are joined in
  order, and photos are straightened. Word files and text entries cannot be
  graded from a picture of the page, so they are listed instead.

\b
  `opengrader run` does this by itself when the class folder holds the zip
  (or the folder it unzips to), so this command is only needed by hand.
"""


def _report_dict(report: CanvasImportReport) -> dict[str, object]:
    return {
        "source": str(report.source),
        "output_dir": str(report.output_dir),
        "students": [
            {
                "pdf": str(item.output_pdf),
                "canvas_name": item.canvas.name_key,
                "canvas_user_id": item.canvas.user_id,
                "late": item.canvas.late,
                "uploads": list(item.uploads),
                "photos": item.photos,
            }
            for item in report.students
        ],
        "skipped": [{"file": item.filename, "reason": item.reason} for item in report.skipped],
        "removed": list(report.removed),
        "reused": report.reused,
    }


def print_report(report: CanvasImportReport, write: Callable[[str], None] = print) -> None:
    write(report.summary())
    for item in report.joined:
        write(f"  joined {len(item.uploads)} uploads into {item.output_pdf.name}")
    for item in report.skipped:
        write(f"  skipped {item.filename}: {item.reason}")
    for name in report.removed:
        write(f"  removed {name}: no longer in the Canvas download")


@click.command("canvas-import", context_settings=CONTEXT_SETTINGS, epilog=EPILOG)
@click.option("--input", "input_path", required=True, metavar="PATH", help="The Canvas zip, or the folder it unzipped to.")
@click.option("--output", "output_dir", required=True, metavar="DIR", help="Where to write one PDF per student.")
@click.option("--json", "as_json", is_flag=True, help="Print the report as JSON.")
def command(input_path: str, output_dir: str, as_json: bool) -> None:
    """Turn a Canvas "Download Submissions" zip into one PDF per student."""
    _run(input_path, output_dir, as_json=as_json)


def run_cli(argv: list[str], *, status_callback: Callable[[str], None] | None = None) -> CanvasImportReport:
    """The command, called by the pipeline with its argv; `status_callback`
    receives the progress and the report instead of stdout."""
    with command.make_context("canvas-import", list(argv)) as context:
        options = context.params
    return _run(
        options["input_path"],
        options["output_dir"],
        as_json=options["as_json"] and status_callback is None,
        status_callback=status_callback,
    )


def _run(
    input_path: str,
    output_dir: str,
    *,
    as_json: bool,
    status_callback: Callable[[str], None] | None = None,
) -> CanvasImportReport:
    try:
        report = import_canvas_download(input_path, output_dir, progress_callback=status_callback)
    except CanvasImportError as exc:
        raise click.ClickException(str(exc)) from None
    if as_json:
        json.dump(_report_dict(report), sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print_report(report, status_callback or print)
    return report
