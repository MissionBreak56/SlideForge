"""API HTTP local do SlideForge, protegida por token e sem acesso arbitrário a caminhos."""
import copy
import io
import json
import logging
import secrets
import tempfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import storage
from charts import normalize_chart_data
from generation import generate_plan
from pdf_export import make_pdf
from pptx_export import make_pptx
from storage import clean_name, load_settings
from version import __version__


MAX_REQUEST_BYTES = 4 * 1024 * 1024
GENERATE_FIELDS = {
    "topic", "audience", "count", "theme", "extra", "use_web",
    "depth", "presentation_type", "template_id",
}


class APIError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = int(status)


class SlideForgeHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, handler, settings, token):
        super().__init__(address, handler)
        self.settings = copy.deepcopy(settings)
        self.token = str(token)
        self.generation_lock = threading.Lock()


class SlideForgeAPIHandler(BaseHTTPRequestHandler):
    server: SlideForgeHTTPServer

    def log_message(self, fmt, *args):
        # Never include request headers or the bearer token in the access log.
        super().log_message(fmt, *args)

    def _send(self, status, body, content_type="application/json; charset=utf-8", filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if filename:
            safe_name = Path(filename).name.replace('"', "").encode("ascii", "ignore").decode("ascii")
            self.send_header("Content-Disposition", f'attachment; filename="{safe_name or "slideforge-export"}"')
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, value):
        body = json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
        self._send(status, body)

    def _read_json(self):
        if "application/json" not in str(self.headers.get("Content-Type", "")).lower():
            raise APIError(415, "Envie o corpo com Content-Type application/json.")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except (TypeError, ValueError) as exc:
            raise APIError(411, "Informe Content-Length válido.") from exc
        if length <= 0:
            raise APIError(400, "O corpo JSON está vazio.")
        if length > MAX_REQUEST_BYTES:
            raise APIError(413, "O corpo excede o limite de 4 MB.")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise APIError(400, "O corpo da requisição foi recebido incompleto.")
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise APIError(400, "O corpo não contém JSON UTF-8 válido.") from exc
        if not isinstance(value, dict):
            raise APIError(400, "O JSON precisa ser um objeto.")
        return value

    def _require_token(self):
        header = str(self.headers.get("Authorization", "") or "")
        if not header.startswith("Bearer "):
            raise APIError(401, "Autenticação Bearer obrigatória.")
        supplied = header[7:].strip()
        if not supplied or not secrets.compare_digest(supplied, self.server.token):
            raise APIError(401, "Token de acesso inválido.")

    def _validate_generate_request(self, payload):
        unknown = set(payload) - GENERATE_FIELDS
        if unknown:
            raise APIError(400, "Campos não suportados: " + ", ".join(sorted(unknown)))
        topic = payload.get("topic")
        if not isinstance(topic, str) or not topic.strip() or len(topic) > 1000:
            raise APIError(400, "Informe topic com até 1000 caracteres.")
        audience = payload.get("audience", "Público geral")
        extra = payload.get("extra", "")
        theme = payload.get("theme", self.server.settings.get("theme", "Editorial"))
        depth = payload.get("depth", "Detalhado")
        presentation_type = payload.get("presentation_type", "Aula / conteúdo didático")
        template_id = payload.get("template_id")
        for name, value, limit in (
            ("audience", audience, 500),
            ("extra", extra, 5000),
            ("theme", theme, 80),
            ("depth", depth, 40),
            ("presentation_type", presentation_type, 300),
        ):
            if not isinstance(value, str) or len(value) > limit:
                raise APIError(400, f"{name} deve ser texto com até {limit} caracteres.")
        if template_id is not None and (
            not isinstance(template_id, str) or len(template_id) > 128
        ):
            raise APIError(400, "template_id inválido.")
        count = payload.get("count", 10)
        if isinstance(count, bool) or not isinstance(count, int) or not 3 <= count <= 24:
            raise APIError(400, "count precisa ser um inteiro entre 3 e 24.")
        use_web = payload.get("use_web", True)
        if not isinstance(use_web, bool):
            raise APIError(400, "use_web precisa ser booleano.")
        return {
            "topic": topic.strip(),
            "audience": audience,
            "count": count,
            "theme": theme,
            "extra": extra,
            "use_web": use_web,
            "depth": depth,
            "presentation_type": presentation_type,
            "template_id": template_id,
        }

    def _generate(self, payload):
        values = self._validate_generate_request(payload)
        settings = copy.deepcopy(self.server.settings)
        settings["theme"] = values["theme"]
        with self.server.generation_lock:
            plan = generate_plan(
                settings,
                values["topic"],
                values["audience"],
                values["count"],
                values["theme"],
                values["extra"],
                use_web=values["use_web"],
                depth=values["depth"],
                presentation_type=values["presentation_type"],
                document_paths=None,
                template_id=values["template_id"],
            )
        if not isinstance(plan, dict) or not isinstance(plan.get("slides"), list):
            raise APIError(500, "A geração não retornou um projeto válido.")
        return plan

    def _validate_api_project(self, project):
        if not isinstance(project, dict) or not isinstance(project.get("slides"), list):
            raise APIError(400, "project precisa ser um projeto SlideForge com slides.")
        if not project["slides"]:
            raise APIError(400, "O projeto não contém slides.")
        if len(project["slides"]) > 24:
            raise APIError(400, "O projeto excede o limite de 24 slides.")
        sources = project.get("sources", [])
        if not isinstance(sources, list) or len(sources) > 200:
            raise APIError(400, "sources precisa ser uma lista com até 200 itens.")
        if any(not isinstance(source, dict) for source in sources):
            raise APIError(400, "Cada item de sources precisa ser um objeto.")
        assets_root = storage.ASSETS_DIR.resolve()
        for index, slide in enumerate(project["slides"], 1):
            if not isinstance(slide, dict):
                raise APIError(400, f"O slide {index} não é um objeto válido.")
            chart = slide.get("chart")
            if chart is not None:
                try:
                    normalize_chart_data(chart, source_count=len(sources))
                except ValueError as exc:
                    raise APIError(400, f"Gráfico inválido no slide {index}: {exc}") from exc
            image_value = slide.get("image_path")
            if not image_value:
                continue
            try:
                image_path = Path(str(image_value)).expanduser().resolve()
                allowed = image_path.is_relative_to(assets_root)
            except (OSError, RuntimeError, ValueError):
                allowed = False
                image_path = None
            if not allowed or image_path is None or not image_path.is_file():
                raise APIError(
                    400,
                    f"A imagem do slide {index} precisa estar na biblioteca privada de assets do SlideForge.",
                )

    def _export(self, payload):
        project = payload.get("project")
        self._validate_api_project(project)
        output_format = str(payload.get("format", "pptx")).lower()
        if output_format not in {"pptx", "pdf", "both"}:
            raise APIError(400, "format precisa ser pptx, pdf ou both.")
        theme = str(project.get("theme", "Midnight"))
        name = clean_name(project.get("title", "SlideForge"))
        with tempfile.TemporaryDirectory(prefix="slideforge-api-") as temp_dir:
            root = Path(temp_dir)
            outputs = {}
            if output_format in {"pptx", "both"}:
                target = root / f"{name}.pptx"
                make_pptx(project, target, theme)
                outputs[target.name] = target.read_bytes()
            if output_format in {"pdf", "both"}:
                target = root / f"{name}.pdf"
                make_pdf(project, target, theme)
                outputs[target.name] = target.read_bytes()
        if output_format != "both":
            filename, content = next(iter(outputs.items()))
            mime = (
                "application/pdf" if output_format == "pdf"
                else "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            )
            self._send(200, content, mime, filename=filename)
            return
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for filename, content in outputs.items():
                bundle.writestr(filename, content)
        self._send(
            200, archive.getvalue(), "application/zip", filename=f"{name}-exportacao.zip"
        )

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/v1/health":
            self._json(200, {"status": "ok", "version": __version__})
        else:
            self._json(404, {"error": "Endpoint não encontrado."})

    def do_POST(self):
        route = urlsplit(self.path).path
        if route not in {"/v1/generate", "/v1/export"}:
            self._json(404, {"error": "Endpoint não encontrado."})
            return
        try:
            self._require_token()
            payload = self._read_json()
            if route == "/v1/generate":
                plan = self._generate(payload)
                self._json(200, plan)
            else:
                self._export(payload)
        except APIError as exc:
            self._json(exc.status, {"error": str(exc)})
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
        except Exception:
            # Implementation details, local paths and secrets stay out of HTTP responses.
            logging.exception("Falha na operação HTTP do SlideForge.")
            self._json(500, {"error": "A operação falhou. Consulte o log local do processo."})


def create_server(host="127.0.0.1", port=8765, token=None, settings=None):
    """Cria servidor protegido por token; nunca inicia escuta remota sem autenticação."""
    if not isinstance(token, str) or not token.strip():
        raise ValueError("A API exige um token Bearer não vazio.")
    bind_host = str(host or "127.0.0.1").strip()
    if not bind_host:
        raise ValueError("Informe um endereço de escuta válido.")
    try:
        port_number = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError("A porta precisa ser um número inteiro.") from exc
    if not 0 <= port_number <= 65535:
        raise ValueError("A porta precisa estar entre 0 e 65535.")
    return SlideForgeHTTPServer(
        (bind_host, port_number),
        SlideForgeAPIHandler,
        settings if isinstance(settings, dict) else load_settings(),
        token.strip(),
    )
