import json
import os
import stat
import time
from pathlib import Path

import pytest

from opengrader.core import browser_app
from opengrader.core.browser_app import BrowserPreferences, ToolStatus, WebBuildError


def _web_sources(root: Path) -> Path:
    root.mkdir(parents=True)
    (root / "package.json").write_text("{}")
    (root / "package-lock.json").write_text('{"lockfileVersion": 3}')
    return root


def _tool(bin_dir: Path, name: str, body: str) -> Path:
    bin_dir.mkdir(exist_ok=True)
    path = bin_dir / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


@pytest.fixture
def only_these_tools(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    """PATH holds nothing but the fake tools a test puts in it."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setattr(browser_app, "_EXTRA_TOOL_DIRS", ())
    return bin_dir


def test_the_browser_app_is_off_until_the_user_opts_in() -> None:
    assert browser_app.load_browser_preferences() == BrowserPreferences()
    assert not browser_app.load_browser_preferences().enabled


def test_preferences_round_trip_and_survive_a_malformed_file(tmp_path) -> None:  # noqa: ANN001
    store = tmp_path / "browser.json"
    browser_app.save_browser_preferences(
        BrowserPreferences(enabled=True, last_workspace="/courses/cs101"), store
    )
    assert browser_app.load_browser_preferences(store) == BrowserPreferences(
        enabled=True, last_workspace="/courses/cs101"
    )

    store.write_text("{not json")
    assert browser_app.load_browser_preferences(store) == BrowserPreferences()
    store.write_text('{"enabled": "yes"}')
    assert not browser_app.load_browser_preferences(store).enabled


def test_the_preferences_live_beside_the_ai_settings() -> None:
    from opengrader.core.app_config import settings_path

    assert browser_app.browser_preferences_path().parent == settings_path().parent


def test_the_web_sources_are_the_folder_the_service_serves_from() -> None:
    import opengrader.server.workspace.app as service_app

    assert browser_app.web_source_dir() == Path(service_app.__file__).parents[2] / "web"


def test_dist_ready_and_buildable_are_read_from_the_folder(tmp_path) -> None:  # noqa: ANN001
    source = tmp_path / "web"
    assert not browser_app.web_buildable(source)
    _web_sources(source)
    assert browser_app.web_buildable(source)
    assert not browser_app.web_dist_ready(source)
    (source / "dist").mkdir()
    (source / "dist" / "index.html").write_text("<html></html>")
    assert browser_app.web_dist_ready(source)


def test_npm_command_is_found_on_path(only_these_tools) -> None:  # noqa: ANN001
    assert browser_app.npm_command() is None
    npm = _tool(only_these_tools, "npm", "exit 0\n")
    assert browser_app.npm_command() == [str(npm)]


def test_no_npm_says_what_to_install(tmp_path, only_these_tools) -> None:  # noqa: ANN001
    source = _web_sources(tmp_path / "web")
    with pytest.raises(WebBuildError, match="Node.js"):
        browser_app.build_web(source, log=tmp_path / "build.log")


def test_a_copy_without_sources_is_refused(tmp_path) -> None:  # noqa: ANN001
    with pytest.raises(WebBuildError, match="no browser app sources"):
        browser_app.build_web(tmp_path / "missing", log=tmp_path / "build.log")


# -- stale detection ------------------------------------------------------


def test_fingerprint_changes_with_a_source_file_and_ignores_node_modules_and_dist(
    tmp_path,  # noqa: ANN001
) -> None:
    source = _web_sources(tmp_path / "web")
    (source / "src").mkdir()
    (source / "src" / "main.tsx").write_text("console.log('a')")

    before = browser_app.source_fingerprint(source)
    assert before == browser_app.source_fingerprint(source)  # deterministic

    (source / "src" / "main.tsx").write_text("console.log('b')")
    after_edit = browser_app.source_fingerprint(source)
    assert after_edit != before

    (source / "node_modules" / "pkg").mkdir(parents=True)
    (source / "node_modules" / "pkg" / "index.js").write_text("module.exports = {}")
    (source / "dist").mkdir()
    (source / "dist" / "index.html").write_text("<html></html>")
    assert browser_app.source_fingerprint(source) == after_edit


def test_dist_state_is_missing_without_an_index_html(tmp_path) -> None:  # noqa: ANN001
    source = _web_sources(tmp_path / "web")
    assert browser_app.web_dist_state(source) == "missing"


def test_dist_state_follows_a_matching_or_mismatched_stamp(tmp_path) -> None:  # noqa: ANN001
    source = _web_sources(tmp_path / "web")
    dist = source / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html></html>")

    (dist / browser_app.BUILD_STAMP_FILENAME).write_text(
        json.dumps({"version": 1, "fingerprint": browser_app.source_fingerprint(source)})
    )
    assert browser_app.web_dist_state(source) == "ready"

    (dist / browser_app.BUILD_STAMP_FILENAME).write_text(
        json.dumps({"version": 1, "fingerprint": "not-the-real-one"})
    )
    assert browser_app.web_dist_state(source) == "stale"


def test_dist_state_falls_back_to_mtimes_with_no_stamp(tmp_path) -> None:  # noqa: ANN001
    source = _web_sources(tmp_path / "web")
    dist = source / "dist"
    dist.mkdir()
    index_html = dist / "index.html"
    index_html.write_text("<html></html>")

    now = time.time()
    os.utime(source / "package.json", (now - 10, now - 10))
    os.utime(index_html, (now, now))
    assert browser_app.web_dist_state(source) == "ready"

    os.utime(source / "package.json", (now + 10, now + 10))
    assert browser_app.web_dist_state(source) == "stale"


# -- tool_status ------------------------------------------------------------


def test_tool_status_is_none_when_nothing_is_installed(only_these_tools) -> None:  # noqa: ANN001
    assert browser_app.tool_status() == ToolStatus(node=None, npm=None)


# -- installing Node.js ----------------------------------------------


def test_missing_tools_name_the_formulae_that_supply_them() -> None:
    node = browser_app.ToolInfo(path="/bin/node", version="v22")
    npm = browser_app.ToolInfo(path="/bin/npm", version="10")

    assert browser_app.missing_tool_formulae(ToolStatus(None, None)) == ("node",)
    assert browser_app.missing_tool_formulae(ToolStatus(node, None)) == ("node",)
    assert browser_app.missing_tool_formulae(ToolStatus(None, npm)) == ("node",)
    assert browser_app.missing_tool_formulae(ToolStatus(node, npm)) == ()


def test_the_install_log_lives_beside_the_build_log() -> None:
    assert browser_app.install_log_path().parent == browser_app.build_log_path().parent
    assert browser_app.install_log_path() != browser_app.build_log_path()
