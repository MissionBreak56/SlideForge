"""Regression tests for GGUF model identity and dynamic Transformer layer counts."""
import struct
import json
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

import local_ai
import main
import storage


def gguf_string(value):
    data = value.encode("utf-8")
    return struct.pack("<Q", len(data)) + data


def metadata_string(key, value):
    return gguf_string(key) + struct.pack("<I", 8) + gguf_string(value)


def make_gguf(path, name="Friendly Llama 8B", layers=32):
    entries = [
        metadata_string("general.architecture", "llama"),
        metadata_string("general.name", name),
        gguf_string("llama.block_count") + struct.pack("<I", 4) + struct.pack("<I", layers),
    ]
    path.write_bytes(b"GGUF" + struct.pack("<IQQ", 3, 0, len(entries)) + b"".join(entries))


with tempfile.TemporaryDirectory() as tmp:
    model_file = Path(tmp) / "custom-llama-8b.gguf"
    make_gguf(model_file, layers=32)
    info = local_ai.inspect_gguf_model(model_file)
    assert info == {"name": "Friendly Llama 8B", "architecture": "llama", "layers": 32}, info

    # Settings must show the selected local model name and use its 32-layer limit.
    app = QApplication.instance() or QApplication([])
    page = main.SettingsPage({
        "mode": "Local (IA integrada)",
        "model": "provider-model-id",
        "model_path": str(model_file),
        "inference_backend": "GPU",
        "gpu_layers": 31,
        "ctx_size": 8192,
    })
    assert page.model.text() == "Friendly Llama 8B", page.model.text()
    assert page.model.isReadOnly()
    assert page.model_layer_count == 32, page.model_layer_count
    assert page.gpu_layers.minimum() == 1
    assert page.gpu_layers.maximum() == 32, page.gpu_layers.maximum()
    assert page.gpu_layers.value() == 31, page.gpu_layers.value()
    assert "32 camadas" in page.offload_help.text(), page.offload_help.text()
    assert "31 de 32" in page.acceleration_state.text()

    # Switching to online mode restores the saved API model identifier.
    page.mode.setCurrentText("Online (API compatível)")
    assert not page.model.isReadOnly()
    assert page.model.text() == "provider-model-id", page.model.text()

    # Returning to local mode shows the GGUF name again without overwriting the API model.
    page.mode.setCurrentText("Local (IA integrada)")
    assert page.model.text() == "Friendly Llama 8B", page.model.text()
    assert page.gpu_layers.maximum() == 32
    page.backend.setCurrentIndex(0)
    emitted = []
    page.save_requested.connect(emitted.append)
    page.save()
    assert emitted and emitted[-1]["model"] == "provider-model-id", emitted
    assert emitted[-1]["model_path"] == str(model_file), emitted

    # The API model identifier survives a local-mode save and a settings reload.
    original_settings_path = storage.SETTINGS
    try:
        settings_file = Path(tmp) / "settings.json"
        settings_file.write_text(json.dumps(emitted[-1]), encoding="utf-8")
        storage.SETTINGS = settings_file
        reloaded = storage.load_settings()
        assert reloaded["model"] == "provider-model-id", reloaded
    finally:
        storage.SETTINGS = original_settings_path

    # Unknown metadata must not be reported as 28 layers.
    unknown_file = Path(tmp) / "unknown-model.gguf"
    unknown_file.write_bytes(b"not a GGUF model")
    unknown = local_ai.inspect_gguf_model(unknown_file)
    assert unknown["layers"] is None, unknown

    page.deleteLater()
    app.processEvents()

print("GGUF_MODEL_IDENTITY_AND_DYNAMIC_LAYERS_OK")

