"""Telling accounts apart on a shared computer, and what a grader is told
when a workspace cannot be joined."""

from __future__ import annotations

import json

import pytest

from opengrader.server.workspace.client import WorkspaceNotShared, join_workspace
from unit.server.test_peer_and_join import others


def test_a_note_left_by_a_server_that_stopped(others):
    (others / ".opengrader" / "connection.json").write_text(json.dumps({
        "url": "http://127.0.0.1:9/courses/x", "pid": 1, "workspace_id": "x",
        "token": "t", "owner": "alice",
    }))

    with pytest.raises(WorkspaceNotShared, match="alice's Opengrader is not running"):
        join_workspace(others)
