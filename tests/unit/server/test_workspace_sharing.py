"""A workspace shared with other accounts on the same computer (graders over
SSH): they join the owner's service, are told apart, and may only grade —
a change to someone else's grade becomes a request the owner decides."""

from __future__ import annotations

import os

import pytest


pytestmark = pytest.mark.skipif(os.name == "nt", reason="accounts and groups are POSIX")


def test_a_class_folder_graders_cannot_reach_is_named_with_the_fix(tmp_path):
    import grp

    from opengrader.core.workspace.sharing import sharing_problems

    root = tmp_path / "course"
    (root / ".opengrader").mkdir(parents=True)
    root.chmod(0o700)
    try:
        problems = sharing_problems(root, grp.getgrgid(os.getgid()).gr_name)
    finally:
        root.chmod(0o755)

    assert len(problems) == 1 and "cannot reach" in problems[0]
