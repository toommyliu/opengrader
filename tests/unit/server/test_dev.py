import sys

import pytest

from opengrader.server import dev
from opengrader.server.workspace.client import exclusive_lock
from opengrader.server.client import ServerInUse
from opengrader.server.home import resolve_data_home


def test_dev_refuses_workspace_in_use_before_starting(tmp_path, monkeypatch):
    source = tmp_path / "opengrader"
    vite = source / "web/node_modules/vite/bin/vite.js"
    vite.parent.mkdir(parents=True)
    vite.touch()
    monkeypatch.setattr(dev, "__file__", str(source / "server/dev.py"))
    monkeypatch.setattr(dev.shutil, "which", lambda name: sys.executable)
    monkeypatch.setattr(dev, "_start_api", lambda *args: pytest.fail("API started"))
    monkeypatch.setattr(dev, "_start_vite", lambda *args: pytest.fail("Vite started"))

    root = tmp_path / "workspace"
    with (
        exclusive_lock(resolve_data_home() / "run/server.lock"),
        pytest.raises(ServerInUse, match="already running"),
    ):
        dev.run_dev(8000, root)
