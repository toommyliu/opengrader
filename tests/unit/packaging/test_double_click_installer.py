"""The double-click installers at the top of the checkout.

They exist so someone who has never opened a terminal can install the desktop
app: `Install Opengrader (Mac).command` and `Install Opengrader (Windows).bat`
only find the folder they sit in and hand over to `packaging/install.*`.
"""

from __future__ import annotations
from integration.packaging.test_double_click_installer import REPO_ROOT


WINDOWS_INSTALLER = "Install Opengrader (Windows).bat"


def test_the_windows_installer_hands_over_to_the_real_one() -> None:
    raw = (REPO_ROOT / WINDOWS_INSTALLER).read_bytes()
    text = raw.decode("ascii")

    # cmd.exe misreads batch files with bare LF line endings.
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert r'-File "%~dp0packaging\install.ps1" %*' in text
    assert (REPO_ROOT / "packaging" / "install.ps1").is_file()
    assert "-ExecutionPolicy Bypass" in text
