"""Where each answer is cut from a student's own pages, seen and moved in the browser.

A class folder opened from classic only: the files are the truth there, and
`pages/regions.set_question_cut` changes the file first, then the workspace
is shown the new crops (`folder_session.bring_in_cuts`). In a workspace the
crops come from the assignment's outline instead (its own editor).
"""

from __future__ import annotations

from typing import Callable, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from opengrader.core.concurrency import ConcurrentModificationError
from opengrader.core.pages.freeform import Segment
from opengrader.core.pages.regions import RegionError, page_count, question_cuts, set_question_cut
from opengrader.core.workspace import folder_session
from opengrader.core.workspace.store import Workspace, WorkspaceNotFound
from opengrader.core.workspace.writeback import WriteBackError

# Big enough to draw on a laptop screen, small enough to load at once.
_PAGE_DPI = 110
_NOT_A_FOLDER = (
    "Answers can be placed by hand only in a class folder opened from classic "
    "mode. In a workspace, change the assignment's outline instead."
)


class CutSegment(BaseModel):
    page: int = Field(ge=1)
    # x0, y0, x1, y1 as shares of the page.
    box: tuple[float, float, float, float]


class QuestionCutInfo(BaseModel):
    question_id: str
    segments: list[CutSegment]
    # False: the reader did not find this question's number and showed the
    # pages it must be on; a person should look.
    found: bool
    by: Literal["numbers", "guess", "person", ""]


class AnswerCuts(BaseModel):
    page_count: int
    questions: list[QuestionCutInfo]


class CutUpdate(BaseModel):
    segments: list[CutSegment] = Field(min_length=1, max_length=20)


def add_answer_cut_routes(
    api: APIRouter,
    workspace: Workspace,
    require_assignment: Callable[[str], None],
    require_owner: Callable[[Request, str], object],
) -> None:
    def submission_path(assignment_id: str, submission_id: int):
        require_assignment(assignment_id)
        session = folder_session.load_folder_session(workspace.root)
        if session is None or session.assignment_id != assignment_id:
            raise HTTPException(409, _NOT_A_FOLDER)
        try:
            return folder_session.submission_file(workspace, assignment_id, submission_id)
        except WorkspaceNotFound as exc:
            raise HTTPException(404, str(exc)) from exc
        except WriteBackError as exc:
            raise HTTPException(409, str(exc)) from exc

    def cuts_of(path) -> AnswerCuts:  # noqa: ANN001 - a Path
        return AnswerCuts(
            page_count=page_count(path),
            questions=[
                QuestionCutInfo(
                    question_id=cut.question_id,
                    segments=[CutSegment(page=s.page, box=s.box) for s in cut.segments],
                    found=cut.found,
                    by=cut.by if cut.by in ("numbers", "guess", "person") else "",
                )
                for cut in question_cuts(path)
            ],
        )

    @api.get("/assignments/{assignment_id}/submissions/{submission_id}/cuts")
    def get_cuts(assignment_id: str, submission_id: int) -> AnswerCuts:
        return cuts_of(submission_path(assignment_id, submission_id))

    @api.get(
        "/assignments/{assignment_id}/submissions/{submission_id}/pages/{page}",
        response_class=Response,
        responses={200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}}},
    )
    def page_image(assignment_id: str, submission_id: int, page: int) -> Response:
        import fitz

        from opengrader.core.submissions.student_file import load_student_submission_markdown

        path = submission_path(assignment_id, submission_id)
        source = load_student_submission_markdown(path).source_pdf
        pdf = source if source.startswith("/") else str((path.parent / source).resolve())
        with fitz.open(pdf) as document:
            if not 1 <= page <= document.page_count:
                raise HTTPException(404, f"This paper has no page {page}.")
            png = document[page - 1].get_pixmap(dpi=_PAGE_DPI).tobytes("png")
        return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})

    @api.put("/assignments/{assignment_id}/submissions/{submission_id}/questions/{question_id}/cut")
    def save_cut(
        assignment_id: str,
        submission_id: int,
        question_id: str,
        update: CutUpdate,
        request: Request,
    ) -> AnswerCuts:
        require_owner(request, "move where an answer is cut from")
        with folder_session.folder_lock(workspace.root):
            path = submission_path(assignment_id, submission_id)
            try:
                result = set_question_cut(
                    path, question_id, [Segment(s.page, s.box) for s in update.segments]
                )
            except RegionError as exc:
                raise HTTPException(422, str(exc)) from exc
            except ConcurrentModificationError as exc:
                raise HTTPException(409, f"{exc}; try again.") from exc
            folder_session.bring_in_cuts(
                workspace, assignment_id, submission_id, path, result.questions
            )
            return cuts_of(path)
