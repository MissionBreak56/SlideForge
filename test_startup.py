"""Fast-startup regression checks for SlideForge."""
import sys
import time
import tempfile
from pathlib import Path

import main
import generation
import storage
from PySide6.QtWidgets import QApplication

gpu_calls = []
main.list_gpu_devices = lambda: (
    gpu_calls.append(True) or ["Vulkan0: Test GPU (8192 MiB)"]
)

assert "openai" not in sys.modules
assert "pptx" not in sys.modules

app = QApplication.instance() or QApplication([])
started = time.perf_counter()
window = main.Window()
construction_time = time.perf_counter() - started

assert not gpu_calls, "Vulkan enumeration must not run during window creation."
assert "openai" not in sys.modules, "OpenAI must be imported only on demand."
assert "pptx" not in sys.modules, "python-pptx must be imported only on export."
assert len(main.THEMES) >= 10

page = window.settings_page
page.backend.setCurrentIndex(0)
assert "MECANISMO SELECIONADO: IA local • CPU" in window.runtime_status.text()
page.backend.setCurrentIndex(1)
assert "MECANISMO SELECIONADO: IA local • GPU Vulkan" in window.runtime_status.text()
page.gpu_layers.setValue(12)
assert "12/28 camadas" in window.runtime_status.text()

window.stack.setCurrentIndex(2)
deadline = time.time() + 5
while not page._gpu_scan_done and time.time() < deadline:
    app.processEvents()
    time.sleep(0.02)

assert gpu_calls, "GPU scan should run when Settings is opened."
assert page._gpu_scan_done
assert page.vulkan_devices

# Confirm PowerPoint dependencies load on demand and export still works.
output = Path(tempfile.gettempdir()) / "slideforge-startup-smoke.pptx"
main.make_pptx(
    {
        "title": "Startup test",
        "subtitle": "Deferred import test",
        "slides": [
            {
                "title": "Export check",
                "bullets": ["First point", "Second point"],
                "layout": "standard",
                "notes": "Test notes.",
            }
        ],
    },
    output,
    "Oceanic",
)
assert output.exists() and output.stat().st_size > 5000
output.unlink(missing_ok=True)

window.quit_application()
print(
    "STARTUP_TEST_OK",
    f"window_construction={construction_time:.3f}s",
    f"themes={len(main.THEMES)}",
    "gpu_scan=deferred",
    "openai/pptx=lazy",
)
