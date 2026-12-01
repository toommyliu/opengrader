"""Your AI assistant helps with where things are on a page: answer areas,
where each paper starts in the scan, where a guessed answer really is.

One dialog for the three jobs (`core/agent/layout.py`), opened from the moment
each is useful: the split review and the "can't tell where each paper starts"
pause, the AI assistant card on the Tools page, and a finished run that left
guessed answers. Opengrader makes a folder beside the class folder; the
assistant only proposes in it; Review says what the proposal would change and
Use it applies it, through the same code a hand fix uses, on a second press.

Every step runs on a thread worker: making a split or cuts folder reads and
hides parts of every page, which takes a while.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from textual import on, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Grid, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, ProgressBar, RichLog, Select, Static

from opengrader.core.agent import AgentError, client_instructions
from opengrader.core.agent.common import LAYOUT_PROMPT
from opengrader.core.agent.layout import (
    delete_layout_folder,
    layout_folders,
    prepare_layout_folder,
    review_layout,
    teacher_record,
    use_layout,
)
from opengrader.tui import clipboard
from opengrader.tui.ui import button_roles
from opengrader.tui.ui.button_roles import OutlineButtons
from opengrader.tui.ui.screens.assistant_screen import _log, _show_folder, open_instructions

# purpose -> (dialog title, what the assistant will do, what Opengrader does with it)
_TASKS = {
    "regions": (
        "answer areas",
        "Your assistant looks at the blank assignment and draws a box where each "
        "question's answer goes. When you use its boxes, the next run reads every "
        "paper by them. It sees only the blank assignment, never student work.",
    ),
    "split": (
        "where each paper starts",
        "Your assistant looks at every page of the scan and marks which pages start "
        "a new student's paper. When you use its marks, the next run cuts the scan there.",
    ),
    "cuts": (
        "placing guessed answers",
        "Your assistant looks at the papers where Opengrader had to guess where an "
        "answer is, and marks where each one really is. Moved answers are read again.",
    ),
}

_PRIVACY = (
    "Pages are checked on this computer first: names, IDs and QR codes are hidden, "
    "and a page that can't be cleared stays here for you."
)

_USE = "Use it"
_USE_ARMED = "Use it? Press again"
_DELETE = "Delete folder"
_DELETE_ARMED = "Delete? Press again"

_BUTTONS = (
    "layout-make",
    "layout-review",
    "layout-use",
    "layout-copy-path",
    "layout-copy-prompt",
    "layout-copy-mcp",
    "layout-show-folder",
    "layout-delete",
)
_NEEDS_FOLDER = _BUTTONS[1:]


class LayoutAssistantScreen(OutlineButtons, ModalScreen[object]):
    """`purpose` is "regions", "split" or "cuts". Dismisses with the result
    of the last Use it (or None); `on_applied(result)` also runs at once."""

    DEFAULT_CSS = """
    LayoutAssistantScreen {
        align: center middle;
    }
    LayoutAssistantScreen #layout-dialog {
        width: 88%;
        max-width: 120;
        height: 90%;
        background: $surface;
        border: round $accent;
        border-title-align: left;
        border-title-color: $accent;
        border-title-style: bold;
        padding: 1 2;
    }
    LayoutAssistantScreen .assistant-hint {
        width: 100%;
        height: auto;
        color: $text-muted;
        margin-bottom: 1;
    }
    LayoutAssistantScreen Select, LayoutAssistantScreen ProgressBar {
        width: 100%;
        height: auto;
        margin-bottom: 1;
    }
    LayoutAssistantScreen #layout-buttons {
        grid-size: 3;
        grid-gutter: 0 1;
        height: auto;
        margin-bottom: 1;
    }
    LayoutAssistantScreen #layout-buttons Button {
        width: 100%;
    }
    LayoutAssistantScreen RichLog {
        height: 14;
        border: round $surface-lighten-2;
        border-title-align: left;
        border-title-color: $text-muted;
        background: transparent;
        padding: 0 1;
    }
    """
    BINDINGS = [Binding("escape", "close", "Close")]

    def __init__(
        self,
        purpose: str,
        class_folder: str | Path,
        *,
        options: dict[str, Any] | None = None,
        on_applied: Callable[[Any], None] | None = None,
    ) -> None:
        super().__init__()
        self._purpose = purpose
        self._class = Path(class_folder)
        self._options = dict(options or {})
        self._on_applied = on_applied
        self._applied: Any = None
        self._use_armed = False
        self._delete_armed = False

    # -- layout -------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        title, task = _TASKS.get(self._purpose, (self._purpose, ""))
        # One scrolling dialog: the buttons are three lines tall, so on a small
        # terminal the log and the buttons cannot all be on screen at once.
        with VerticalScroll(id="layout-dialog") as dialog:
            dialog.border_title = f"▸ AI assistant — {title}"
            yield Static(
                task + " It works in its own folder beside the class folder and only "
                "proposes: nothing changes until you press Use it.",
                classes="assistant-hint",
                markup=False,
            )
            if self._purpose in ("split", "cuts"):
                yield Static(_PRIVACY, classes="assistant-hint", id="layout-privacy", markup=False)
            yield Select[str]([], prompt="No folder made yet", id="layout-folder", allow_blank=True)
            progress = ProgressBar(total=None, show_eta=False, id="layout-progress")
            progress.display = False
            yield progress
            with Grid(id="layout-buttons"):
                yield Button("Make the folder", id="layout-make", classes=button_roles.LAUNCH, compact=True)
                yield Button("Review", id="layout-review", compact=True, disabled=True)
                yield Button(_USE, id="layout-use", classes=button_roles.LAUNCH, compact=True, disabled=True)
                yield Button("Copy folder path", id="layout-copy-path", compact=True, disabled=True)
                yield Button("Copy prompt", id="layout-copy-prompt", compact=True, disabled=True)
                yield Button("Copy MCP setup", id="layout-copy-mcp", compact=True, disabled=True)
                yield Button("Show folder", id="layout-show-folder", compact=True, disabled=True)
                yield Button(_DELETE, id="layout-delete", compact=True, disabled=True)
                yield Button("Close", id="layout-close", compact=True)
            log = RichLog(id="layout-log", wrap=True, markup=False, auto_scroll=False)
            log.border_title = "Your assistant's folder"
            yield log

    def on_mount(self) -> None:
        self.call_after_refresh(self._start)

    def _start(self) -> None:
        earlier = self._earlier()
        self._set_options(earlier, earlier[0] if earlier else None)
        if earlier:
            self._show_folder_help([f"Picking up the folder made earlier: {earlier[0].name}."])
        else:
            _log(self, ["Press Make the folder. Opengrader makes it beside the class folder."])

    # -- which folder -------------------------------------------------------------

    def _earlier(self) -> list[Path]:
        try:
            return [info.path for info in layout_folders(self._class) if info.purpose == self._purpose]
        except (AgentError, OSError, ValueError):
            return []

    def _set_options(self, folders: list[Path], select: Path | None) -> None:
        picker = self.query_one("#layout-folder", Select)
        with picker.prevent(Select.Changed):
            picker.set_options([(path.name, str(path)) for path in folders])
            if select is not None:
                picker.value = str(select)
        self._sync_buttons()

    def _current(self) -> Path | None:
        value = self.query_one("#layout-folder", Select).value
        return Path(value) if isinstance(value, str) and value else None

    def _sync_buttons(self) -> None:
        missing = self._current() is None
        for button_id in _NEEDS_FOLDER:
            self.query_one(f"#{button_id}", Button).disabled = missing
        self._disarm()

    def _disarm(self) -> None:
        self._use_armed = self._delete_armed = False
        self.query_one("#layout-use", Button).label = _USE
        self.query_one("#layout-delete", Button).label = _DELETE

    @on(Select.Changed, "#layout-folder")
    def _on_folder_chosen(self, event: Select.Changed) -> None:
        event.stop()
        self._sync_buttons()
        folder = self._current()
        if folder is not None:
            self._show_folder_help([])

    def _show_folder_help(self, intro: list[str]) -> None:
        folder = self._current()
        if folder is None:
            return
        _log(
            self,
            [*intro, *([""] if intro else []), *open_instructions(folder, LAYOUT_PROMPT, mcp=True), "",
             "Press Review, then Use it, when it is done."],
        )

    # -- make ---------------------------------------------------------------------

    @on(Button.Pressed, "#layout-make")
    def _on_make(self, event: Button.Pressed) -> None:
        event.stop()
        event.button.disabled = True
        bar = self.query_one("#layout-progress", ProgressBar)
        if self._purpose == "split":
            bar.update(total=None, progress=0)
            bar.display = True
        _log(self, ["Making the folder…" + (" Pages are checked as it goes." if self._purpose != "regions" else "")])
        self._make()

    def _progress(self, done: int, total: int) -> None:
        if self.is_attached and total > 0:
            self.query_one("#layout-progress", ProgressBar).update(total=total, progress=min(done, total))

    @work(thread=True, exclusive=True, group="layout-assistant")
    def _make(self) -> None:
        options = dict(self._options)
        if self._purpose == "split":
            options["on_progress"] = lambda done, total: self.app.call_from_thread(self._progress, done, total)
        try:
            made = prepare_layout_folder(self._purpose, self._class, **options)
        except (AgentError, ValueError, OSError) as exc:
            self.app.call_from_thread(self._make_failed, str(exc))
            return
        try:
            notes = [str(n) for n in teacher_record(self._class, made.folder_id).get("teacher_notes", [])]
        except (AgentError, OSError, ValueError, AttributeError):
            notes = []
        self.app.call_from_thread(self._made, made.path, notes)

    def _made(self, folder: Path, notes: list[str]) -> None:
        if not self.is_attached:
            return
        self.query_one("#layout-progress", ProgressBar).display = False
        known = self._earlier()
        if folder not in known:
            known.insert(0, folder)
        self._set_options(known, folder)
        self.query_one("#layout-make", Button).disabled = False
        intro = [f"Made {folder.name}, beside the class folder."]
        if notes:
            intro += ["", *(f"  {note}" for note in notes)]
        self._show_folder_help(intro)
        self.app.notify("Folder made — open your assistant in it.")

    def _make_failed(self, message: str) -> None:
        if not self.is_attached:
            return
        self.query_one("#layout-progress", ProgressBar).display = False
        self.query_one("#layout-make", Button).disabled = False
        _log(self, ["No folder was made:", "", message])
        self.app.notify("No folder was made — see the dialog.", severity="error")

    # -- review / use / delete ---------------------------------------------------

    def _still_there(self, folder: Path) -> bool:
        """A folder deleted since the list was made is dropped from it, so no
        button works on it (Use it deletes the folder itself)."""
        if folder.is_dir():
            return True
        self._set_options(self._earlier(), None)
        _log(self, [f"{folder.name} is gone, so there is nothing to use."])
        return False

    @on(Button.Pressed, "#layout-review")
    def _on_review(self, event: Button.Pressed) -> None:
        event.stop()
        folder = self._current()
        if folder is not None and self._still_there(folder):
            self._disarm()
            self._review(folder)

    @work(thread=True, exclusive=True, group="layout-assistant")
    def _review(self, folder: Path) -> None:
        try:
            review = review_layout(folder, self._class)
        except (AgentError, ValueError, OSError) as exc:
            self.app.call_from_thread(_log, self, [str(exc)])
            return
        lines = list(review.lines)
        check = review.validation
        lines += [f"  error: {line}" for line in check.errors]
        lines += [f"  warning: {line}" for line in check.warnings]
        lines += [f"  note: {line}" for line in check.notes]
        lines.append("" if check.ok else "It cannot be used yet: the errors above need fixing first.")
        if check.ok:
            lines.append("Press Use it to apply it.")
        self.app.call_from_thread(_log, self, lines)

    @on(Button.Pressed, "#layout-use")
    def _on_use(self, event: Button.Pressed) -> None:
        event.stop()
        folder = self._current()
        if folder is None or not self._still_there(folder):
            return
        if not self._use_armed:
            self._use_armed = True
            event.button.label = _USE_ARMED
            self._review(folder)
            return
        self._disarm()
        event.button.disabled = True
        self._apply_proposal(folder)

    @work(thread=True, exclusive=True, group="layout-assistant")
    def _apply_proposal(self, folder: Path) -> None:
        try:
            result = use_layout(folder, self._class)
        except (AgentError, ValueError, OSError) as exc:
            self.app.call_from_thread(self._use_failed, str(exc))
            return
        self.app.call_from_thread(self._used, result)

    def _use_failed(self, message: str) -> None:
        if not self.is_attached:
            return
        self.query_one("#layout-use", Button).disabled = False
        _log(self, ["Nothing was changed:", "", message])

    def _used(self, result: Any) -> None:
        if not self.is_attached:
            return
        self._applied = result
        if getattr(result, "deleted", False):
            # The folder is gone: drop it from the list, which also disables
            # every button that needs one (a second Use it has nothing to run on).
            self._set_options(self._earlier(), None)
        else:
            self.query_one("#layout-use", Button).disabled = False
        _log(self, [str(getattr(result, "message", result))])
        self.app.notify(str(getattr(result, "message", "Applied.")), timeout=10)
        if self._on_applied is not None:
            self._on_applied(result)

    @on(Button.Pressed, "#layout-delete")
    def _on_delete(self, event: Button.Pressed) -> None:
        event.stop()
        folder = self._current()
        if folder is None:
            return
        if not self._delete_armed:
            self._delete_armed = True
            event.button.label = _DELETE_ARMED
            return
        self._disarm()
        self._remove_folder(folder)

    @work(thread=True, exclusive=True, group="layout-assistant")
    def _remove_folder(self, folder: Path) -> None:
        try:
            delete_layout_folder(folder, self._class)
        except (AgentError, ValueError, OSError) as exc:
            self.app.call_from_thread(_log, self, [str(exc)])
            return
        self.app.call_from_thread(self._deleted, folder)

    def _deleted(self, folder: Path) -> None:
        if not self.is_attached:
            return
        self._set_options(self._earlier(), None)
        _log(self, [f"Deleted {folder.name}. Your class folder was not touched."])

    # -- copy / show / close --------------------------------------------------------

    @on(Button.Pressed, "#layout-copy-path")
    def _on_copy_path(self, event: Button.Pressed) -> None:
        event.stop()
        folder = self._current()
        if folder is not None:
            clipboard.copy_text(self.app, str(folder))
            self.app.notify("Folder path copied — paste it after cd, or into Open Folder.")

    @on(Button.Pressed, "#layout-copy-prompt")
    def _on_copy_prompt(self, event: Button.Pressed) -> None:
        event.stop()
        clipboard.copy_text(self.app, LAYOUT_PROMPT)
        self.app.notify("Prompt copied — paste it into your assistant.")

    @on(Button.Pressed, "#layout-copy-mcp")
    def _on_copy_mcp(self, event: Button.Pressed) -> None:
        event.stop()
        folder = self._current()
        if folder is None:
            return
        try:
            text = client_instructions(folder)
        except (AgentError, ValueError, OSError) as exc:
            _log(self, [str(exc)])
            return
        clipboard.copy_text(self.app, text)
        _log(self, ["Copied. Paste the part for your app:", "", *text.splitlines()])
        self.app.notify("MCP setup copied.")

    @on(Button.Pressed, "#layout-show-folder")
    def _on_show_folder(self, event: Button.Pressed) -> None:
        event.stop()
        folder = self._current()
        if folder is not None:
            _show_folder(self, folder)

    @on(Button.Pressed, "#layout-close")
    def _on_close(self, event: Button.Pressed) -> None:
        event.stop()
        self.dismiss(self._applied)

    def action_close(self) -> None:
        self.dismiss(self._applied)
