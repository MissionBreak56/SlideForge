import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from main import Window, THEMES

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
window = Window()

assert len(THEMES) == 10, len(THEMES)
page = window.settings_page

page.backend.setCurrentIndex(0)
assert "CPU selecionada" in window.backend_note.text(), window.backend_note.text()

page.backend.setCurrentIndex(1)
assert "GPU Vulkan selecionada" in window.backend_note.text(), window.backend_note.text()

page.gpu_layers.setValue(13)
assert "Offload: 13/28 camadas" in window.backend_note.text(), window.backend_note.text()

page.mode.setCurrentText("Online (API compatível)")
assert "IA online selecionada" in window.backend_note.text(), window.backend_note.text()

page.mode.setCurrentText("Local (IA integrada)")
page.backend.setCurrentIndex(1)
page.gpu_layers.setValue(8)
window.settings["inference_backend"] = "CPU"
window.settings["mode"] = "Local (IA integrada)"
window.settings["gpu_layers"] = 8
window.refresh_backend_indicator()
assert "GPU Vulkan selecionada" in window.backend_note.text()
assert "Alteração ainda não salva" in window.backend_note.text()

print("BACKEND_INDICATOR_AND_THEMES_OK")

tray_available = QSystemTrayIcon.isSystemTrayAvailable()
print("SYSTEM_TRAY_AVAILABLE", tray_available, "TRAY_OBJECT", window._tray_icon is not None)
if tray_available:
    window.show()
    state = {}
    def close_to_tray():
        window.close()
        state["hidden"] = window.isHidden()
        state["tray_visible"] = window._tray_icon.isVisible()
        print("CLOSE_HIDES_TO_TRAY", state)
        QTimer.singleShot(250, window.quit_application)
    def finish():
        state["quit_flag"] = window._allow_quit
        print("TRAY_QUIT_ACTION_OK", state)
        app.quit()
    QTimer.singleShot(500, close_to_tray)
    QTimer.singleShot(1200, finish)
    app.exec()
    assert state.get("hidden") is True, state
    assert state.get("tray_visible") is True, state
    assert state.get("quit_flag") is True, state
else:
    window.close()
    assert app.quitOnLastWindowClosed()
    print("NO_TRAY_FALLBACK_OK")
print("ALL_RUNTIME_UI_TESTS_OK")