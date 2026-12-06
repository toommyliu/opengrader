from pathlib import Path


from opengrader.tui.ui.widgets.sharp_image import SharpImage
from unit.tui.widgets.test_sharp_image import _write_image


def test_sharp_image_cleans_up_renderable_on_unmount(tmp_path: Path) -> None:
    import asyncio

    from textual.app import App, ComposeResult

    image_path = tmp_path / "img.png"
    _write_image(image_path, (40, 20))

    class CleanupSpy:
        def __init__(self) -> None:
            self.calls = 0

        def cleanup(self) -> None:
            self.calls += 1

    class ImageApp(App):
        def compose(self) -> ComposeResult:
            yield SharpImage(str(image_path), id="img")

    async def run() -> None:
        app = ImageApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            widget = app.query_one("#img", SharpImage)
            spy = CleanupSpy()
            widget._renderable = spy
            await widget.remove()
            await pilot.pause()
            assert spy.calls == 1
            assert widget._renderable is None

    asyncio.run(run())
