import asyncio

from textual.app import App, ComposeResult
from textual.widgets import Label, ListItem

from opengrader.tui.ui.widgets.tabbed_list_pane import IndexedListView, TabbedListPane


def test_tabbed_list_pane_preserves_row_index_between_tabs() -> None:
    class TestApp(App[None]):
        def __init__(self) -> None:
            self.name_list = IndexedListView()
            self.id_list = IndexedListView()
            self.pane = TabbedListPane(
                "Students",
                tabs=[("Name", self.name_list), ("ID", self.id_list)],
            )
            super().__init__()

        def compose(self) -> ComposeResult:
            yield self.pane

    async def run() -> None:
        app = TestApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            for label in ("first", "second"):
                app.name_list.append(ListItem(Label(label)))
                app.id_list.append(ListItem(Label(label)))
            app.name_list.index = 1
            app.name_list.normalize_highlight_classes()

            app.pane.action_pane_activate_tab(1)
            await pilot.pause()

            assert app.pane.active_list() is app.id_list
            assert app.id_list.index == 1

    asyncio.run(run())
