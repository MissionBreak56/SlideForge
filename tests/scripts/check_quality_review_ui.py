"""Export always runs the automatic review before accepting the dialog."""
import main
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog

app = QApplication.instance() or QApplication([])

class FakeSignal:
    def __init__(self):
        self.callbacks = []
    def connect(self, callback):
        self.callbacks.append(callback)
    def emit(self, *args):
        for callback in list(self.callbacks):
            callback(*args)

class InlineWorker:
    def __init__(self, function, args):
        self.function = function
        self.args = args
        self.done = FakeSignal()
        self.failed = FakeSignal()
        self.progress = FakeSignal()
        self.cancelled = FakeSignal()
        self.running = False
    def isRunning(self):
        return self.running
    def start(self):
        self.running = True
        try:
            report = self.function(*self.args, progress=self.progress.emit, cancelled=lambda: False)
        except Exception as exc:
            self.running = False
            self.failed.emit(str(exc))
        else:
            self.running = False
            self.done.emit(report)

original_worker = main.Worker
original_review = main.run_presentation_review
original_info = QMessageBox.information
calls = []
try:
    main.Worker = InlineWorker
    main.run_presentation_review = lambda settings, plan, progress=None, cancelled=None: (
        calls.append((settings, len(plan.get("slides", []))))
        or {"findings": [], "summary": {"high": 0, "warning": 0, "info": 0}, "ai_reviewed": True, "ai_error": ""}
    )
    QMessageBox.information = staticmethod(lambda *args, **kwargs: None)
    editor = main.ProjectEditor({
        "title": "Tema de revis\u00e3o",
        "subtitle": "Teste de fluxo",
        "slides": [{
            "title": "Slide de teste",
            "section": "Contexto",
            "layout": "text_focus",
            "lead": "Contexto suficiente para o teste de revis\u00e3o autom\u00e1tica.",
            "blocks": [{"heading": "Explica\u00e7\u00e3o", "text": "Conte\u00fado de teste que ser\u00e1 analisado antes da exporta\u00e7\u00e3o."}],
            "takeaway": "A mensagem final resume a ideia principal do slide.",
        }],
    }, {})
    assert editor.export_button.text() == "Revisar e exportar"
    editor.accept_export()
    assert calls and calls[0][1] == 1, calls
    assert editor.result() == QDialog.DialogCode.Accepted, editor.result()
finally:
    main.Worker = original_worker
    main.run_presentation_review = original_review
    QMessageBox.information = original_info

print("QUALITY_REVIEW_EXPORT_FLOW_OK")
