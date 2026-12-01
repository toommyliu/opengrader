"""Grading and rubric-drafting prompts never carry a student's identity."""

import json

from opengrader.core.grading.draft_grades import draft_grades_for_groups
from opengrader.core.grading.llm_grader import RubricChoice
from opengrader.core.grading.rubric_draft import (
    RubricDraftRequest,
    SampleAnswer,
    build_rubric_draft_prompt,
)
from opengrader.core.identity_scrub import IdentityScrubber
from opengrader.core.submissions.answer_groups import AnswerGroup

ROSTER = [("Ada Lovelace", "424242"), ("Sam Lee", "777001")]
RUBRIC = [RubricChoice("Correct", 0.0, "correct", "exclusive")]


def test_draft_grades_prompts_are_scrubbed_and_groups_untouched() -> None:
    prompts: list[str] = []

    def generate(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps({"rubric_labels": ["Correct"], "confidence": 0.9})

    text = "Lovelace here, ask Sam Lee 777001"
    group = AnswerGroup("k", ("s1",), text, "free_response")  # type: ignore[arg-type]
    result = draft_grades_for_groups(
        [group],
        prompt="Q",
        expected_answers=[],
        rubric_options=RUBRIC,
        possible_points=1.0,
        generate=generate,
        min_confidence=0.5,
        identities=IdentityScrubber(ROSTER),
        member_identities={"s1": ROSTER[0]},
    )
    assert len(result.applied) == 1
    for leaked in ("Lovelace", "Sam Lee", "777001"):
        assert leaked not in prompts[0]
    assert group.sample_response_text == text


def test_rubric_draft_prompt_scrubs_every_sample() -> None:
    request = RubricDraftRequest(
        "q1",
        "Q",
        (),
        5.0,
        (SampleAnswer("Ada Lovelace 424242 forgot it", 1), SampleAnswer("Sam Lee 777001", 2)),
    )
    prompt = build_rubric_draft_prompt(
        request, scrub=IdentityScrubber(ROSTER).for_students([])
    )
    for leaked in ("Ada Lovelace", "424242", "Sam Lee", "777001"):
        assert leaked not in prompt
    assert "forgot it" in prompt
