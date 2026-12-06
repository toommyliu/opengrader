from pathlib import Path

from PIL import Image

from opengrader.tui.ui.widgets.sharp_image import SharpImage


def test_rotation_turns_the_prepared_pixels(tmp_path: Path) -> None:
    source = Image.new("RGB", (40, 20), "white")
    for y in range(20):
        source.putpixel((0, y), (255, 0, 0))
    path = tmp_path / "crop.png"
    source.save(path)

    widget = SharpImage(str(path))
    upright = widget._prepare_image(40, 20)
    assert upright.getpixel((0, 0)) == (255, 0, 0)
    assert upright.getpixel((39, 0)) != (255, 0, 0)

    widget.rotation = 90
    turned = widget._prepare_image(20, 40)
    assert turned.getpixel((0, 0)) == (255, 0, 0)
    assert turned.getpixel((19, 0)) == (255, 0, 0)
    assert turned.getpixel((0, 39)) != (255, 0, 0)


def test_a_quarter_turn_swaps_the_display_shape(tmp_path: Path) -> None:
    path = tmp_path / "crop.png"
    Image.new("RGB", (160, 40), "white").save(path)
    widget = SharpImage(str(path))

    assert widget._display_size == (160, 40)
    widget.rotation = 90
    assert widget._display_size == (40, 160)
    widget.rotation = 180
    assert widget._display_size == (160, 40)
    widget.rotation = 270
    assert widget._display_size == (40, 160)


def test_rotation_is_part_of_the_cache_identity(tmp_path: Path) -> None:
    path = tmp_path / "crop.png"
    Image.new("RGB", (40, 20), "white").save(path)
    widget = SharpImage(str(path))

    upright_token = widget._image_cache_token()
    widget.rotation = 90
    assert widget._image_cache_token() != upright_token
