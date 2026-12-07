from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

import pytest

from opengrader.core.app_config import keystore


# --------------------------------------------------------------------------
# The public functions, over the in-memory store every test starts with
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# How app_config uses it
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# macOS: the real `security` tool, against a keychain file made for the test
# --------------------------------------------------------------------------


@pytest.mark.skipif(sys.platform != "darwin", reason="needs the macOS security tool")
def test_the_macos_backend_round_trips_through_a_real_keychain(tmp_path: Path) -> None:
    # A keychain file of its own: `create-keychain` does not add it to the
    # user's keychain list, so the login keychain is never read or written.
    keychain = tmp_path / "test.keychain-db"
    subprocess.run(
        ["/usr/bin/security", "create-keychain", "-p", "test", str(keychain)], check=True
    )
    try:
        backend = keystore._MacBackend()
        backend.keychain = str(keychain)
        keystore.set_backend(backend)
        account = "openai|api.openai.com"
        # Quotes, a backslash, a space and a `$`: everything that could break
        # the command line the key is handed over on.
        awkward = 'sk-a\\b"c d$e'

        assert keystore.status().available
        assert keystore.lookup(account) is None
        keystore.store(account, awkward, label="Opengrader: OpenAI API key")
        assert keystore.lookup(account) == awkward
        keystore.store(account, "sk-replacement")
        assert keystore.lookup(account) == "sk-replacement"
        assert keystore.delete(account) is True
        assert keystore.delete(account) is False
        assert keystore.lookup(account) is None
    finally:
        subprocess.run(
            ["/usr/bin/security", "delete-keychain", str(keychain)], check=False
        )


# --------------------------------------------------------------------------
# Linux: a stand-in `secret-tool` that follows the real one's manual
# --------------------------------------------------------------------------

_SECRET_TOOL = '''\
import json, pathlib, sys

db = pathlib.Path(__file__).with_name("db.json")
data = json.loads(db.read_text()) if db.exists() else {}
command, args = sys.argv[1], sys.argv[2:]
if command == "store":
    assert args[0].startswith("--label="), args
    args = args[1:]
assert args[0::2] == ["service", "account"], args
key = "|".join(args)
if command == "store":
    data[key] = sys.stdin.read()
    db.write_text(json.dumps(data))
elif command == "lookup":
    if key not in data:
        sys.exit(1)
    sys.stdout.write(data[key])
elif command == "clear":
    data.pop(key, None)
    db.write_text(json.dumps(data))
else:
    sys.exit(2)
'''


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a shell script")
def test_the_linux_backend_speaks_secret_tool(tmp_path: Path, monkeypatch) -> None:
    script = tmp_path / "secret_tool.py"
    script.write_text(_SECRET_TOOL, encoding="utf-8")
    tool = tmp_path / "secret-tool"
    # A shell wrapper rather than a `#!python` line: the interpreter's path
    # may hold a space, which a shebang line cannot.
    tool.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/1000/bus")
    keystore.set_backend(keystore._LinuxBackend())
    account = "openai|api.openai.com"

    assert keystore.status().available
    assert keystore.lookup(account) is None
    keystore.store(account, "sk-linux-1")
    assert keystore.lookup(account) == "sk-linux-1"
    assert keystore.delete(account) is True
    assert keystore.delete(account) is False
    assert keystore.lookup(account) is None


# --------------------------------------------------------------------------
# Windows: a stand-in advapi32. This checks our side of the calls — the
# struct we fill in and how we read one back — not Windows itself.
# --------------------------------------------------------------------------
