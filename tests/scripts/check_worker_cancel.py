"""Worker, botão Cancelar e indicador de backend estruturado."""
import main
import local_ai
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
events = []


def run_worker(function, cancel_first=False):
    events.clear()
    worker = main.Worker(function, ())
    worker.done.connect(lambda r: events.append(("done", r)))
    worker.failed.connect(lambda m: events.append(("failed", m)))
    worker.cancelled.connect(lambda m: events.append(("cancelled", m)))
    if cancel_first:
        worker.cancel()
    worker.run()  # síncrono, sem iniciar a thread
    return events[0]


assert run_worker(lambda progress=None, cancelled=None: 42) == ("done", 42)


def boom(progress=None, cancelled=None):
    raise ValueError("falhou")


assert run_worker(boom) == ("failed", "falhou")
assert run_worker(boom, cancel_first=True)[0] == "cancelled"


def stops(progress=None, cancelled=None):
    raise main.GenerationCancelled("parou")


assert run_worker(stops) == ("cancelled", "parou")

window = main.Window()
page = window.create_page
page.set_busy(True, "x")
assert not page.cancel_button.isHidden() and not page.generate_button.isEnabled()
page.set_busy(False)
assert page.cancel_button.isHidden() and page.generate_button.isEnabled()

# Indicador usa o estado estruturado do servidor, não o texto de progresso.
window._active_mode = "Local"
local_ai._SERVER_BACKEND, local_ai._SERVER_GPU_LAYERS = "GPU", 12
window._last_backend_key = None
window._sync_backend_state()
assert window._active_backend == "GPU" and window._active_gpu_layers == 12
local_ai._SERVER_BACKEND, local_ai._SERVER_GPU_LAYERS = None, 0
window._last_backend_key = None
window._sync_backend_state()
assert window._active_backend is None
print("WORKER_CANCEL_OK")
