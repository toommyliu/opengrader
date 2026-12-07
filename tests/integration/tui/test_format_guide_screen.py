def test_the_outcomes_template_is_offered_and_copyable() -> None:
    import asyncio

    from textual.widgets import Button, Select

    from opengrader.tui.tui import TuiApp
    from opengrader.tui.ui.screens import FormatGuideScreen

    async def go() -> tuple[bool, list[str]]:
        app = TuiApp()
        async with app.run_test(size=(150, 50)) as pilot:
            await pilot.pause()
            # Classic starts in the class-folder box, which would take the key.
            app.set_focus(None)
            await pilot.press("t")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, FormatGuideScreen), type(screen)
            has_button = bool(screen.query("#copy-outcomes"))
            options = [
                str(value)
                for _, value in screen.query_one(Select)._options  # type: ignore[attr-defined]
            ]
            _ = Button
            return has_button, options

    has_button, options = asyncio.run(go())
    assert has_button
    assert "outcomes" in options
