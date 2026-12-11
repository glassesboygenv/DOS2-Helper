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


def test_game_exe_matching():
    from dos2helper.capture import is_game_exe

    assert is_game_exe(r"C:\Steam\steamapps\common\Divinity Original Sin 2\DefEd\bin\EoCApp.exe")
    assert not is_game_exe(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    assert not is_game_exe(r"C:\Users\me\AppData\Local\AnthropicClaude\claude.exe")
