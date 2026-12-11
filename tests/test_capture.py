import io

from PIL import Image

from dos2helper.capture import MAX_SIDE, encode_image


def test_encode_downscales_4k():
    data = encode_image(Image.new("RGB", (3840, 2160), "gray"))
    img = Image.open(io.BytesIO(data))
    assert img.format == "JPEG"
    assert max(img.size) == MAX_SIDE == 1568
    assert img.size[1] == round(2160 * 1568 / 3840)


def test_encode_keeps_small_image_size():
    data = encode_image(Image.new("RGBA", (800, 600)))
    assert Image.open(io.BytesIO(data)).size == (800, 600)
