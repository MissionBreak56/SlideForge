import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from main import Window, THEMES

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
window = Window()

assert len(THEMES) == 10, len(THEMES)
page = window.settings_page

assert window.runtime_status.parent() is window.sidebar_status
sidebar_layout = window.sidebar_status.parentWidget().layout()
assert sidebar_layout.itemAt(sidebar_layout.count() - 1).widget() is window.sidebar_status
assert not hasattr(page, "runtime_status")

window.settings["ui_theme"] = "dark"
window.apply_styles()
assert "#0D1524" in window.styleSheet()
assert "QFrame#SurfaceCard { background:#152238;" in window.styleSheet()
window.settings["ui_theme"] = "light"
window.apply_styles()
assert "#F3F5F9" in window.styleSheet()
window.settings["ui_theme"] = "dark"
window.apply_styles()

page.backend.setCurrentIndex(0)
assert "MECANISMO SELECIONADO: IA local • CPU" in window.runtime_status.text(), window.runtime_status.text()

page.backend.setCurrentIndex(1)
assert "MECANISMO SELECIONADO: IA local • GPU Vulkan" in window.runtime_status.text(), window.runtime_status.text()

page.gpu_layers.setValue(13)
assert "13/28 camadas" in window.runtime_status.text(), window.runtime_status.text()

page.mode.setCurrentText("Online (API compatível)")
assert "MECANISMO SELECIONADO: Online (API compatível)" in window.runtime_status.text(), window.runtime_status.text()

page.mode.setCurrentText("Local (IA integrada)")
page.backend.setCurrentIndex(1)
page.gpu_layers.setValue(8)
window.settings["inference_backend"] = "CPU"
window.settings["mode"] = "Local (IA integrada)"
window.settings["gpu_layers"] = 8
window.refresh_backend_indicator()
assert "MECANISMO SELECIONADO: IA local • GPU Vulkan" in window.runtime_status.text()
assert "Alteração não salva" in window.runtime_status.text()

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
    # Simulate Windows hiding/removing the tray icon: closing must not leave
    # a background-only process alive.
    window._allow_quit = False
    window._tray_icon.hide()
    window.show()
    window.close()
    assert app.quitOnLastWindowClosed() is True
    print("HIDDEN_TRAY_CLOSE_EXITS_OK")
else:
    window.close()
    assert app.quitOnLastWindowClosed()
    print("NO_TRAY_FALLBACK_OK")
print("ALL_RUNTIME_UI_TESTS_OK")
