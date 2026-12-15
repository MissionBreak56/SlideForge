"""Ciclo de vida do servidor local no Linux, usando um llama-server falso (sem modelo real)."""
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

if not sys.platform.startswith("linux"):
    print("LINUX_RUNTIME_SKIPPED")
    raise SystemExit(0)

import local_ai

FAKE = '''#!/usr/bin/env python3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

if "--list-devices" in sys.argv:
    print("Available devices:")
    print("  Vulkan0: Fake GPU (4096 MiB, 4000 MiB free)")
    raise SystemExit(0)
port = int(sys.argv[sys.argv.index("--port") + 1])

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        self.wfile.write(b"{}")
    def log_message(self, *a):
        pass

ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
'''

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    runtime = root / "runtime" / "llama"
    runtime.mkdir(parents=True)
    exe = runtime / "llama-server"
    exe.write_text(FAKE)  # sem bit de execução: runtime_executable deve corrigir
    os.environ["XDG_DATA_HOME"] = str(root / "data")
    local_ai.resource_dir = lambda: root
    dummy_model = root / "model.gguf"
    dummy_model.write_bytes(b"x")

    assert local_ai.data_dir() == root / "data" / "slideforge"
    assert local_ai.runtime_executable() == exe and os.access(exe, os.X_OK)

    devices = local_ai.list_gpu_devices()
    assert devices and devices[0].startswith("Vulkan0"), devices

    local_ai.CPU_PORT = 39591
    messages = []
    url = local_ai.ensure_local_server(messages.append, "CPU", model_path=str(dummy_model), ctx_size=4096)
    try:
        assert url == "http://127.0.0.1:39591/v1", url
        state = local_ai.server_state()
        assert state["running"] and state["backend"] == "CPU" and state["ctx_size"] == 4096
        with urllib.request.urlopen("http://127.0.0.1:39591/health", timeout=3) as response:
            assert response.status == 200

        info = local_ai._find_existing_server(39591)
        assert info and "--port 39591" in info["CommandLine"], info
        assert local_ai._server_cli_matches(info, 39591, "CPU", 0, "", ctx_size=4096, model_path=str(dummy_model))
        assert not local_ai._server_cli_matches(info, 39591, "CPU", 0, "", ctx_size=8192)

        # Mesmo contexto: o mesmo servidor é reutilizado.
        pid_before = info["ProcessId"]
        local_ai.ensure_local_server(messages.append, "CPU", model_path=str(dummy_model), ctx_size=4096)
        assert local_ai._find_existing_server(39591)["ProcessId"] == pid_before

        # Contexto diferente: reinicia o servidor com a nova configuração.
        local_ai.ensure_local_server(messages.append, "CPU", model_path=str(dummy_model), ctx_size=8192)
        new_info = local_ai._find_existing_server(39591)
        assert new_info["ProcessId"] != pid_before and "--ctx-size 8192" in new_info["CommandLine"]

        # Servidor órfão (processo novo do app, sem o handle) é reconhecido e encerrado.
        orphan_pid = new_info["ProcessId"]
        local_ai._SERVER = None
        assert local_ai._stop_owned_existing_server(new_info)
        time.sleep(0.3)
        assert local_ai._find_existing_server(39591) is None
        assert not local_ai._pid_alive(orphan_pid)  # zumbi (filho do teste) conta como encerrado
    finally:
        local_ai.stop_local_server()
    assert local_ai.server_state()["running"] is False
print("LINUX_RUNTIME_OK")
