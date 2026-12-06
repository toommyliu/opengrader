import functools
import multiprocessing
import os
import socket
import subprocess

import matplotlib.font_manager  # noqa: F401  Lists system fonts with fc-list the first time it loads on Linux.
import pytest
from fastapi.testclient import TestClient
from textual.app import App

_crossings: set[str] = set()


def _watch(owner, name: str, crossing: str) -> None:
    original = getattr(owner, name)

    @functools.wraps(original)
    def watched(*args, **kwargs):
        _crossings.add(crossing)
        return original(*args, **kwargs)

    setattr(owner, name, watched)


_watch(subprocess.Popen, "__init__", "starts another program")
_watch(os, "system", "starts another program")
_watch(os, "posix_spawn", "starts another program")
_watch(os, "posix_spawnp", "starts another program")
_watch(multiprocessing.Process, "start", "starts another program")
_watch(socket.socket, "connect", "opens a network connection")
_watch(socket.socket, "connect_ex", "opens a network connection")
_watch(App, "run_test", "runs the TUI app")
_watch(TestClient, "request", "calls the web server")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    _crossings.clear()
    return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item, nextitem):
    result = yield
    if _crossings:
        pytest.fail(f"This test {' and '.join(sorted(_crossings))}, so it belongs in tests/integration.", pytrace=False)
    return result
