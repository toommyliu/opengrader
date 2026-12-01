"""*Set up Homebrew…* — what Homebrew is, then a hand-off to Terminal.

Opened from Check this computer (`doctor_screen.py`) on a Mac without
Homebrew. Opengrader never runs Homebrew's installer itself: *Open in
Terminal* (`core.homebrew.open_installer_in_terminal`) opens Terminal running
the official installer, where the user reads its output and types their
password. Nothing is watched or waited for; the Doctor's next *Run checks*
finds Homebrew. Dismisses with True when Terminal opened, else False.
"""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from opengrader.core.homebrew import (
    HOMEBREW_DESCRIPTION,
    HOMEBREW_INSTALL_COMMAND,
    HOMEBREW_URL,
    HomebrewError,
    open_installer_in_terminal,
)
from opengrader.tui.clipboard import copy_text
from opengrader.tui.ui import button_roles
from opengrader.tui.ui.button_roles import OutlineButtons
from opengrader.tui.ui.widgets.browser_launcher import open_url

USED_FOR = (
    "Install Tesseract here in Check this computer — the text recognition "
    "that reads scanned pages.",
    "Install Node.js for the browser app (the Browser app card, or "
    "Open in browser).",
)

ALSO_GOOD_FOR = (
    "Installing other free tools from Terminal with one command, "
    "e.g. `brew install tesseract`.",
    "Keeping everything it installed up to date: `brew upgrade`.",
)

WHAT_HAPPENS = (
    "Terminal opens and runs Homebrew's official installer from brew.sh. "
    "Opengrader does not run it or see what you type.",
    "It asks for the password you use to log in to this Mac (nothing shows "
    "while you type) and may first install Apple's Command Line Tools.",
    "It needs the internet and usually takes 5–15 minutes.",
    "If it ends with 'Next steps', those are only needed to type brew "
    "commands yourself — Opengrader finds Homebrew without them.",
    "When Terminal says it is done, come back and press Run checks.",
)


class HomebrewSetupScreen(OutlineButtons, ModalScreen[bool]):
    DEFAULT_CSS = """
    HomebrewSetupScreen {
        align: center middle;
    }

    #homebrew-dialog {
        width: 84%;
        max-width: 104;
        height: auto;
        max-height: 90%;
        background: $surface;
        border: round $accent;
        border-title-align: left;
        border-title-color: $accent;
        border-title-style: bold;
        padding: 1 2;
    }

    #homebrew-dialog Static {
        width: 100%;
        height: auto;
    }

    .homebrew-paragraph {
        margin-bottom: 1;
    }

    .homebrew-subhead {
        text-style: bold;
    }

    .homebrew-item {
        color: $text-muted;
    }

    .homebrew-group-end {
        margin-bottom: 1;
    }

    #homebrew-command {
        background: $surface-darken-1;
        padding: 0 1;
    }

    #homebrew-status {
        color: $text-warning;
        margin-top: 1;
    }

    #homebrew-buttons {
        height: auto;
        align-horizontal: right;
        margin-top: 1;
    }

    #homebrew-buttons Button {
        margin-left: 1;
    }

    #homebrew-links {
        height: auto;
    }

    #homebrew-links Button {
        margin-right: 1;
    }
    """

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="homebrew-dialog") as dialog:
            dialog.border_title = "▸ Set up Homebrew (optional)"
            yield Static(
                f"{HOMEBREW_DESCRIPTION} (Wikipedia)",
                id="homebrew-description",
                classes="homebrew-paragraph",
                markup=False,
            )
            yield Static(
                f"Read more at {HOMEBREW_URL}. You do not need Homebrew: "
                "Opengrader works without it, and you can install Tesseract or "
                "Node.js yourself instead.",
                id="homebrew-optional",
                classes="homebrew-paragraph",
                markup=False,
            )
            yield from self._group("What Opengrader uses it for", USED_FOR)
            yield from self._group("What else it is good for", ALSO_GOOD_FOR)
            yield from self._group("What happens when you continue", WHAT_HAPPENS)
            yield Static("The command Terminal will run:", classes="homebrew-subhead")
            yield Static(HOMEBREW_INSTALL_COMMAND, id="homebrew-command", markup=False)
            # Two rows: four buttons in one do not fit an 80-column Terminal.
            with Horizontal(id="homebrew-links"):
                yield Button("Copy command", id="homebrew-copy", compact=True)
                yield Button(
                    "Visit brew.sh",
                    id="homebrew-visit",
                    classes=button_roles.OPEN,
                    compact=True,
                )
            status = Static("", id="homebrew-status", markup=False)
            status.display = False
            yield status
            with Horizontal(id="homebrew-buttons"):
                yield Button(
                    "Open in Terminal",
                    variant="success",
                    id="homebrew-open",
                    compact=True,
                )
                yield Button("Cancel", id="homebrew-cancel", compact=True)

    @staticmethod
    def _group(title: str, items: tuple[str, ...]) -> ComposeResult:
        yield Static(f"{title}:", classes="homebrew-subhead")
        for index, item in enumerate(items):
            last = index == len(items) - 1
            yield Static(
                f"- {item}",
                classes="homebrew-item homebrew-group-end" if last else "homebrew-item",
                markup=False,
            )

    def on_mount(self) -> None:
        # Nothing starts from Enter alone: the focused button is Cancel.
        self.query_one("#homebrew-cancel", Button).focus()

    def _say(self, message: str) -> None:
        status = self.query_one("#homebrew-status", Static)
        status.update(message)
        status.display = True

    @on(Button.Pressed, "#homebrew-open")
    def _on_open(self, event: Button.Pressed) -> None:
        event.stop()
        try:
            open_installer_in_terminal()
        except HomebrewError as exc:
            self._say(
                f"{exc} You can still install it yourself: press Copy command, "
                "paste it into Terminal, and press Return."
            )
            self.app.notify("Terminal could not be opened.", severity="error")
            return
        self.dismiss(True)

    @on(Button.Pressed, "#homebrew-copy")
    def _on_copy(self, event: Button.Pressed) -> None:
        event.stop()
        if copy_text(self.app, HOMEBREW_INSTALL_COMMAND):
            self._say(
                "Copied. Paste it into Terminal and press Return, then come back "
                "and press Run checks when it is done."
            )
        else:
            self._say(
                "Your terminal was asked to copy it, but nothing confirmed it. "
                "If pasting gives nothing, select the command above and copy it."
            )

    @on(Button.Pressed, "#homebrew-visit")
    def _on_visit(self, event: Button.Pressed) -> None:
        event.stop()
        if not open_url(HOMEBREW_URL):
            self._say(f"No browser opened here. Visit {HOMEBREW_URL} yourself.")

    @on(Button.Pressed, "#homebrew-cancel")
    def _on_cancel(self, event: Button.Pressed) -> None:
        event.stop()
        self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)
