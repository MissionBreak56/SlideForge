"""Importação local segura de imagens para a pasta privada de assets."""
import tempfile
from pathlib import Path

from PIL import Image

import storage


with tempfile.TemporaryDirectory() as temp_dir:
    root = Path(temp_dir)
    storage.ASSETS_DIR = root / "assets"
    source = root / "original.png"
    Image.new("RGBA", (120, 80), (80, 120, 160, 150)).save(source, "PNG")
    stored = Path(storage.import_local_image(source))
    assert stored.is_file() and stored.parent == storage.ASSETS_DIR
    assert stored.suffix == ".png"
    with Image.open(stored) as image:
        assert image.size == (120, 80)
        assert image.mode == "RGBA"
    assert source.is_file()

    unsupported = root / "not-an-image.gif"
    unsupported.write_bytes(b"not really an image")
    try:
        storage.import_local_image(unsupported)
    except ValueError:
        pass
    else:
        raise AssertionError("Arquivo não suportado foi aceito.")

    too_large = root / "too-large.png"
    too_large.write_bytes(b"x" * 256)
    try:
        storage.import_local_image(too_large, max_bytes=128)
    except ValueError:
        pass
    else:
        raise AssertionError("Imagem acima do limite de tamanho foi aceita.")

print("LOCAL_IMAGE_IMPORT_VALIDATION_OK")
