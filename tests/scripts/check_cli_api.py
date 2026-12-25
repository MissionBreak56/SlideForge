"""Pruebas da CLI e da API local com autenticação e exportações."""
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from pypdf import PdfReader
from pptx import Presentation

import api_server
from version import __version__


def request(url, payload=None, token=None):
    headers = {}
    data = None
    method = "GET" if payload is None else "POST"
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


token = "slideforge-test-token"
server = api_server.create_server(host="127.0.0.1", port=0, token=token, settings={})
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
base_url = f"http://127.0.0.1:{server.server_address[1]}"
original_generate = api_server.generate_plan
try:
    status, headers, body = request(base_url + "/v1/health")
    health = json.loads(body)
    assert status == 200
    assert health == {"status": "ok", "version": __version__}

    status, _, _ = request(base_url + "/v1/export", {"project": {}, "format": "pdf"})
    assert status == 401

    generated_calls = []
    def fake_generate(settings, topic, audience, count, theme, extra, **kwargs):
        generated_calls.append((settings, topic, audience, count, theme, kwargs))
        return {
            "title": topic,
            "theme": theme,
            "slides": [{"title": "Roteiro", "bullets": ["Conteúdo gerado em teste."]}],
        }
    api_server.generate_plan = fake_generate

    payload = {
        "topic": "Teste da API",
        "audience": "Equipe",
        "count": 3,
        "theme": "Minimal",
        "use_web": False,
    }
    status, _, body = request(base_url + "/v1/generate", payload, token)
    result = json.loads(body)
    assert status == 200
    assert result["title"] == "Teste da API"
    assert generated_calls[0][5]["use_web"] is False
    assert generated_calls[0][5]["document_paths"] is None

    status, _, body = request(
        base_url + "/v1/generate",
        {**payload, "document_paths": ["C:/Windows/win.ini"]},
        token,
    )
    assert status == 400 and "Campos não suportados" in json.loads(body)["error"]

    project = {
        "title": "API Export",
        "subtitle": "Projeto de teste",
        "theme": "Minimal",
        "sources": [{
            "title": "Fonte de teste",
            "domain": "example.org",
            "url": "https://example.org",
            "snippet": "Trecho usado apenas no teste.",
        }],
        "slides": [{
            "title": "Slide exportável",
            "section": "Testes",
            "layout": "text_focus",
            "lead": "Conteúdo de exemplo com texto vetorial.",
            "blocks": [{"heading": "Bloco", "text": "Texto exportado pela API local."}],
            "takeaway": "Fim do teste.",
        }],
    }
    status, headers, body = request(
        base_url + "/v1/export", {"project": project, "format": "pdf"}, token
    )
    assert status == 200 and headers.get_content_type() == "application/pdf"
    pdf = PdfReader(io.BytesIO(body))
    assert len(pdf.pages) == 3
    pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "API Export" in pdf_text
    assert "Fonte de teste" in pdf_text

    status, headers, body = request(
        base_url + "/v1/export", {"project": project, "format": "both"}, token
    )
    assert status == 200 and headers.get_content_type() == "application/zip"
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        assert sorted(archive.namelist()) == ["API_Export.pdf", "API_Export.pptx"]
        pptx = Presentation(io.BytesIO(archive.read("API_Export.pptx")))
        assert len(pptx.slides) == 3

    forbidden = json.loads(json.dumps(project))
    forbidden["slides"][0]["image_path"] = str(Path(__file__).resolve())
    status, _, body = request(
        base_url + "/v1/export", {"project": forbidden, "format": "pdf"}, token
    )
    assert status == 400
    assert "biblioteca privada" in json.loads(body)["error"]

    bad_chart = json.loads(json.dumps(project))
    bad_chart["slides"][0]["chart"] = {
        "type": "bar",
        "title": "Valores sem fonte",
        "categories": ["A", "B"],
        "series": [{"name": "Total", "values": [1, 2]}],
        "source_refs": [2],
    }
    status, _, body = request(
        base_url + "/v1/export", {"project": bad_chart, "format": "pdf"}, token
    )
    assert status == 400 and "não existe" in json.loads(body)["error"]

    status, _, _ = request(base_url + "/v1/not-found", {}, token)
    assert status == 404
finally:
    api_server.generate_plan = original_generate
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)

with tempfile.TemporaryDirectory() as temp_dir:
    root = Path(temp_dir)
    project_path = root / "project.json"
    project_path.write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")
    output_base = root / "cli-output"
    completed = subprocess.run(
        [
            sys.executable, "cli.py", "export",
            "--project", str(project_path),
            "--format", "both",
            "--output", str(output_base),
        ],
        capture_output=True, text=True, timeout=90,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert (root / "cli-output.pdf").is_file()
    assert (root / "cli-output.pptx").is_file()
    completed = subprocess.run(
        [sys.executable, "cli.py", "--version"],
        capture_output=True, text=True, timeout=30,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert completed.returncode == 0
    assert f"SlideForge {__version__}" in completed.stdout

try:
    api_server.create_server(token=None)
except ValueError:
    pass
else:
    raise AssertionError("A API não deve iniciar sem token.")

print("CLI_API_AUTH_LOCAL_EXPORT_AND_PATH_GUARDS_OK")
