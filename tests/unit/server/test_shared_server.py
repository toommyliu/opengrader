import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from opengrader.core.workspace.models import CourseDetails
from opengrader.core.workspace.store import Workspace
from opengrader.server.app import create_app
from opengrader.server.home import resolve_data_home
from opengrader.server.registry import WorkspaceRegistry, folder_name


def test_server_home_does_not_use_launcher_override(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENGRADER_SERVER_HOME")
    monkeypatch.setenv("OPENGRADER_HOME", str(tmp_path / "checkout"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert resolve_data_home() == tmp_path / ".opengrader"
    monkeypatch.setenv("OPENGRADER_SERVER_HOME", str(tmp_path / "hosted"))
    assert resolve_data_home() == tmp_path / "hosted"


def test_creation_registration_and_recent_order_survive_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "opengrader.server.registry.default_workspaces_dir",
        lambda: tmp_path / "Opengrader",
    )
    registry = WorkspaceRegistry(tmp_path / "server")
    created = registry.create(
        CourseDetails(number="CS101", name="Intro", term="fall", year=2026)
    )
    existing = Workspace.create(tmp_path / "course-on-disk")
    registered = registry.register(existing.root, CourseDetails(number="CS201"))
    assert created.path == str(tmp_path / "Opengrader/cs101-fall-2026")
    assert registered.path == str(existing.root)
    registry.opened(registered.id)
    registry.opened(created.id)
    reopened = WorkspaceRegistry(registry.home)
    assert reopened.id == registry.id
    assert [item.id for item in reopened.list()] == [created.id, registered.id]
    assert reopened.get(created.id).last_opened is not None
    assert reopened.register(existing.root).number == "CS201"


def test_registry_upgrade_moves_course_details_into_course_folders(tmp_path):
    import sqlite3

    workspace = Workspace.create(tmp_path / "data")
    offline = Workspace.create(tmp_path / "offline")
    home = tmp_path / "server"
    home.mkdir()
    with sqlite3.connect(home / "registry.sqlite3") as db:
        db.executescript("""
            CREATE TABLE instance (id TEXT NOT NULL);
            INSERT INTO instance VALUES ('server');
            CREATE TABLE workspaces (
                id TEXT PRIMARY KEY, name TEXT NOT NULL,
                path TEXT NOT NULL UNIQUE, last_opened TEXT
            );
        """)
        db.execute(
            "INSERT INTO workspaces VALUES (?, 'CMPE 195', ?, NULL)",
            (workspace.info().id, str(workspace.root)),
        )
        db.execute(
            "INSERT INTO workspaces VALUES (?, 'CS 146', ?, '2026-10-01')",
            (offline.info().id, str(offline.root)),
        )
    db.close()
    offline_id = offline.info().id
    shutil.move(offline.root, tmp_path / "unplugged")
    registry = WorkspaceRegistry(home)
    assert registry.id == "server"
    assert registry.get(workspace.info().id).course == CourseDetails(number="CMPE 195")
    assert Workspace(workspace.root).info().course == CourseDetails(number="CMPE 195")
    assert registry.get(offline_id).number == "offline"

    shutil.move(tmp_path / "unplugged", offline.root)
    assert WorkspaceRegistry(home).get(offline_id).number == "CS 146"
    assert [item.number for item in WorkspaceRegistry(home).list()] == ["CS 146", "CMPE 195"]

    moved = tmp_path / "moved"
    shutil.move(workspace.root, moved)
    assert WorkspaceRegistry(tmp_path / "other").register(moved).number == "CMPE 195"


def test_registry_concurrent_registration_and_duplicate_copies(tmp_path):
    workspace = Workspace.create(tmp_path / "data")
    home = tmp_path / "server"
    with ThreadPoolExecutor(max_workers=4) as pool:
        items = list(
            pool.map(
                lambda _: WorkspaceRegistry(home).register(workspace.root), range(4)
            )
        )
    assert len({item.id for item in items}) == 1
    registry = WorkspaceRegistry(home)
    copied = tmp_path / "copy"
    shutil.copytree(workspace.root, copied)
    with pytest.raises(ValueError, match="Another copy"):
        registry.register(copied)
    shutil.rmtree(workspace.root)
    assert registry.register(copied).path == str(copied)
    assert len(registry.list()) == 1


def test_course_folder_names_are_safe_on_every_platform():
    assert (
        folder_name(CourseDetails(number="C/C++: Intro", term="spring", year=2026))
        == "c-c-intro-spring-2026"
    )
    assert folder_name(CourseDetails(number="CS 101.")) == "cs-101"
    for number in ["..", "CON", "lpt1", "日本語"]:
        assert folder_name(CourseDetails(number=number)) == "course"


def test_server_configuration_is_independent_of_cwd(tmp_path, monkeypatch):
    home = tmp_path / "server"
    home.mkdir()
    (home / "server.env").write_text("OPENGRADER_GOOGLE_DOMAIN=example.edu\n")
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    (cwd / ".env").write_text("OPENGRADER_AUTH_ENABLED=invalid-boolean\n")
    monkeypatch.chdir(cwd)
    app = create_app(home, process_jobs=False)
    assert app.state.workspaces.settings.google_domain == "example.edu"
    assert not app.state.workspaces.settings.auth_enabled
