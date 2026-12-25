import sys, json, copy
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QIcon, QPixmap, QPainter, QBrush, QColor, QLinearGradient, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox, QPushButton,
    QFileDialog, QMessageBox, QDialog, QListWidget, QListWidgetItem, QSplitter,
    QScrollArea, QCheckBox, QFrame, QStackedWidget, QProgressBar, QGridLayout,
    QButtonGroup, QSizePolicy, QSystemTrayIcon, QMenu
)
from local_ai import (
    stop_local_server, list_gpu_devices, server_state,
    GPU_MAX_LAYERS, MAX_GPU_LAYERS, MIN_CTX_SIZE, MAX_CTX_SIZE, inspect_gguf_model,
)
import storage
from storage import (
    load_settings, save_settings, clean_name, save_project,
    save_edited_project, load_project,
)
from themes import THEMES
from textutils import word_count
from generation import generate_plan, regenerate_slide, GenerationCancelled
from pptx_export import make_pptx
from pdf_export import make_pdf
from quality_review import run_presentation_review
from presentation_templates import list_templates, import_template_file, TemplateValidationError

def export_presentation_file(parent, plan):
    """Pergunta o formato de saída e exporta PPTX ou PDF."""
    suggested = Path.home() / "Downloads" / (
        clean_name(plan.get("title", "SlideForge")) + ".pptx"
    )
    path, selected_filter = QFileDialog.getSaveFileName(
        parent,
        "Exportar apresentação",
        str(suggested),
        "PowerPoint (*.pptx);;PDF (*.pdf)",
    )
    if not path:
        return None
    is_pdf = selected_filter.startswith("PDF") or path.lower().endswith(".pdf")
    extension = ".pdf" if is_pdf else ".pptx"
    target = Path(path)
    if target.suffix.lower() != extension:
        target = target.with_suffix(extension)
    if is_pdf:
        make_pdf(plan, target, plan.get("theme", "Midnight"))
        return str(target), "PDF"
    make_pptx(plan, target, plan.get("theme", "Midnight"))
    return str(target), "PowerPoint editável"


def ui_font_family():
    """Primeira fonte de interface disponível (Segoe UI no Windows; Ubuntu/Noto/DejaVu no Linux)."""
    from PySide6.QtGui import QFontDatabase
    available = set(QFontDatabase.families())
    for name in ("Segoe UI", "Ubuntu", "Noto Sans", "Cantarell", "DejaVu Sans"):
        if name in available:
            return name
    return "sans-serif"


def qcolor(value):
    return QColor("#" + str(value).replace("#", ""))

def make_app_icon():
    pix = QPixmap(128, 128)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    gradient = QLinearGradient(8, 8, 118, 120)
    gradient.setColorAt(0, QColor("#786BFF"))
    gradient.setColorAt(1, QColor("#10A7A1"))
    painter.setBrush(QBrush(gradient))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(8, 8, 112, 112, 30, 30)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(31, 34, 66, 58, 10, 10)
    painter.setBrush(QColor("#786BFF"))
    painter.drawRoundedRect(42, 46, 43, 7, 3, 3)
    painter.drawRoundedRect(42, 61, 32, 6, 3, 3)
    painter.setBrush(QColor("#10A7A1"))
    painter.drawRoundedRect(42, 75, 38, 6, 3, 3)
    painter.end()
    return QIcon(pix)

class Worker(QThread):
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal(str)
    progress = Signal(str)

    def __init__(self, function, args):
        super().__init__()
        self.function = function
        self.args = args
        self._cancel_requested = False

    def cancel(self):
        self._cancel_requested = True

    def is_cancelled(self):
        return self._cancel_requested

    def run(self):
        try:
            result = self.function(
                *self.args, progress=self.progress.emit, cancelled=self.is_cancelled
            )
            if self._cancel_requested:
                self.cancelled.emit("Geração cancelada pelo usuário.")
            else:
                self.done.emit(result)
        except GenerationCancelled as exc:
            self.cancelled.emit(str(exc))
        except Exception as exc:
            if self._cancel_requested:
                self.cancelled.emit("Geração cancelada pelo usuário.")
            else:
                self.failed.emit(str(exc))

class ThemeTile(QFrame):
    clicked = Signal(str)

    def __init__(self, name, description):
        super().__init__()
        self.name = name
        self.dark = False
        self.setObjectName("ThemeTile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        preview = QFrame()
        preview.setFixedHeight(48)
        preview.setStyleSheet(
            f"background: #{THEMES[name]['cover']}; border-radius: 8px;"
        )
        row = QHBoxLayout(preview)
        row.setContentsMargins(8, 8, 8, 8)
        for color in (THEMES[name]["accent"], THEMES[name]["secondary"], "#FFFFFF"):
            dot = QFrame()
            dot.setFixedSize(18, 18)
            dot.setStyleSheet(f"background:{color};border-radius:9px;")
            row.addWidget(dot)
        row.addStretch()
        layout.addWidget(preview)
        title = QLabel(name)
        title.setStyleSheet("font-weight:700;color:#202A3B;")
        layout.addWidget(title)
        desc = QLabel(description)
        desc.setWordWrap(True)
        desc.setStyleSheet("color:#7B8494;font-size:9pt;")
        layout.addWidget(desc)
        self.set_selected(False)

    def set_dark(self, dark):
        self.dark = bool(dark)
        for label in self.findChildren(QLabel):
            if label.text() == self.name:
                label.setStyleSheet(
                    "font-weight:700;color:" + ("#F1F5F9;" if self.dark else "#202A3B;")
                )
            elif label.text() not in ("",):
                label.setStyleSheet(
                    "color:" + ("#A8B3C7;font-size:9pt;" if self.dark else "#7B8494;font-size:9pt;")
                )
        self.set_selected(self.property("selected") is True)

    def set_selected(self, selected):
        self.setProperty("selected", selected)
        background = "#202A3D" if self.dark else "#FFFFFF"
        border = "#8A80FF" if selected else ("#354258" if self.dark else "#E1E6EF")
        self.setStyleSheet(
            "QFrame#ThemeTile {background:" + background
            + ";border:1px solid " + border + ";border-radius:12px;}"
        )

    def mousePressEvent(self, event):
        self.clicked.emit(self.name)
        super().mousePressEvent(event)

class ProjectEditor(QDialog):
    MAX_BLOCKS_PER_SLIDE = 5

    def __init__(self, plan, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor de apresentação  •  SlideForge")
        self.setWindowIcon(make_app_icon())
        self.resize(1260, 820)
        self.plan = plan
        self.settings = settings
        self.current_index = -1
        self.worker = None
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        head = QVBoxLayout()
        title = QLabel("Editor de apresentação")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Revise textos, reorganize os slides e regenere partes específicas.")
        subtitle.setObjectName("PageSubtitle")
        head.addWidget(title)
        head.addWidget(subtitle)
        header.addLayout(head)
        header.addStretch()
        self.save_button = QPushButton("Salvar projeto")
        self.save_button.clicked.connect(self.save_current_project)
        header.addWidget(self.save_button)
        root.addLayout(header)

        generation_status = self.plan.get("generation_status")
        research_status = self.plan.get("research_status")
        notice_text = ""
        if generation_status in ("interrupted", "in_progress"):
            notice_text = (
                f"Projeto recuperado com {len(self.plan.get('slides', []))} slides. "
                "A geração original foi interrompida; revise e complete o material antes de exportar."
            )
        elif research_status == "unavailable":
            notice_text = (
                "A pesquisa web não encontrou fontes nesta execução. "
                "O roteiro foi gerado sem referências externas; confira dados e citações antes de usar."
            )
        elif research_status == "disabled":
            notice_text = "Pesquisa web desativada. O conteúdo foi gerado sem fontes externas."
        if notice_text:
            notice = QLabel(notice_text)
            notice.setObjectName("WarningLabel")
            notice.setWordWrap(True)
            root.addWidget(notice)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QFrame()
        left.setObjectName("EditorSide")
        left.setMinimumWidth(260)
        left.setMaximumWidth(320)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.addWidget(QLabel("ESTRUTURA"))
        self.slide_list = QListWidget()
        self.slide_list.setSpacing(4)
        self.slide_list.currentRowChanged.connect(self.select_slide)
        left_layout.addWidget(self.slide_list, 1)

        controls = QGridLayout()
        self.up_button = QPushButton("↑")
        self.down_button = QPushButton("↓")
        self.add_button = QPushButton("+ Adicionar")
        self.duplicate_button = QPushButton("Duplicar")
        self.remove_button = QPushButton("Excluir")
        self.up_button.clicked.connect(lambda: self.move_slide(-1))
        self.down_button.clicked.connect(lambda: self.move_slide(1))
        self.add_button.clicked.connect(self.add_slide)
        self.duplicate_button.clicked.connect(self.duplicate_slide)
        self.remove_button.clicked.connect(self.remove_slide)
        controls.addWidget(self.up_button, 0, 0)
        controls.addWidget(self.down_button, 0, 1)
        controls.addWidget(self.add_button, 1, 0)
        controls.addWidget(self.duplicate_button, 1, 1)
        controls.addWidget(self.remove_button, 2, 0, 1, 2)
        left_layout.addLayout(controls)
        split.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(20, 12, 14, 12)
        right_layout.setSpacing(10)
        self.section = QLineEdit()
        self.title_edit = QLineEdit()
        self.layout_combo = QComboBox()
        self.layout_combo.addItems([
            "image_right", "image_left", "banner", "three_columns",
            "four_cards", "text_focus", "split_text",
        ])
        self.lead = QPlainTextEdit()
        self.lead.setPlaceholderText("Parágrafo de abertura que contextualiza o assunto.")
        self.lead.setMaximumHeight(76)
        self._editing_blocks = []
        self.current_block_index = -1
        self.block_list = QListWidget()
        self.block_list.setMinimumHeight(150)
        self.block_list.currentRowChanged.connect(self.select_block)
        self.block_heading = QLineEdit()
        self.block_heading.setPlaceholderText("Subtítulo do bloco")
        self.block_text = QPlainTextEdit()
        self.block_text.setPlaceholderText("Explique a ideia deste bloco com clareza.")
        self.block_text.setMinimumHeight(150)
        self.block_up_button = QPushButton("↑")
        self.block_down_button = QPushButton("↓")
        self.block_add_button = QPushButton("+ Bloco")
        self.block_remove_button = QPushButton("Excluir bloco")
        self.block_up_button.clicked.connect(lambda: self.move_block(-1))
        self.block_down_button.clicked.connect(lambda: self.move_block(1))
        self.block_add_button.clicked.connect(self.add_block)
        self.block_remove_button.clicked.connect(self.remove_block)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Síntese ou mensagem de destaque para encerrar o slide.")
        self.notes.setMaximumHeight(85)
        right_layout.addWidget(QLabel("Seção"))
        right_layout.addWidget(self.section)
        right_layout.addWidget(QLabel("Título do slide"))
        right_layout.addWidget(self.title_edit)
        line = QHBoxLayout()
        line.addWidget(QLabel("Composição editorial"))
        line.addWidget(self.layout_combo)
        line.addStretch()
        self.regen_button = QPushButton("Regenerar este slide com IA")
        self.regen_button.clicked.connect(self.regenerate_current)
        line.addWidget(self.regen_button)
        right_layout.addLayout(line)
        image_line = QHBoxLayout()
        self.image_button = QPushButton("Escolher / substituir imagem")
        self.image_button.clicked.connect(self.choose_slide_image)
        self.remove_image_button = QPushButton("Remover imagem")
        self.remove_image_button.clicked.connect(self.remove_slide_image)
        self.image_status = QLabel("Nenhuma imagem local selecionada.")
        self.image_status.setObjectName("MutedLabel")
        image_line.addWidget(self.image_button)
        image_line.addWidget(self.remove_image_button)
        image_line.addWidget(self.image_status, 1)
        right_layout.addLayout(image_line)
        right_layout.addWidget(QLabel("Abertura / contexto"))
        right_layout.addWidget(self.lead)
        right_layout.addWidget(QLabel("Blocos explicativos"))
        blocks_area = QWidget()
        blocks_layout = QHBoxLayout(blocks_area)
        blocks_layout.setContentsMargins(0, 0, 0, 0)
        block_list_panel = QWidget()
        block_list_layout = QVBoxLayout(block_list_panel)
        block_list_layout.setContentsMargins(0, 0, 0, 0)
        block_list_layout.addWidget(self.block_list, 1)
        block_controls = QGridLayout()
        block_controls.addWidget(self.block_up_button, 0, 0)
        block_controls.addWidget(self.block_down_button, 0, 1)
        block_controls.addWidget(self.block_add_button, 1, 0)
        block_controls.addWidget(self.block_remove_button, 1, 1)
        block_list_layout.addLayout(block_controls)
        block_editor_panel = QWidget()
        block_editor_layout = QVBoxLayout(block_editor_panel)
        block_editor_layout.setContentsMargins(0, 0, 0, 0)
        block_editor_layout.addWidget(QLabel("Subtítulo"))
        block_editor_layout.addWidget(self.block_heading)
        block_editor_layout.addWidget(QLabel("Explicação"))
        block_editor_layout.addWidget(self.block_text, 1)
        blocks_layout.addWidget(block_list_panel, 1)
        blocks_layout.addWidget(block_editor_panel, 2)
        right_layout.addWidget(blocks_area, 3)
        right_layout.addWidget(QLabel("Mensagem final / destaque"))
        right_layout.addWidget(self.notes)
        self.editor_status = QLabel("As alterações são aplicadas ao selecionar outro slide ou salvar.")
        self.editor_status.setObjectName("MutedLabel")
        right_layout.addWidget(self.editor_status)
        split.addWidget(right)
        split.setSizes([290, 900])
        root.addWidget(split, 1)

        footer = QHBoxLayout()
        self.slide_count_label = QLabel()
        footer.addWidget(self.slide_count_label)
        footer.addStretch()
        self.cancel_button = QPushButton("Fechar")
        self.export_button = QPushButton("Exportar PowerPoint")
        self.export_button.setProperty("primary", True)
        self.export_button.setText("Revisar e exportar")
        self.export_button.setToolTip("Executa a revisão automática antes de gerar o PowerPoint.")
        self.cancel_button.clicked.connect(self.reject)
        self.export_button.clicked.connect(self.accept_export)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.export_button)
        root.addLayout(footer)
        self.refresh_list()
        if self.plan.get("slides"):
            self.slide_list.setCurrentRow(0)

    def refresh_list(self, selected=None):
        if selected is None:
            selected = max(0, self.slide_list.currentRow())
        if hasattr(self, "slide_count_label"):
            count = len(self.plan.get("slides", []))
            self.slide_count_label.setText(f"{count} slides de conteúdo")
        self.slide_list.blockSignals(True)
        self.slide_list.clear()
        for i, item in enumerate(self.plan.get("slides", []), 1):
            row = QListWidgetItem(f"{i:02d}   {item.get('title', 'Slide sem título')}")
            row.setToolTip(item.get("section", ""))
            self.slide_list.addItem(row)
        self.slide_list.blockSignals(False)
        self.current_index = -1
        if self.slide_list.count():
            self.slide_list.setCurrentRow(min(selected, self.slide_list.count() - 1))

    def _blocks_for_item(self, item):
        raw_blocks = item.get("blocks")
        source = raw_blocks if isinstance(raw_blocks, list) and raw_blocks else item.get("bullets", [])
        if not isinstance(source, list):
            source = []
        blocks = []
        for value in source:
            if isinstance(value, dict):
                block = copy.deepcopy(value)
                heading = str(block.get("heading") or block.get("title") or "").strip()
                text = str(block.get("text") or block.get("body") or "").strip()
            else:
                block = {}
                heading, text = "", str(value or "").strip()
                if " — " in text:
                    first, rest = text.split(" — ", 1)
                    if len(first.split()) <= 6:
                        heading, text = first.strip(), rest.strip()
                elif ": " in text:
                    first, rest = text.split(": ", 1)
                    if len(first.split()) <= 6:
                        heading, text = first.strip(), rest.strip()
            if not heading and not text:
                continue
            block["heading"] = heading
            block["text"] = text
            blocks.append(block)
        return blocks

    def _block_label(self, block, index):
        label = str(block.get("heading") or block.get("text") or "Bloco sem título").strip()
        if len(label) > 52:
            label = label[:49].rstrip() + "..."
        return f"{index + 1:02d}   {label}"

    def refresh_block_list(self, selected=None):
        if selected is None:
            selected = max(0, self.current_block_index)
        self.block_list.blockSignals(True)
        self.block_list.clear()
        for index, block in enumerate(self._editing_blocks):
            row = QListWidgetItem(self._block_label(block, index))
            row.setToolTip(str(block.get("text", "")))
            self.block_list.addItem(row)
        self.block_list.blockSignals(False)
        self.current_block_index = -1
        self.block_add_button.setEnabled(
            len(self._editing_blocks) < self.MAX_BLOCKS_PER_SLIDE
        )
        if self.block_list.count():
            self.block_list.setCurrentRow(min(max(0, selected), self.block_list.count() - 1))
        else:
            self.block_heading.clear()
            self.block_text.clear()

    def save_current_block(self):
        index = self.current_block_index
        if index < 0 or index >= len(self._editing_blocks):
            return
        block = self._editing_blocks[index]
        block["heading"] = self.block_heading.text().strip()
        block["text"] = self.block_text.toPlainText().strip()
        row = self.block_list.item(index)
        if row:
            row.setText(self._block_label(block, index))
            row.setToolTip(block["text"])

    def select_block(self, index):
        if index < 0 or index >= len(self._editing_blocks):
            self.current_block_index = -1
            return
        if self.current_block_index != index:
            self.save_current_block()
        self.current_block_index = index
        block = self._editing_blocks[index]
        self.block_heading.setText(str(block.get("heading", "")))
        self.block_text.setPlainText(str(block.get("text", "")))

    def add_block(self):
        if len(self._editing_blocks) >= self.MAX_BLOCKS_PER_SLIDE:
            self.editor_status.setText("Este slide já atingiu o limite de cinco blocos.")
            return
        self.save_current_block()
        self._editing_blocks.append({
            "heading": "Novo bloco",
            "text": "Escreva aqui a explicação deste bloco.",
        })
        self.refresh_block_list(len(self._editing_blocks) - 1)
        self.block_heading.setFocus()

    def remove_block(self):
        self.save_current_block()
        index = self.current_block_index
        if index < 0 or index >= len(self._editing_blocks):
            return
        del self._editing_blocks[index]
        self.refresh_block_list(min(index, len(self._editing_blocks) - 1))

    def move_block(self, delta):
        self.save_current_block()
        source = self.current_block_index
        target = source + delta
        if source < 0 or target < 0 or target >= len(self._editing_blocks):
            return
        self._editing_blocks[source], self._editing_blocks[target] = (
            self._editing_blocks[target], self._editing_blocks[source]
        )
        self.refresh_block_list(target)

    def save_current(self):
        if self.current_index < 0 or self.current_index >= len(self.plan.get("slides", [])):
            return
        self.save_current_block()
        item = self.plan["slides"][self.current_index]
        item["section"] = self.section.text().strip()
        item["title"] = self.title_edit.text().strip() or "Slide sem título"
        item["layout"] = self.layout_combo.currentText()
        item["lead"] = self.lead.toPlainText().strip()
        item["blocks"] = copy.deepcopy(self._editing_blocks)
        item["bullets"] = [
            str(block.get("text", "")).strip()
            for block in self._editing_blocks if str(block.get("text", "")).strip()
        ]
        item["takeaway"] = self.notes.toPlainText().strip()
        item["notes"] = item["takeaway"]
        row = self.slide_list.item(self.current_index)
        if row:
            row.setText(f"{self.current_index + 1:02d}   {item['title']}")

    def _refresh_image_status(self, item):
        image_path = str(item.get("image_path") or "").strip()
        exists = bool(image_path and Path(image_path).is_file())
        self.image_status.setText(
            Path(image_path).name if exists else "Nenhuma imagem local selecionada."
        )
        self.image_status.setToolTip(image_path if exists else "")
        self.remove_image_button.setEnabled(exists)

    def choose_slide_image(self):
        self.save_current()
        if self.current_index < 0:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar imagem do slide", str(Path.home()),
            "Imagens (*.jpg *.jpeg *.png *.webp)",
        )
        if not path:
            return
        try:
            stored_path = storage.import_local_image(path)
        except Exception as exc:
            QMessageBox.warning(self, "Imagem inválida", str(exc))
            return
        item = self.plan["slides"][self.current_index]
        item["image_path"] = stored_path
        item["image_credit"] = {
            "title": Path(path).name,
            "author": "Arquivo local fornecido pelo usuário",
            "license": "Licença não informada",
            "license_url": "",
            "source_url": "",
        }
        self._refresh_image_status(item)
        self.editor_status.setText(
            "Imagem local adicionada. Confira os créditos e a licença antes de redistribuir a apresentação."
        )

    def remove_slide_image(self):
        self.save_current()
        if self.current_index < 0:
            return
        item = self.plan["slides"][self.current_index]
        item.pop("image_path", None)
        item.pop("image_credit", None)
        self._refresh_image_status(item)
        self.editor_status.setText("Imagem removida deste slide.")

    def select_slide(self, index):
        if index < 0 or index >= len(self.plan.get("slides", [])):
            self.current_index = -1
            return
        if self.current_index != index:
            self.save_current()
        self.current_index = index
        item = self.plan["slides"][index]
        self.section.setText(item.get("section", ""))
        self.title_edit.setText(item.get("title", ""))
        legacy_layouts = {
            "standard": "image_right", "cards": "four_cards",
            "comparison": "split_text", "process": "three_columns",
        }
        layout = legacy_layouts.get(item.get("layout", "image_right"), item.get("layout", "image_right"))
        self.layout_combo.setCurrentText(layout)
        self.lead.setPlainText(item.get("lead", ""))
        self._editing_blocks = self._blocks_for_item(item)
        self.current_block_index = -1
        self.refresh_block_list(0)
        self.notes.setPlainText(item.get("takeaway", item.get("notes", "")))
        self._refresh_image_status(item)
        words = sum(word_count(str(block.get("text", ""))) for block in self._editing_blocks)
        self.editor_status.setText(
            f"Slide {index + 1} de {len(self.plan['slides'])}  •  {words} palavras nos blocos"
        )

    def move_slide(self, delta):
        self.save_current()
        source = self.current_index
        target = source + delta
        if source < 0 or target < 0 or target >= len(self.plan["slides"]):
            return
        self.plan["slides"][source], self.plan["slides"][target] = (
            self.plan["slides"][target], self.plan["slides"][source]
        )
        self.current_index = target
        self.refresh_list(target)

    def duplicate_slide(self):
        self.save_current()
        source = self.current_index
        if source < 0 or source >= len(self.plan.get("slides", [])):
            return
        duplicate = copy.deepcopy(self.plan["slides"][source])
        original_title = str(duplicate.get("title", "Slide sem título")).strip() or "Slide sem título"
        duplicate["title"] = original_title + " (cópia)"
        index = source + 1
        self.plan["slides"].insert(index, duplicate)
        self.current_index = index
        self.refresh_list(index)

    def add_slide(self):
        self.save_current()
        item = {
            "title": "Novo slide", "section": "Nova seção",
            "lead": "Apresente o contexto e explique por que este assunto merece atenção.",
            "blocks": [
                {"heading": "Contexto", "text": "Explique a origem e as condições que ajudam a compreender o assunto."},
                {"heading": "Desenvolvimento", "text": "Descreva o processo principal e apresente um exemplo concreto."},
                {"heading": "Consequências", "text": "Mostre os efeitos e relacione o tema ao restante da apresentação."},
            ],
            "bullets": [
                "Explique a origem e as condições que ajudam a compreender o assunto.",
                "Descreva o processo principal e apresente um exemplo concreto.",
                "Mostre os efeitos e relacione o tema ao restante da apresentação.",
            ],
            "layout": "text_focus",
            "takeaway": "Finalize com a ideia central que o público deve guardar.",
            "notes": "Finalize com a ideia central que o público deve guardar.",
        }
        index = max(0, self.current_index + 1)
        self.plan["slides"].insert(index, item)
        self.current_index = index
        self.refresh_list(index)

    def remove_slide(self):
        self.save_current()
        if len(self.plan.get("slides", [])) <= 1:
            QMessageBox.warning(self, "Não permitido", "O projeto precisa manter ao menos um slide.")
            return
        index = self.current_index
        if index < 0:
            return
        del self.plan["slides"][index]
        self.current_index = min(index, len(self.plan["slides"]) - 1)
        self.refresh_list(self.current_index)

    def set_regeneration_busy(self, busy):
        for widget in (
            self.slide_list, self.up_button, self.down_button, self.add_button,
            self.duplicate_button, self.remove_button, self.section, self.title_edit,
            self.layout_combo, self.lead, self.block_list, self.block_heading,
            self.block_text, self.block_up_button, self.block_down_button,
            self.block_remove_button, self.notes, self.image_button,
            self.remove_image_button, self.save_button, self.cancel_button,
            self.export_button, self.regen_button,
        ):
            widget.setEnabled(not busy)
        self.block_add_button.setEnabled(
            not busy and len(self._editing_blocks) < self.MAX_BLOCKS_PER_SLIDE
        )
        if not busy and 0 <= self.current_index < len(self.plan.get("slides", [])):
            self._refresh_image_status(self.plan["slides"][self.current_index])

    def regenerate_current(self):
        self.save_current()
        if self.current_index < 0:
            return
        target_index = self.current_index
        self.set_regeneration_busy(True)
        self.editor_status.setText(f"A IA está reescrevendo o slide {target_index + 1}...")
        self.worker = Worker(regenerate_slide, (self.settings, self.plan, target_index))
        self.worker.done.connect(
            lambda item, index=target_index: self.regenerated(item, index)
        )
        self.worker.failed.connect(self.regeneration_failed)
        self.worker.progress.connect(self.editor_status.setText)
        self.worker.start()

    def regenerated(self, item, target_index=None):
        index = self.current_index if target_index is None else target_index
        if index < 0 or index >= len(self.plan.get("slides", [])):
            self.set_regeneration_busy(False)
            self.editor_status.setText("O slide original não existe mais; a resposta foi descartada.")
            return
        selected_row = max(0, self.slide_list.currentRow())
        self.plan["slides"][index] = item
        self.set_regeneration_busy(False)
        self.refresh_list(selected_row)
        self.editor_status.setText(f"Slide {index + 1} regenerado. Confira o texto antes de exportar.")

    def regeneration_failed(self, error):
        self.set_regeneration_busy(False)
        self.editor_status.setText("Não foi possível regenerar o slide.")
        QMessageBox.critical(self, "Falha na regeneração", error)

    def reject(self):
        if self.worker is not None and self.worker.isRunning():
            self.editor_status.setText(
                "A IA ainda está trabalhando. Aguarde a conclusão antes de fechar o editor."
            )
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            event.ignore()
            self.editor_status.setText(
                "A IA ainda está trabalhando. Aguarde a conclusão antes de fechar o editor."
            )
            return
        super().closeEvent(event)

    def save_current_project(self):
        self.save_current()
        try:
            path = save_edited_project(self.plan)
            self.editor_status.setText("Projeto salvo em: " + str(path))
            QMessageBox.information(self, "Projeto salvo", str(path))
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar", str(exc))

    def accept_export(self):
        self.save_current()
        if not self.plan.get("slides"):
            QMessageBox.warning(self, "Projeto vazio", "Adicione ao menos um slide.")
            return
        if self.plan.get("generation_status") in ("interrupted", "in_progress"):
            answer = QMessageBox.warning(
                self,
                "Projeto incompleto",
                "Este projeto cont\u00e9m apenas os slides que foram conclu\u00eddos antes da interrup\u00e7\u00e3o. "
                "Revise a quantidade e o conte\u00fado antes de exportar.\n\nDeseja continuar com a revis\u00e3o?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.plan["generation_status"] = "reviewed_partial"
        if self.worker is not None and self.worker.isRunning():
            return
        self.set_regeneration_busy(True)
        self.editor_status.setText("Revis\u00e3o autom\u00e1tica iniciada. O PowerPoint ainda n\u00e3o foi exportado.")
        self.worker = Worker(run_presentation_review, (self.settings, self.plan))
        self.worker.done.connect(self.review_completed)
        self.worker.failed.connect(self.review_failed)
        self.worker.progress.connect(self.editor_status.setText)
        self.worker.cancelled.connect(self.review_cancelled)
        self.worker.start()

    def _review_findings_text(self, findings):
        lines = []
        for finding in findings[:40]:
            severity = str(finding.get("severity", "info")).upper()
            slide = finding.get("slide")
            location = f"Slide {slide}" if slide else "Apresenta\u00e7\u00e3o"
            category = str(finding.get("category", "revis\u00e3o")).capitalize()
            lines.append(f"[{severity}] {location} - {category}: {finding.get('message', '')}")
            suggestion = str(finding.get("suggestion", "") or "").strip()
            if suggestion:
                lines.append(f"  Sugest\u00e3o: {suggestion}")
        if len(findings) > 40:
            lines.append(f"... e mais {len(findings) - 40} apontamentos.")
        return "\n".join(lines)

    def review_completed(self, report):
        self.set_regeneration_busy(False)
        findings = report.get("findings", []) if isinstance(report, dict) else []
        summary = report.get("summary", {}) if isinstance(report, dict) else {}
        ai_error = str(report.get("ai_error", "") or "") if isinstance(report, dict) else ""
        ai_reviewed = bool(report.get("ai_reviewed")) if isinstance(report, dict) else False
        self.editor_status.setText(
            f"Revis\u00e3o conclu\u00edda: {len(findings)} apontamentos. "
            + ("An\u00e1lise sem\u00e2ntica da IA conclu\u00edda." if ai_reviewed else "An\u00e1lise sem\u00e2ntica indispon\u00edvel.")
        )
        if not findings and not ai_error:
            QMessageBox.information(
                self,
                "Revis\u00e3o conclu\u00edda",
                "Nenhum problema evidente foi encontrado nas verifica\u00e7\u00f5es de texto, estrutura, imagens e coer\u00eancia. "
                "A apresenta\u00e7\u00e3o ser\u00e1 encaminhada para exporta\u00e7\u00e3o.",
            )
            self.accept()
            return

        total_high = int(summary.get("high", 0) or 0)
        total_warning = int(summary.get("warning", 0) or 0)
        total_info = int(summary.get("info", 0) or 0)
        box = QMessageBox(self)
        box.setWindowTitle("Revis\u00e3o autom\u00e1tica da apresenta\u00e7\u00e3o")
        box.setIcon(QMessageBox.Icon.Warning if findings else QMessageBox.Icon.Information)
        if findings:
            box.setText(f"A revis\u00e3o encontrou {len(findings)} ponto(s) para conferir.")
            informative = (
                f"{total_high} priorit\u00e1rio(s), {total_warning} aviso(s) e {total_info} observa\u00e7\u00e3o(\u00f5es). "
                "Confira os detalhes. Voc\u00ea pode voltar ao editor ou exportar mesmo assim."
            )
            if ai_error:
                informative += "\\n\\nA an\u00e1lise sem\u00e2ntica da IA n\u00e3o foi conclu\u00edda; os apontamentos abaixo s\u00e3o das verifica\u00e7\u00f5es locais."
            box.setInformativeText(informative)
            box.setDetailedText(self._review_findings_text(findings))
        else:
            box.setText("As verifica\u00e7\u00f5es autom\u00e1ticas foram conclu\u00eddas, mas a an\u00e1lise sem\u00e2ntica da IA n\u00e3o ficou dispon\u00edvel.")
            box.setInformativeText(ai_error[:700] + "\n\nDeseja exportar mesmo assim?")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText("Exportar mesmo assim")
        box.button(QMessageBox.StandardButton.No).setText("Voltar ao editor")
        if box.exec() == QMessageBox.StandardButton.Yes:
            self.accept()

    def review_failed(self, error):
        self.set_regeneration_busy(False)
        self.editor_status.setText("A revis\u00e3o autom\u00e1tica falhou; o projeto continua aberto.")
        answer = QMessageBox.warning(
            self,
            "Falha na revis\u00e3o",
            "N\u00e3o foi poss\u00edvel concluir a revis\u00e3o autom\u00e1tica. "
            "O projeto permanece intacto.\n\n" + str(error)[:1200] + "\n\nDeseja exportar sem a revis\u00e3o?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.accept()

    def review_cancelled(self, message):
        self.set_regeneration_busy(False)
        self.editor_status.setText("Revis\u00e3o cancelada. Nenhum arquivo foi exportado.")

class CreatePage(QWidget):
    generate_requested = Signal(dict)
    cancel_requested = Signal()

    def __init__(self, settings):
        super().__init__()
        self.setObjectName("CreatePage")
        self.settings = settings
        self.theme = settings.get("theme", "Editorial")
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 28, 34, 28)
        root.setSpacing(16)
        title = QLabel("Crie uma apresentação com profundidade")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Transforme um tema, referências e instruções em um roteiro editável e um PowerPoint pronto.")
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(2, 4, 12, 4)
        layout.setSpacing(16)

        content_card = QFrame()
        content_card.setObjectName("SurfaceCard")
        form = QVBoxLayout(content_card)
        form.setContentsMargins(22, 20, 22, 20)
        form.setSpacing(12)
        form.addWidget(self.section_title("01", "Conteúdo e objetivo"))
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("Ex.: Revolução Francesa: causas, fases, personagens e impactos")
        self.topic.setMinimumHeight(46)
        self.audience = QComboBox()
        self.audience.addItems([
            "Ensino fundamental", "Ensino médio", "Ensino técnico",
            "Graduação", "Profissional", "Público geral"
        ])
        self.presentation_type = QComboBox()
        self.template_description = QLabel()
        self.template_description.setObjectName("MutedLabel")
        self.template_description.setWordWrap(True)
        self.import_template_button = QPushButton("Importar modelo JSON")
        self.import_template_button.clicked.connect(self.import_template)
        self.reload_templates()
        self.presentation_type.currentIndexChanged.connect(self.update_template_description)
        self.update_template_description()
        self.count = QSpinBox()
        self.count.setRange(3, 24)
        self.count.setValue(12)
        self.depth = QComboBox()
        self.depth.addItems(["Equilibrado", "Detalhado", "Aprofundado"])
        self.depth.setCurrentText("Detalhado")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        grid.addWidget(self.field("Tema principal"), 0, 0)
        grid.addWidget(self.topic, 1, 0, 1, 2)
        grid.addWidget(self.field("Público"), 2, 0)
        grid.addWidget(self.field("Modelo de apresentação"), 2, 1)
        grid.addWidget(self.audience, 3, 0)
        grid.addWidget(self.presentation_type, 3, 1)
        grid.addWidget(self.template_description, 4, 1)
        grid.addWidget(self.import_template_button, 5, 1)
        grid.addWidget(self.field("Slides de conteúdo"), 6, 0)
        grid.addWidget(self.field("Profundidade"), 6, 1)
        grid.addWidget(self.count, 7, 0)
        grid.addWidget(self.depth, 7, 1)
        form.addLayout(grid)
        self.extra = QTextEdit()
        self.extra.setPlaceholderText(
            "Detalhe o que precisa aparecer: períodos, conceitos, exemplos, comparações, dados, "
            "perguntas para discussão, nível de detalhe ou fontes obrigatórias..."
        )
        self.extra.setMinimumHeight(100)
        form.addWidget(self.field("Orientações e recortes específicos"))
        form.addWidget(self.extra)
        layout.addWidget(content_card)

        research_card = QFrame()
        research_card.setObjectName("SurfaceCard")
        research_layout = QVBoxLayout(research_card)
        research_layout.setContentsMargins(22, 18, 22, 18)
        research_layout.addWidget(self.section_title("02", "Pesquisa e referências"))
        self.web_search = QCheckBox("Pesquisar na web e usar fontes como contexto")
        self.web_search.setChecked(True)
        research_layout.addWidget(self.web_search)
        research_info = QLabel(
            "Busca páginas e referências em texto e procura imagens de licença aberta no Openverse. "
            "As imagens recebem crédito de autoria, licença e link de origem diretamente no slide."
        )
        research_info.setObjectName("MutedLabel")
        research_info.setWordWrap(True)
        research_layout.addWidget(research_info)
        research_layout.addWidget(self.field("Documentos locais (opcional)"))
        document_info = QLabel(
            "Adicione PDF, DOCX, PPTX, TXT ou Markdown. A leitura e a seleção de trechos são locais. "
            "Os trechos selecionados entram no contexto da IA; no modo API, são enviados ao provedor configurado."
        )
        document_info.setObjectName("MutedLabel")
        document_info.setWordWrap(True)
        research_layout.addWidget(document_info)
        self.document_paths = []
        self.documents_list = QListWidget()
        self.documents_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.documents_list.setMaximumHeight(112)
        research_layout.addWidget(self.documents_list)
        document_buttons = QHBoxLayout()
        self.add_documents_button = QPushButton("Adicionar arquivos")
        self.add_documents_button.clicked.connect(self.add_documents)
        self.remove_documents_button = QPushButton("Remover selecionados")
        self.remove_documents_button.clicked.connect(self.remove_documents)
        self.clear_documents_button = QPushButton("Limpar")
        self.clear_documents_button.clicked.connect(self.clear_documents)
        document_buttons.addWidget(self.add_documents_button)
        document_buttons.addWidget(self.remove_documents_button)
        document_buttons.addWidget(self.clear_documents_button)
        document_buttons.addStretch()
        research_layout.addLayout(document_buttons)
        layout.addWidget(research_card)

        design_card = QFrame()
        design_card.setObjectName("SurfaceCard")
        design_layout = QVBoxLayout(design_card)
        design_layout.setContentsMargins(22, 18, 22, 20)
        design_layout.addWidget(self.section_title("03", "Identidade visual"))
        theme_grid = QGridLayout()
        theme_grid.setSpacing(12)
        self.tiles = {}
        descriptions = {
            "Midnight": "Contraste escuro e acentos digitais.",
            "Editorial": "Visual de revista e material didático.",
            "Aurora": "Tons frios, limpos e contemporâneos.",
            "Minimal": "Neutro, discreto e focado no texto.",
            "Oceanic": "Azul oceano e verde-água, ideal para ciência.",
            "Terracota": "Tons quentes e naturais, com estilo editorial.",
            "Esmeralda": "Verdes elegantes para sustentabilidade e negócios.",
            "Sunset": "Rosa e âmbar para apresentações criativas.",
            "Blueprint": "Azul técnico para tecnologia e engenharia.",
            "Lavanda": "Roxo suave para educação e temas criativos."
        }
        for i, name in enumerate(THEMES):
            tile = ThemeTile(name, descriptions[name])
            tile.clicked.connect(self.select_theme)
            self.tiles[name] = tile
            theme_grid.addWidget(tile, i // 3, i % 3)
        design_layout.addLayout(theme_grid)
        layout.addWidget(design_card)

        action_card = QFrame()
        action_card.setObjectName("SurfaceCard")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(22, 18, 22, 18)
        row = QHBoxLayout()
        self.generate_button = QPushButton("Criar apresentação")
        self.generate_button.setProperty("primary", True)
        self.generate_button.setMinimumHeight(48)
        self.generate_button.setMinimumWidth(230)
        self.generate_button.clicked.connect(self.request_generate)
        row.addWidget(self.generate_button)
        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setMinimumHeight(48)
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(self.request_cancel)
        row.addWidget(self.cancel_button)
        self.status = QLabel("IA local integrada em CPU • Pesquisa na web opcional")
        self.status.setObjectName("MutedLabel")
        row.addWidget(self.status, 1)
        action_layout.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        action_layout.addWidget(self.progress)
        layout.addWidget(action_card)
        layout.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        self.select_theme(self.theme)

    def field(self, label):
        widget = QLabel(label)
        widget.setObjectName("FieldLabel")
        return widget

    def section_title(self, number, title):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        pill = QLabel(number)
        pill.setObjectName("StepPill")
        pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pill.setFixedSize(30, 30)
        text = QLabel(title)
        text.setObjectName("SectionTitle")
        layout.addWidget(pill)
        layout.addWidget(text)
        layout.addStretch()
        return row

    def reload_templates(self, selected_id=None):
        templates = list_templates()
        self._templates_by_id = {item["id"]: item for item in templates}
        current = selected_id or (
            self.presentation_type.currentData() if self.presentation_type.count() else None
        )
        self.presentation_type.blockSignals(True)
        self.presentation_type.clear()
        for item in templates:
            self.presentation_type.addItem(item["name"], item["id"])
        target = self.presentation_type.findData(current) if current else -1
        if target < 0:
            target = self.presentation_type.findData("aula-didatica")
        self.presentation_type.setCurrentIndex(max(0, target))
        self.presentation_type.blockSignals(False)
        self.update_template_description()

    def update_template_description(self, *_):
        template = getattr(self, "_templates_by_id", {}).get(self.presentation_type.currentData())
        if template is None:
            self.template_description.setText("")
            return
        stages = " → ".join(template["sequence"])
        self.template_description.setText(template["description"] + "\nSequência: " + stages)

    def import_template(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar modelo declarativo", str(Path.home()), "Modelo JSON (*.json)"
        )
        if not path:
            return
        try:
            template = import_template_file(path)
            self.reload_templates(template["id"])
            QMessageBox.information(
                self, "Modelo importado",
                f"'{template['name']}' foi adicionado à lista de modelos locais.",
            )
        except (TemplateValidationError, OSError) as exc:
            QMessageBox.warning(self, "Não foi possível importar o modelo", str(exc))

    def select_theme(self, theme):
        self.theme = theme
        for name, tile in self.tiles.items():
            tile.set_selected(name == theme)

    def add_documents(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Adicionar documentos como fontes",
            str(Path.home()),
            "Documentos suportados (*.pdf *.docx *.pptx *.txt *.md);;Todos os arquivos (*.*)",
        )
        accepted = {".pdf", ".docx", ".pptx", ".txt", ".md"}
        for raw_path in paths:
            path = str(Path(raw_path).expanduser().resolve())
            if Path(path).suffix.casefold() not in accepted:
                continue
            if path.casefold() in {item.casefold() for item in self.document_paths}:
                continue
            if len(self.document_paths) >= 10:
                QMessageBox.information(
                    self, "Limite de arquivos",
                    "É possível adicionar até 10 documentos por apresentação.",
                )
                break
            self.document_paths.append(path)
            item = QListWidgetItem(Path(path).name)
            item.setToolTip(path)
            self.documents_list.addItem(item)

    def remove_documents(self):
        rows = sorted(
            {self.documents_list.row(item) for item in self.documents_list.selectedItems()},
            reverse=True,
        )
        for row in rows:
            self.documents_list.takeItem(row)
            self.document_paths.pop(row)

    def clear_documents(self):
        self.document_paths.clear()
        self.documents_list.clear()

    def request_generate(self):
        if not self.topic.text().strip():
            QMessageBox.warning(self, "Tema ausente", "Informe o tema da apresentação.")
            return
        payload = {
            "topic": self.topic.text().strip(),
            "audience": self.audience.currentText(),
            "count": self.count.value(),
            "theme": self.theme,
            "extra": self.extra.toPlainText().strip(),
            "use_web": self.web_search.isChecked(),
            "depth": self.depth.currentText(),
            "presentation_type": self.presentation_type.currentText(),
            "template_id": self.presentation_type.currentData(),
            "documents": list(self.document_paths),
        }
        self.generate_requested.emit(payload)

    def request_cancel(self):
        self.cancel_button.setEnabled(False)
        self.status.setText("Cancelando... aguarde a interrupção da IA.")
        self.cancel_requested.emit()

    def set_busy(self, busy, status=None):
        self.generate_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        if not busy:
            self.cancel_button.setEnabled(True)
        self.progress.setVisible(busy)
        if status:
            self.status.setText(status)

class LibraryPage(QWidget):
    open_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("LibraryPage")
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 28, 34, 28)
        title = QLabel("Sua biblioteca")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Projetos salvos localmente neste computador.")
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)
        card = QFrame()
        card.setObjectName("SurfaceCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        row = QHBoxLayout()
        row.addWidget(QLabel("PROJETOS RECENTES"))
        row.addStretch()
        refresh = QPushButton("Atualizar")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        open_file = QPushButton("Abrir projeto...")
        open_file.clicked.connect(self.open_file)
        row.addWidget(open_file)
        layout.addLayout(row)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda item: self.open_requested.emit(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.list, 1)
        self.open_button = QPushButton("Abrir projeto selecionado")
        self.open_button.clicked.connect(self.open_selected)
        layout.addWidget(self.open_button)
        root.addWidget(card, 1)
        self.refresh()

    def refresh(self):
        self.list.clear()
        storage.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        files = sorted(storage.PROJECTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for path in files[:100]:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                title = data.get("title", path.stem)
                count = len(data.get("slides", []))
                modified = datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
                recovery_status = data.get("generation_status")
                recovery_tag = (
                    "⚠ RECUPERAÇÃO • "
                    if recovery_status in ("interrupted", "in_progress")
                    else "PARCIAL REVISADO • " if recovery_status == "reviewed_partial"
                    else ""
                )
                row = QListWidgetItem(f"{recovery_tag}{title}   •   {count} slides   •   {modified}")
                row.setData(Qt.ItemDataRole.UserRole, str(path))
                self.list.addItem(row)
            except Exception:
                continue
        if not files:
            self.list.addItem(QListWidgetItem("Nenhum projeto salvo ainda."))

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir projeto SlideForge", str(storage.PROJECTS_DIR), "Projeto SlideForge (*.json)")
        if path:
            self.open_requested.emit(path)

    def open_selected(self):
        item = self.list.currentItem()
        path = item.data(Qt.ItemDataRole.UserRole) if item else None
        if path:
            self.open_requested.emit(path)

class GpuScanWorker(QThread):
    completed = Signal(object)

    def run(self):
        try:
            self.completed.emit(list_gpu_devices())
        except Exception:
            self.completed.emit([])


class SettingsPage(QWidget):
    save_requested = Signal(dict)
    theme_changed = Signal(bool)

    def __init__(self, settings):
        super().__init__()
        self.setObjectName("SettingsPage")
        # Keep settings usable on shorter displays: the entire page scrolls.
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        scroll = QScrollArea(self)
        scroll.setObjectName("SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        body.setObjectName("SettingsBody")
        content = QVBoxLayout(body)
        content.setContentsMargins(34, 28, 34, 28)
        content.setSpacing(16)
        scroll.setWidget(body)
        root.addWidget(scroll)
        root = content

        title = QLabel("Configurações")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Ajuste a aparência e o mecanismo de IA do SlideForge.")
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        appearance_card = QFrame()
        appearance_card.setObjectName("SurfaceCard")
        appearance_layout = QVBoxLayout(appearance_card)
        appearance_layout.setContentsMargins(22, 18, 22, 18)
        appearance_layout.setSpacing(10)
        appearance_title = QLabel("Aparência")
        appearance_title.setObjectName("SectionTitle")
        appearance_layout.addWidget(appearance_title)
        self.theme_switch = QCheckBox("Modo escuro")
        self.theme_switch.setObjectName("ThemeSwitch")
        self.theme_switch.setChecked(settings.get("ui_theme", "light") == "dark")
        self.theme_switch.toggled.connect(self.theme_changed.emit)
        appearance_layout.addWidget(self.theme_switch)
        appearance_hint = QLabel("Altera imediatamente as cores da interface e mantém a preferência salva.")
        appearance_hint.setObjectName("MutedLabel")
        appearance_hint.setWordWrap(True)
        appearance_layout.addWidget(appearance_hint)
        root.addWidget(appearance_card)

        ai_card = QFrame()
        ai_card.setObjectName("SurfaceCard")
        ai_layout = QVBoxLayout(ai_card)
        ai_layout.setContentsMargins(22, 22, 22, 22)
        ai_layout.setSpacing(12)
        ai_title = QLabel("Mecanismo de IA")
        ai_title.setObjectName("SectionTitle")
        ai_layout.addWidget(ai_title)

        form = QFormLayout()
        self.mode = QComboBox()
        self.mode.addItems(["Local (IA integrada)", "Online (API compatível)"])
        self.mode.setCurrentText(settings.get("mode", "Local (IA integrada)"))
        self.url = QLineEdit(settings.get("url", ""))
        self._api_model = str(settings.get("model", "Qwen2.5-7B-Instruct (Q4_K_M)"))
        self.model_layer_count = GPU_MAX_LAYERS
        self.model_display_name = self._api_model
        self.model = QLineEdit(self._api_model)
        self.key = QLineEdit(settings.get("key", ""))
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Modo de IA", self.mode)
        form.addRow("URL base", self.url)
        form.addRow("Modelo", self.model)
        form.addRow("Chave API", self.key)
        ai_layout.addLayout(form)
        root.addWidget(ai_card)

        acceleration_card = QFrame()
        acceleration_card.setObjectName("SurfaceCard")
        acceleration_layout = QVBoxLayout(acceleration_card)
        acceleration_layout.setContentsMargins(22, 22, 22, 22)
        acceleration_layout.setSpacing(12)
        acceleration_title = QLabel("Aceleração de hardware")
        acceleration_title.setObjectName("SectionTitle")
        acceleration_layout.addWidget(acceleration_title)

        self.backend = QComboBox()
        self.backend.addItem("CPU — recomendado", "CPU")
        self.backend.addItem("GPU Vulkan", "GPU")
        self.backend.setMinimumHeight(42)
        self.backend.setMinimumContentsLength(26)
        self.backend.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        saved_backend = str(settings.get("inference_backend", "CPU")).upper()
        self.backend.setCurrentIndex(1 if saved_backend == "GPU" else 0)

        self.gpu_device = QComboBox()
        self.gpu_device.setMinimumHeight(42)
        self.gpu_device.addItem("Detecção automática", "")
        saved_gpu_device = str(settings.get("gpu_device", ""))
        self.gpu_layers = QSpinBox()
        # Start wide enough for any custom GGUF; update_model_identity narrows
        # the control only after reading the selected model's actual metadata.
        self.gpu_layers.setRange(1, MAX_GPU_LAYERS)
        self.gpu_layers.setValue(max(1, min(MAX_GPU_LAYERS, int(settings.get("gpu_layers", 8) or 8))))
        self.gpu_layers.setSuffix(" camadas")
        self.gpu_layers.setMinimumHeight(42)
        self.gpu_layers.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.gpu_layers.setToolTip(
            "Quantidade de camadas Transformer do modelo GGUF selecionado que o llama.cpp "
            "tenta manter na VRAM. Mais camadas consomem mais memória de vídeo."
        )
        self.offload_help = QLabel(
            "O offload define quantas camadas Transformer do modelo selecionado serão mantidas "
            "na VRAM. O restante permanece na CPU. Mais camadas podem acelerar a inferência, "
            "mas consomem mais memória de vídeo. A quantidade total é lida dos metadados GGUF. "
            "Salve a configuração para aplicar a alteração na próxima geração local."
        )
        self.offload_help.setObjectName("MutedLabel")
        self.offload_help.setWordWrap(True)
        self.offload_help.setMinimumHeight(58)
        self.offload_help.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        # Device enumeration starts only after opening Settings, in a worker thread.
        self.gpu_devices = []
        self.vulkan_devices = []
        self._saved_gpu_device = saved_gpu_device
        self._gpu_scan_done = False
        self._gpu_scan_worker = None
        self.gpu_info = QLabel(
            "A detecção Vulkan será realizada ao abrir esta tela. "
            "Isso não atrasa a inicialização do SlideForge."
        )
        self.gpu_info.setWordWrap(True)
        self.gpu_info.setObjectName("MutedLabel")
        warning = QLabel(
            "A compatibilidade e a estabilidade dependem do driver e da placa de vídeo. "
            "Em um teste anterior neste computador houve perda de sinal de vídeo. "
            "Salve seus trabalhos antes de usar a GPU. Se houver falhas, selecione CPU."
        )
        warning.setWordWrap(True)
        warning.setMinimumHeight(76)
        warning.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        warning.setObjectName("WarningLabel")
        self.gpu_warning = warning

        self.ctx_size = QSpinBox()
        self.ctx_size.setRange(MIN_CTX_SIZE, MAX_CTX_SIZE)
        self.ctx_size.setSingleStep(1024)
        self.ctx_size.setValue(int(settings.get("ctx_size", 8192) or 8192))
        self.ctx_size.setSuffix(" tokens")
        self.ctx_size.setMinimumHeight(42)
        self.ctx_size.setToolTip(
            "Tamanho do contexto do llama.cpp. Valores maiores aceitam mais texto, "
            "mas consomem mais memória."
        )
        self.model_path = QLineEdit(settings.get("model_path", ""))
        self.model_path.setPlaceholderText("Vazio = Qwen2.5-7B-Instruct baixado automaticamente")
        self.model_path.setToolTip("Caminho de um arquivo .gguf próprio (opcional).")
        browse_model = QPushButton("Procurar...")
        browse_model.clicked.connect(self.browse_model_file)
        model_row = QHBoxLayout()
        model_row.addWidget(self.model_path, 1)
        model_row.addWidget(browse_model)
        self.model_path.editingFinished.connect(self.update_model_identity)
        self.searxng_url = QLineEdit(settings.get("searxng_url", ""))
        self.searxng_url.setPlaceholderText("Opcional: https://sua-instancia-searxng (vazio = DuckDuckGo)")
        self.searxng_url.setToolTip(
            "Instância SearXNG com formato JSON habilitado. Se falhar, o SlideForge usa o DuckDuckGo."
        )
        acceleration_form = QFormLayout()
        acceleration_form.addRow("Processador de inferência", self.backend)
        acceleration_form.addRow("Offload inicial", self.gpu_layers)
        acceleration_form.addRow("Contexto", self.ctx_size)
        acceleration_form.addRow("Modelo GGUF próprio", model_row)
        acceleration_form.addRow("Pesquisa (SearXNG)", self.searxng_url)
        acceleration_layout.addLayout(acceleration_form)
        acceleration_layout.addWidget(self.offload_help)
        acceleration_layout.addWidget(self.gpu_info)

        self.acceleration_state = QLabel()
        self.acceleration_state.setObjectName("BackendStatus")
        self.acceleration_state.setWordWrap(True)
        self.acceleration_state.setMinimumHeight(32)
        acceleration_layout.addWidget(self.acceleration_state)
        acceleration_layout.addWidget(warning)
        root.addWidget(acceleration_card)

        info = QLabel(
            "A detecção Vulkan apenas lista a placa disponível. A inferência usa GPU somente "
            "quando GPU Vulkan está selecionada e a configuração é salva."
        )
        info.setWordWrap(True)
        info.setObjectName("MutedLabel")
        root.addWidget(info)

        button = QPushButton("Salvar configurações")
        button.setProperty("primary", True)
        button.clicked.connect(self.save)
        root.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        root.addStretch()

        self.mode.currentTextChanged.connect(self.mode_changed)
        self.backend.currentIndexChanged.connect(self.backend_changed)
        self.mode_changed(self.mode.currentText())
        self.update_model_identity()
        self.backend_changed()
        self.backend.currentIndexChanged.connect(self.update_acceleration_state)
        self.gpu_layers.valueChanged.connect(self.update_acceleration_state)
        self.update_acceleration_state()

    def browse_model_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Escolher modelo GGUF", self.model_path.text() or str(Path.home()),
            "Modelos GGUF (*.gguf)"
        )
        if path:
            self.model_path.setText(path)
            self.update_model_identity()

    def update_model_identity(self):
        """Synchronize the visible model name and offload limit with the selected GGUF."""
        selected_path = self.model_path.text().strip()
        info = inspect_gguf_model(selected_path) if selected_path else inspect_gguf_model("")
        self.model_display_name = str(info.get("name") or "Modelo GGUF personalizado")
        self.model_layer_count = info.get("layers")
        if self.model_layer_count is None and not selected_path:
            self.model_layer_count = GPU_MAX_LAYERS
        local = self.mode.currentText().startswith("Local")
        if local:
            self.model.setText(self.model_display_name)
            self.model.setReadOnly(True)
            self.model.setToolTip(selected_path or "Modelo Qwen2.5-7B integrado do SlideForge")
        else:
            self.model.setReadOnly(False)
            self.model.setToolTip("Identificador do modelo fornecido pela API.")
        layer_limit = self.model_layer_count or MAX_GPU_LAYERS
        current_layers = self.gpu_layers.value()
        self.gpu_layers.setRange(1, max(1, int(layer_limit)))
        if current_layers > layer_limit:
            self.gpu_layers.setValue(int(layer_limit))
        if self.model_layer_count:
            self.offload_help.setText(
                f"Modelo detectado: {self.model_display_name}. "
                f"Arquitetura com {self.model_layer_count} camadas Transformer. "
                "O offload define quantas camadas ser\u00e3o carregadas na VRAM; "
                "o restante permanece na CPU. Valores maiores consomem mais mem\u00f3ria de v\u00eddeo. "
                "Salve para aplicar a configura\u00e7\u00e3o na pr\u00f3xima gera\u00e7\u00e3o local."
            )
        else:
            self.offload_help.setText(
                f"Modelo selecionado: {self.model_display_name}. "
                "N\u00e3o foi poss\u00edvel ler o total de camadas dos metadados GGUF. "
                "O controle permite ajustar o offload, mas o total aparecer\u00e1 como desconhecido. "
                "Valores maiores consomem mais VRAM. Salve para aplicar na pr\u00f3xima gera\u00e7\u00e3o local."
            )
        self.update_acceleration_state()

    def start_gpu_scan(self):
        if self._gpu_scan_done:
            return
        if self._gpu_scan_worker is not None and self._gpu_scan_worker.isRunning():
            return
        self.gpu_info.setText("Detectando dispositivos Vulkan em segundo plano...")
        self._gpu_scan_worker = GpuScanWorker(self)
        self._gpu_scan_worker.completed.connect(self.gpu_scan_finished)
        self._gpu_scan_worker.start()

    def gpu_scan_finished(self, devices):
        self.gpu_devices = list(devices or [])
        self.vulkan_devices = [
            item for item in self.gpu_devices
            if str(item).lower().startswith("vulkan")
        ]
        self._gpu_scan_done = True
        self.gpu_device.blockSignals(True)
        self.gpu_device.clear()
        self.gpu_device.addItem("Detecção automática", "")
        for device in self.vulkan_devices:
            device_id = str(device).split(":", 1)[0].strip()
            self.gpu_device.addItem(str(device), device_id)
        saved_index = self.gpu_device.findData(str(getattr(self, "_saved_gpu_device", "")))
        if saved_index >= 0:
            self.gpu_device.setCurrentIndex(saved_index)
        self.gpu_device.blockSignals(False)
        gpu_item = self.backend.model().item(1)
        if gpu_item is not None:
            gpu_item.setEnabled(bool(self.vulkan_devices))
        if self.vulkan_devices:
            self.gpu_info.setText("GPU Vulkan detectada: " + "; ".join(self.vulkan_devices))
        else:
            self.gpu_info.setText("Nenhuma GPU Vulkan compatível foi detectada pelo runtime.")
            if self.backend.currentData() == "GPU":
                self.backend.setCurrentIndex(0)
        self.mode_changed(self.mode.currentText())
        self.backend_changed()
        self.update_acceleration_state()

    def update_acceleration_state(self, *_):
        local = self.mode.currentText().startswith("Local")
        if not local:
            message = "IA online selecionada - aceleração local não será utilizada."
        elif self.backend.currentData() == "GPU":
            total = self.model_layer_count if self.model_layer_count else "desconhecido"
            message = (
                f"Configuração atual: GPU Vulkan - "
                f"{self.gpu_layers.value()} de {total} camadas solicitadas para a VRAM."
            )
        else:
            message = "Configuração atual: CPU - inferência sem offload para a GPU."
        self.acceleration_state.setText(message)

    def mode_changed(self, value):
        local = value.startswith("Local")
        self.url.setEnabled(not local)
        self.model.setEnabled(True)
        self.key.setEnabled(not local)
        self.backend.setEnabled(local)
        if self._gpu_scan_done:
            gpu_item = self.backend.model().item(1)
            if gpu_item is not None:
                gpu_item.setEnabled(bool(self.vulkan_devices))
        self.gpu_layers.setEnabled(local and self.backend.currentData() == "GPU")
        self.gpu_device.setEnabled(local and self.backend.currentData() == "GPU")
        self.ctx_size.setEnabled(local)
        self.model_path.setEnabled(local)
        if local:
            if not self.model.isReadOnly():
                self._api_model = self.model.text().strip() or self._api_model
            self.url.setText("")
            self.key.clear()
            self.update_model_identity()
        else:
            self.model.setReadOnly(False)
            self.model.setText(self._api_model)

    def backend_changed(self, *_):
        use_gpu = self.backend.currentData() == "GPU"
        self.gpu_layers.setEnabled(use_gpu and self.mode.currentText().startswith("Local"))
        self.gpu_device.setEnabled(use_gpu and self.mode.currentText().startswith("Local"))

    def save(self):
        local = self.mode.currentText().startswith("Local")
        backend = self.backend.currentData() if local else "CPU"
        if backend == "GPU":
            if not self.vulkan_devices:
                QMessageBox.warning(self, "GPU indisponível", "O runtime não detectou uma GPU Vulkan.")
                return
            answer = QMessageBox.warning(
                self,
                "Ativar GPU",
                "A GPU será usada na próxima geração local. Neste computador já ocorreu perda de sinal "
                "de vídeo em um teste anterior. Salve seus trabalhos antes de continuar.\n\n"
                "Deseja salvar esta configuração?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        if not local:
            self._api_model = self.model.text().strip()
        self.update_model_identity()
        self.save_requested.emit({
            "mode": self.mode.currentText(),
            "url": self.url.text().strip() if not local else "",
            "model": self._api_model,
            "key": self.key.text().strip() if not local else "",
            "inference_backend": backend,
            "gpu_layers": self.gpu_layers.value(),
            "gpu_device": str(self.gpu_device.currentData() or ""),
            "ctx_size": self.ctx_size.value(),
            "model_path": self.model_path.text().strip(),
            "searxng_url": self.searxng_url.text().strip(),
            "ui_theme": "dark" if self.theme_switch.isChecked() else "light",
        })

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SlideForge  •  Apresentações com IA")
        self.setWindowIcon(make_app_icon())
        self.resize(1320, 900)
        self.setMinimumSize(1080, 720)
        self.settings = load_settings()
        self.worker = None
        self.last_payload = None
        self._allow_quit = False
        self._tray_icon = None
        self.build()
        self.apply_styles()
        self.setup_tray()

    def setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray_icon = None
            app = QApplication.instance()
            if app is not None:
                app.setQuitOnLastWindowClosed(True)
            return
        app = QApplication.instance()
        if app is not None:
            app.setQuitOnLastWindowClosed(False)
        tray = QSystemTrayIcon(self)
        tray.setIcon(make_app_icon())
        tray.setToolTip("SlideForge • IA local")
        menu = QMenu()
        open_action = QAction("Abrir SlideForge", self)
        open_action.triggered.connect(self.restore_from_tray)
        quit_action = QAction("Sair completamente", self)
        quit_action.triggered.connect(self.quit_application)
        menu.addAction(open_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(self.tray_activated)
        tray.show()
        self._tray_icon = tray

    def tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.restore_from_tray()

    def restore_from_tray(self):
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_application(self):
        self._allow_quit = True
        if self._tray_icon is not None:
            self._tray_icon.hide()
        self.close()

    def build(self):
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setCentralWidget(central)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(238)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 18)
        side.setSpacing(10)
        brand = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(make_app_icon().pixmap(40, 40))
        brand.addWidget(mark)
        brand_text = QVBoxLayout()
        brand_title = QLabel("SLIDEFORGE")
        brand_title.setStyleSheet("color:#FFFFFF;font-weight:900;letter-spacing:1.8px;font-size:13pt;")
        brand_sub = QLabel("AI PRESENTATION STUDIO")
        brand_sub.setStyleSheet("color:#9BA8C0;font-size:6.5pt;font-weight:700;letter-spacing:1.2px;")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_sub)
        brand.addLayout(brand_text)
        brand.addStretch()
        side.addLayout(brand)
        side.addSpacing(26)
        small = QLabel("WORKSPACE")
        small.setStyleSheet("color:#7E8AA2;font-size:8pt;font-weight:700;letter-spacing:1.4px;")
        side.addWidget(small)
        self.stack = QStackedWidget()
        self.create_page = CreatePage(self.settings)
        self.library_page = LibraryPage()
        self.settings_page = SettingsPage(self.settings)
        self.pages = [self.create_page, self.library_page, self.settings_page]
        for page in self.pages:
            self.stack.addWidget(page)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = []
        for label, icon_text, index in [
            ("Nova apresentação", "✦", 0),
            ("Biblioteca", "▤", 1),
            ("Configurações", "⚙", 2)
        ]:
            button = QPushButton(f"{icon_text}    {label}")
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, i=index: self.stack.setCurrentIndex(i))
            self.nav_group.addButton(button, index)
            self.nav_buttons.append(button)
            side.addWidget(button)
        self.nav_buttons[0].setChecked(True)
        side.addStretch()

        # Runtime indicator stays pinned to the bottom-left of the sidebar.
        self.sidebar_status = QFrame()
        self.sidebar_status.setObjectName("SidebarStatus")
        status_layout = QVBoxLayout(self.sidebar_status)
        status_layout.setContentsMargins(12, 11, 12, 11)
        status_layout.setSpacing(7)
        status_heading = QLabel("MECANISMO DE IA")
        status_heading.setStyleSheet(
            "color:#AAB6CC;font-size:7.5pt;font-weight:800;letter-spacing:1px;"
        )
        status_layout.addWidget(status_heading)
        self.runtime_status = QLabel()
        self.runtime_status.setObjectName("BackendStatus")
        self.runtime_status.setWordWrap(True)
        self.runtime_status.setMinimumHeight(100)
        status_layout.addWidget(self.runtime_status)
        side.addWidget(self.sidebar_status)

        root.addWidget(sidebar)
        root.addWidget(self.stack, 1)

        self.create_page.generate_requested.connect(self.generate)
        self.create_page.cancel_requested.connect(self.cancel_generation)
        self.library_page.open_requested.connect(self.open_project)
        self.settings_page.save_requested.connect(self.save_config)
        self.settings_page.theme_changed.connect(self.set_theme_preference)
        self.settings_page.backend.currentIndexChanged.connect(self.backend_choice_changed)
        self.settings_page.gpu_layers.valueChanged.connect(self.backend_choice_changed)
        self.settings_page.mode.currentTextChanged.connect(self.backend_choice_changed)
        self.stack.currentChanged.connect(self.page_changed)
        self._active_backend = None
        self._active_gpu_layers = 0
        self._active_model_layer_count = None
        self._active_model_name = ""
        self._active_mode = None
        self._backend_activity = ""
        self.refresh_backend_indicator()

    def page_changed(self, index):
        if index == 2:
            self.settings_page.start_gpu_scan()

    def backend_choice_changed(self, *_):
        page = self.settings_page
        self.refresh_backend_indicator(
            backend=page.backend.currentData() or "CPU",
            layers=page.gpu_layers.value(),
            mode=page.mode.currentText(),
        )

    def refresh_backend_indicator(self, activity=None, backend=None, layers=None, mode=None):
        page = getattr(self, "settings_page", None)
        if backend is None:
            backend = (
                page.backend.currentData() if page is not None
                else self.settings.get("inference_backend", "CPU")
            )
        if layers is None:
            layers = page.gpu_layers.value() if page is not None else self.settings.get("gpu_layers", 8)
        model_name = (
            page.model_display_name if page is not None
            else inspect_gguf_model(self.settings.get("model_path", ""))["name"]
        )
        model_layer_count = (
            page.model_layer_count if page is not None
            else inspect_gguf_model(self.settings.get("model_path", ""))["layers"]
        )
        if model_layer_count is None and not self.settings.get("model_path"):
            model_layer_count = GPU_MAX_LAYERS
        if mode is None:
            mode = page.mode.currentText() if page is not None else self.settings.get("mode", "Local (IA integrada)")
        backend = str(backend or "CPU").upper()
        local = str(mode).startswith("Local")
        if not local:
            model_name = page.model.text().strip() if page is not None else str(self.settings.get("model", "API"))
            model_layer_count = None
        layer_limit = model_layer_count or MAX_GPU_LAYERS
        layers = max(1, min(layer_limit, int(layers or 8)))
        layer_total_label = str(model_layer_count) if model_layer_count else "?"
        if not local:
            text = "IA online selecionada" + chr(10) + "CPU/GPU local não utilizada"
        elif backend == "GPU":
            text = "GPU Vulkan selecionada" + chr(10) + f"Offload: {layers}/{layer_total_label} camadas"
        else:
            text = "CPU selecionada" + chr(10) + "Offload: 0 camadas • GPU desativada"

        saved_backend = str(self.settings.get("inference_backend", "CPU")).upper()
        saved_mode = str(self.settings.get("mode", "Local (IA integrada)"))
        saved_layers = max(1, min(layer_limit, int(self.settings.get("gpu_layers", 8) or 8)))
        if local and (backend != saved_backend or str(mode) != saved_mode or (backend == "GPU" and layers != saved_layers)):
            text += chr(10) + "Alteração ainda não salva"
        elif local:
            text += chr(10) + "Configuração salva"

        selected_mode = "Online (API compatível)" if not local else (
            "IA local • GPU Vulkan" if backend == "GPU" else "IA local • CPU"
        )
        if local and backend == "GPU":
            selected_mode += f" - {layers}/{layer_total_label} camadas"

        if self._active_mode == "Online":
            active_line = "Última execução iniciada: Online (API compatível)"
        elif self._active_mode == "Local":
            active = "GPU Vulkan" if self._active_backend == "GPU" else "CPU"
            active_line = f"Última execução iniciada: IA local • {active}"
            if self._active_backend == "GPU":
                active_total = getattr(self, "_active_model_layer_count", None)
                active_line += f" - {self._active_gpu_layers}/{active_total or chr(63)} camadas"
        else:
            active_line = "Execução nesta sessão: ainda não iniciada"

        lines = [f"MECANISMO SELECIONADO: {selected_mode}", f"MODELO: {model_name}", active_line]
        if local and (backend != saved_backend or str(mode) != saved_mode or (backend == "GPU" and layers != saved_layers)):
            lines.append("Alteração não salva")
        elif not local and str(mode) != saved_mode:
            lines.append("Alteração não salva")
        else:
            lines.append("Configuração salva")

        if activity:
            lines.append(str(activity)[:110])
        elif self._backend_activity:
            lines.append(self._backend_activity[:110])
        self.runtime_status.setText(chr(10).join(lines))

    def set_theme_preference(self, enabled):
        self.settings["ui_theme"] = "dark" if enabled else "light"
        save_settings(self.settings)
        self.apply_styles()

    def apply_styles(self):
        dark = self.settings.get("ui_theme", "light") == "dark"
        if dark:
            stylesheet = """
                QWidget { font-family:'Segoe UI'; font-size:10pt; color:#EAF0F8; }
                QMainWindow, QStackedWidget, QWidget#CreatePage, QWidget#LibraryPage,
                QWidget#SettingsPage, QWidget#SettingsBody { background:#0D1524; }
                QFrame#Sidebar { background:#080F1C; border-right:1px solid #1C2B40; }
                QFrame#SidebarStatus { background:#15233A; border:1px solid #344762; border-radius:12px; }
                QPushButton#NavButton { color:#B4C0D2; background:transparent; text-align:left; padding:13px 12px; border:0; border-radius:9px; font-weight:600; }
                QPushButton#NavButton:hover { background:#1B2B43; color:#FFFFFF; }
                QPushButton#NavButton:checked { background:#303F60; color:#FFFFFF; border-left:3px solid #A093FF; }
                QPushButton#ThemeToggle { color:#E8EEF8; background:#18263B; border:1px solid #344762; text-align:left; padding:11px 12px; border-radius:9px; }
                QFrame#SurfaceCard { background:#152238; border:1px solid #2B3E59; border-radius:14px; }
                QLabel#PageTitle { color:#F4F7FC; font-size:23pt; font-weight:750; }
                QLabel#PageSubtitle { color:#B0BDD0; font-size:10pt; }
                QLabel#SectionTitle { color:#EDF2FA; font-size:13pt; font-weight:700; }
                QLabel#StepPill { background:#302D59; color:#D0C9FF; border-radius:15px; font-weight:800; }
                QLabel#FieldLabel { color:#D0D9E6; font-size:9pt; font-weight:700; }
                QLabel#MutedLabel { color:#A9B7CA; font-size:9pt; }
                QLabel#WarningLabel { color:#FFD39A; background:#382B22; border:1px solid #765638; border-radius:9px; padding:10px; }
                QLabel#BackendStatus { color:#F0F4FC; background:transparent; border:0; padding:0; font-weight:700; font-size:9pt; }
                QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
                    background:#0B1728; border:1px solid #354A65; border-radius:9px;
                    padding:9px 11px; color:#EAF0F8; selection-background-color:#665BCF;
                }
                QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border:1px solid #A093FF; }
                QComboBox::drop-down { border:0; width:24px; }
                QPushButton { background:#1E2D44; color:#E8EEF7; border:1px solid #3A4D67; border-radius:9px; padding:9px 14px; font-weight:600; }
                QPushButton:hover { background:#2A3C58; }
                QPushButton[primary="true"] { background:#685DE0; color:#FFFFFF; border:1px solid #887EFF; }
                QPushButton[primary="true"]:hover { background:#7A70EE; }
                QPushButton:disabled { background:#1A2638; color:#77869C; }
                QCheckBox { color:#E1E8F2; spacing:8px; font-weight:600; }
                QCheckBox::indicator { width:18px; height:18px; }
                QCheckBox#ThemeSwitch { spacing:12px; padding:8px 0; font-weight:700; }
                QCheckBox#ThemeSwitch::indicator { width:42px; height:22px; border-radius:11px; background:#35465E; border:1px solid #526984; }
                QCheckBox#ThemeSwitch::indicator:checked { background:#7569EB; border:1px solid #A093FF; }
                QProgressBar { border:0; background:#2A3A52; border-radius:4px; height:7px; }
                QProgressBar::chunk { background:#9488FF; border-radius:4px; }
                QListWidget { background:#0F1B2D; border:1px solid #30435E; border-radius:10px; padding:6px; }
                QListWidget::item { padding:12px; border-radius:7px; color:#E0E8F3; }
                QListWidget::item:selected { background:#39446C; color:#F0EDFF; }
                QFrame#EditorSide { background:#111E31; border:1px solid #30435E; border-radius:12px; }
                QScrollArea { background:transparent; border:0; }
                QScrollBar:vertical { background:#101B2C; width:10px; margin:2px; border-radius:5px; }
                QScrollBar::handle:vertical { background:#3A4B66; min-height:28px; border-radius:5px; }
                QScrollBar::handle:vertical:hover { background:#596A88; }
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
            """
        else:
            stylesheet = """
                QWidget { font-family:'Segoe UI'; font-size:10pt; color:#202A3B; }
                QMainWindow, QStackedWidget, QWidget#CreatePage, QWidget#LibraryPage,
                QWidget#SettingsPage, QWidget#SettingsBody { background:#F3F5F9; }
                QFrame#Sidebar { background:#101827; border-right:1px solid #27344B; }
                QFrame#SidebarStatus { background:#202E46; border:1px solid #354862; border-radius:12px; }
                QPushButton#NavButton { color:#AEB8CA; background:transparent; text-align:left; padding:13px 12px; border:0; border-radius:9px; font-weight:600; }
                QPushButton#NavButton:hover { background:#1D293E; color:#FFFFFF; }
                QPushButton#NavButton:checked { background:#2B3653; color:#FFFFFF; border-left:3px solid #8D83FF; }
                QPushButton#ThemeToggle { color:#E0E7F2; background:#202B40; border:1px solid #35435B; text-align:left; padding:11px 12px; border-radius:9px; }
                QFrame#SurfaceCard { background:#FFFFFF; border:1px solid #DDE4EF; border-radius:14px; }
                QLabel#PageTitle { color:#172238; font-size:23pt; font-weight:750; }
                QLabel#PageSubtitle { color:#7A8495; font-size:10pt; }
                QLabel#SectionTitle { color:#202B3E; font-size:13pt; font-weight:700; }
                QLabel#StepPill { background:#EEEAFE; color:#665DE0; border-radius:15px; font-weight:800; }
                QLabel#FieldLabel { color:#536073; font-size:9pt; font-weight:700; }
                QLabel#MutedLabel { color:#7D8798; font-size:9pt; }
                QLabel#WarningLabel { color:#8A4B12; background:#FFF4E5; border:1px solid #F1D1A9; border-radius:9px; padding:10px; }
                QLabel#BackendStatus { color:#E4EAF5; background:transparent; border:0; padding:0; font-weight:700; font-size:8.5pt; }
                QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
                    background:#FFFFFF; border:1px solid #DDE3EC; border-radius:9px;
                    padding:9px 11px; color:#202A3B; selection-background-color:#6C63FF;
                }
                QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border:1px solid #7C73F2; }
                QComboBox::drop-down { border:0; width:24px; }
                QPushButton { background:#F1F3F7; color:#344054; border:1px solid #E1E6EE; border-radius:9px; padding:9px 14px; font-weight:600; }
                QPushButton:hover { background:#E9EDF4; }
                QPushButton[primary="true"] { background:#675DE8; color:#FFFFFF; border:1px solid #675DE8; }
                QPushButton[primary="true"]:hover { background:#554BCB; }
                QPushButton:disabled { background:#E8EBF0; color:#99A1AE; }
                QCheckBox { color:#354154; spacing:8px; font-weight:600; }
                QCheckBox::indicator { width:18px; height:18px; }
                QCheckBox#ThemeSwitch { spacing:12px; padding:8px 0; font-weight:700; }
                QCheckBox#ThemeSwitch::indicator { width:42px; height:22px; border-radius:11px; background:#D9DEE8; border:1px solid #B8C1D0; }
                QCheckBox#ThemeSwitch::indicator:checked { background:#675DE8; border:1px solid #675DE8; }
                QProgressBar { border:0; background:#E9ECF2; border-radius:4px; height:7px; }
                QProgressBar::chunk { background:#6C63FF; border-radius:4px; }
                QListWidget { background:#FFFFFF; border:1px solid #E4E8EF; border-radius:10px; padding:6px; }
                QListWidget::item { padding:12px; border-radius:7px; color:#354154; }
                QListWidget::item:selected { background:#EEEAFE; color:#5147C8; }
                QFrame#EditorSide { background:#F8F9FC; border:1px solid #E4E8EF; border-radius:12px; }
                QScrollArea { background:transparent; border:0; }
            """
        self.setStyleSheet(stylesheet.replace("'Segoe UI'", "'" + ui_font_family() + "'"))
        self.settings_page.theme_switch.blockSignals(True)
        self.settings_page.theme_switch.setChecked(dark)
        self.settings_page.theme_switch.blockSignals(False)
        for tile in self.create_page.tiles.values():
            tile.set_dark(dark)


    def save_config(self, values):
        self.settings.update(values)
        self.settings["theme"] = self.create_page.theme
        self.settings.setdefault("ui_theme", "light")
        save_settings(self.settings)
        if str(self.settings.get("inference_backend", "CPU")).upper() == "GPU":
            total = self.settings_page.model_layer_count or "desconhecido"
            self._backend_activity = (
                f"Offload salvo: {self.settings.get('gpu_layers', 8)}/{total} camadas; "
                "será aplicado na próxima geração local."
            )
        else:
            self._backend_activity = "Preferência salva - será aplicada na próxima geração."
        self.refresh_backend_indicator(
            backend=self.settings.get("inference_backend", "CPU"),
            layers=self.settings.get("gpu_layers", 8),
            mode=self.settings.get("mode", "Local (IA integrada)"),
        )
        QMessageBox.information(self, "SlideForge", "Configurações salvas.")

    def generate(self, payload):
        self.last_payload = payload
        self.settings["theme"] = payload["theme"]
        save_settings(self.settings)
        self.create_page.set_busy(True, "Preparando a pesquisa e o modelo de IA...")
        args = (
            self.settings, payload["topic"], payload["audience"], payload["count"],
            payload["theme"], payload["extra"], payload["use_web"],
            payload["depth"], payload["presentation_type"], payload.get("documents", []),
            payload.get("template_id")
        )
        self.worker = Worker(generate_plan, args)
        self.worker.done.connect(self.generation_done)
        self.worker.failed.connect(self.generation_failed)
        self.worker.cancelled.connect(self.generation_cancelled)
        self._active_mode = (
            "Local" if str(self.settings.get("mode", "")).startswith("Local") else "Online"
        )
        active_info = inspect_gguf_model(self.settings.get("model_path", ""))
        self._active_model_name = active_info["name"]
        self._active_model_layer_count = active_info["layers"]
        if not self.settings.get("model_path"):
            self._active_model_layer_count = GPU_MAX_LAYERS
        self._sync_backend_state()

        def on_progress(message):
            if not self.worker.is_cancelled():
                self.create_page.set_busy(True, message)
            self._sync_backend_state()
        self.worker.progress.connect(on_progress)
        self.worker.start()

    def cancel_generation(self):
        worker = getattr(self, "worker", None)
        if worker is None or not worker.isRunning():
            return
        worker.cancel()
        if str(self.settings.get("mode", "")).startswith("Local"):
            # Encerrar o servidor interrompe a requisição em andamento imediatamente.
            stop_local_server()

    def generation_cancelled(self, message):
        self.create_page.set_busy(False, "Geração cancelada.")
        self.library_page.refresh()
        self.refresh_backend_indicator(activity="Geração cancelada pelo usuário.")
        QMessageBox.information(self, "Geração cancelada", message)

    def _sync_backend_state(self):
        """Atualiza o indicador a partir do estado estruturado do servidor, sem ler texto de log."""
        if self._active_mode == "Online":
            activity = "Requisição preparada para o provedor online."
            key = ("Online", None, 0, activity)
            if getattr(self, "_last_backend_key", None) != key:
                self._last_backend_key = key
                self._active_backend = None
                self._active_gpu_layers = 0
                self._backend_activity = activity
                self.refresh_backend_indicator()
            return
        state = server_state()
        if state["running"]:
            backend = state["backend"]
            layers = state["layers"] if backend == "GPU" else 0
            self._active_model_name = state.get("model_name") or self._active_model_name
            self._active_model_layer_count = state.get("model_layers") or self._active_model_layer_count
            activity = "Servidor local ativo."
        else:
            backend, layers = None, 0
            activity = "Inicializando o mecanismo escolhido..."
        key = ("Local", backend, layers, activity)
        if getattr(self, "_last_backend_key", None) == key:
            return
        self._last_backend_key = key
        self._active_backend = backend
        self._active_gpu_layers = layers
        self._backend_activity = activity
        self.refresh_backend_indicator(activity=None if backend else activity)

    def generation_done(self, plan):
        self.create_page.set_busy(False, "Roteiro criado. Revise e edite antes de exportar.")
        warnings = plan.get("source_warnings", [])
        if warnings:
            QMessageBox.warning(
                self, "Alguns documentos não foram lidos",
                "A geração continuou com as demais fontes. Confira os avisos:\n\n"
                + "\n".join(str(item) for item in warnings[:8]),
            )
        # Save a complete draft before the editor opens, so closing the editor
        # or cancelling the export never discards a successful generation.
        try:
            draft_path = save_project(plan)
            plan["_draft_path"] = str(draft_path)
            self.library_page.refresh()
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Rascunho não salvo",
                "A apresentação foi gerada, mas o rascunho automático não pôde ser salvo: "
                + str(exc),
            )
        editor = ProjectEditor(plan, self.settings, self)
        if editor.exec() == QDialog.DialogCode.Accepted:
            final_plan = editor.plan
            try:
                saved = save_edited_project(final_plan)
                result = export_presentation_file(self, final_plan)
                if result:
                    path, format_label = result
                    self.library_page.refresh()
                    QMessageBox.information(
                        self, "Apresentação exportada",
                        format_label + " criado.\n\n" + path + "\n\nProjeto salvo em:\n" + str(saved)
                    )
                    self.create_page.status.setText(format_label + " exportado: " + path)
                else:
                    QMessageBox.information(
                        self, "Projeto salvo",
                        "O projeto foi salvo para continuar editando:\n" + str(saved)
                    )
                    self.library_page.refresh()
            except Exception as exc:
                QMessageBox.critical(self, "Falha ao exportar", str(exc))
        else:
            self.library_page.refresh()
            self.create_page.status.setText(
                "Rascunho salvo na biblioteca. Você pode continuar a edição depois."
            )
        self.create_page.set_busy(False)

    def generation_failed(self, message):
        self.create_page.set_busy(False, "A geração não foi concluída.")
        self.library_page.refresh()
        QMessageBox.critical(self, "Não foi possível criar a apresentação", message)

    def open_project(self, path):
        try:
            plan = load_project(path)
            editor = ProjectEditor(plan, self.settings, self)
            if editor.exec() == QDialog.DialogCode.Accepted:
                final_plan = editor.plan
                saved = save_edited_project(final_plan)
                result = export_presentation_file(self, final_plan)
                if result:
                    out, format_label = result
                    QMessageBox.information(
                        self, "Exportação concluída",
                        format_label + " criado:\n" + out + "\nProjeto salvo:\n" + str(saved)
                    )
                self.library_page.refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Não foi possível abrir o projeto", str(exc))

    def closeEvent(self, event):
        if not self._allow_quit and self._tray_icon is not None and self._tray_icon.isVisible():
            event.ignore()
            self.hide()
            self._tray_icon.showMessage(
                "SlideForge continua ativo",
                "O aplicativo foi minimizado para a bandeja. Use o ícone para restaurar ou sair.",
                QSystemTrayIcon.MessageIcon.Information,
                3500,
            )
            return
        # If the tray icon is unavailable or no longer visible, a normal close
        # must terminate the Qt event loop instead of leaving a hidden process.
        app = QApplication.instance()
        if app is not None:
            app.setQuitOnLastWindowClosed(True)
        stop_local_server()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("SlideForge")
    app.setOrganizationName("SlideForge")
    app.setWindowIcon(make_app_icon())
    app.setDesktopFileName("slideforge")  # associa a janela ao slideforge.desktop (Linux)
    storage.prune_unused_assets()  # remove imagens de projetos que não existem mais

    # Single-instance guard: a second launch asks the existing window to restore.
    instance_name = "SlideForge_MissionBreak56_SingleInstance"
    probe = QLocalSocket()
    probe.connectToServer(instance_name)
    if probe.waitForConnected(350):
        probe.write(b"show")
        probe.flush()
        probe.waitForBytesWritten(350)
        probe.disconnectFromServer()
        sys.exit(0)

    QLocalServer.removeServer(instance_name)
    instance_server = QLocalServer()
    if not instance_server.listen(instance_name):
        QMessageBox.critical(None, "SlideForge", "Não foi possível garantir a execução de uma única instância.")
        sys.exit(1)

    window = Window()

    def restore_existing_window():
        while instance_server.hasPendingConnections():
            client = instance_server.nextPendingConnection()
            if client:
                client.waitForReadyRead(100)
                client.readAll()
                window.showNormal()
                window.raise_()
                window.activateWindow()
                client.disconnectFromServer()
                client.deleteLater()

    instance_server.newConnection.connect(restore_existing_window)
    window.show()
    sys.exit(app.exec())

