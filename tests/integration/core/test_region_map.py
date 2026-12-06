from __future__ import annotations

from pathlib import Path


from opengrader.core.region_map import (
    verify_region_map,
)
from unit.core.test_region_map import assignment


def test_proposal_returns_a_map_bound_to_the_assignment(assignment: Path) -> None:
    proposal = __import__(
        "opengrader.core.region_map", fromlist=["propose_region_map"]
    ).propose_region_map(assignment, dpi=100)

    assert verify_region_map(proposal.region_map, assignment).ok
    assert proposal.region_map.source_pages == 2
    for question in proposal.region_map.questions:
        assert question.confidence is not None
