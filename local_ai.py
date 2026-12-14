import atexit
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP_NAME = "SlideForge"
MODEL_REPO = "Qwen/Qwen2.5-7B-Instruct-GGUF"
MODEL_FILES = (
    "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
    "qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf",
)
MODEL_SIZES = {
    MODEL_FILES[0]: 3993201344,
    MODEL_FILES[1]: 689872288,
}
MODEL_BASE = "https://huggingface.co/" + MODEL_REPO + "/resolve/main/"
RUNTIME_RELATIVE = Path("runtime") / "llama"
CPU_PORT = 39391
GPU_PORT = 39392
PORT = CPU_PORT
_SERVER = None
_SERVER_BACKEND = None
_SERVER_GPU_LAYERS = 0
_SERVER_GPU_DEVICE = ""


def resource_dir():
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def data_dir():
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def model_dir():
    path = data_dir() / "models"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _download(url, destination, progress, label, expected_size):
    destination = Path(destination)
    part = destination.with_suffix(destination.suffix + ".part")
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists():
        if destination.stat().st_size == expected_size:
            return
        # Preserve bytes already downloaded and resume instead of starting over.
        if part.exists():
            part.unlink()
        destination.replace(part)

    while True:
        existing = part.stat().st_size if part.exists() else 0
        if existing > expected_size:
            part.unlink()
            existing = 0
        if existing == expected_size:
            part.replace(destination)
            return

        headers = {"User-Agent": "SlideForge/1.1", "Accept": "*/*"}
        if existing:
            headers["Range"] = f"bytes={existing}-"
        request = urllib.request.Request(url + "?download=true", headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=90)
        except Exception as exc:
            raise RuntimeError(
                f"{label}: falha de conexão. Os dados parciais foram preservados "
                f"({existing}/{expected_size} bytes). Execute novamente para continuar. "
                f"Detalhe: {exc}"
            ) from exc

        status = getattr(response, "status", response.getcode())
        if existing and status != 206:
            response.close()
            part.unlink(missing_ok=True)
            continue

        content_range = response.headers.get("Content-Range", "")
        if existing and content_range and not content_range.startswith(f"bytes {existing}-"):
            response.close()
            raise RuntimeError(f"{label}: servidor retornou intervalo de download inválido.")

        mode = "ab" if existing and status == 206 else "wb"
        received = existing if mode == "ab" else 0
        last_report = 0
        try:
            with response, open(part, mode) as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    received += len(chunk)
                    now = time.monotonic()
                    if progress and now - last_report >= 0.5:
                        progress(f"{label}: {received * 100 // expected_size}%")
                        last_report = now
        except Exception as exc:
            raise RuntimeError(
                f"{label}: conexão interrompida em {received}/{expected_size} bytes. "
                "O progresso foi preservado; execute novamente para retomar."
            ) from exc

        actual = part.stat().st_size if part.exists() else 0
        if actual != expected_size:
            raise RuntimeError(
                f"{label}: download incompleto ({actual}/{expected_size} bytes). "
                "O arquivo parcial foi preservado; execute novamente para continuar."
            )

        part.replace(destination)
        if progress:
            progress(f"{label}: download verificado e concluído")


def ensure_model(progress=None):
    folder = model_dir()
    for index, filename in enumerate(MODEL_FILES, start=1):
        target = folder / filename
        expected = MODEL_SIZES[filename]
        if target.exists() and target.stat().st_size == expected:
            if progress:
                progress(f"Modelo verificado: arquivo {index}/2")
            continue
        label = f"Baixando modelo Qwen 7B ({index}/2)"
        _download(MODEL_BASE + filename, target, progress, label, expected)
    return folder / MODEL_FILES[0]


def runtime_executable():
    exe = resource_dir() / RUNTIME_RELATIVE / "llama-server.exe"
    if not exe.is_file():
        raise RuntimeError(
            "O mecanismo de IA integrado não foi encontrado. Recompile o SlideForge "
            "incluindo a pasta runtime\\llama."
        )
    return exe


def _wait_ready(process, port=CPU_PORT, timeout=180):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                try:
                    req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
                    with urllib.request.urlopen(req, timeout=2) as response:
                        if response.status == 200:
                            return True
                except Exception:
                    pass
        except OSError:
            pass
        time.sleep(1)
    return False


def stop_local_server():
    global _SERVER, _SERVER_BACKEND, _SERVER_GPU_LAYERS, _SERVER_GPU_DEVICE
    if _SERVER is not None:
        try:
            _SERVER.terminate()
            _SERVER.wait(timeout=5)
        except Exception:
            try:
                _SERVER.kill()
            except Exception:
                pass
        _SERVER = None
    _SERVER_BACKEND = None
    _SERVER_GPU_LAYERS = 0
    _SERVER_GPU_DEVICE = ""


def list_gpu_devices():
    """Return Vulkan/other devices reported by the bundled llama.cpp runtime."""
    try:
        exe = runtime_executable()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        result = subprocess.run(
            [str(exe), "--list-devices"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=flags,
        )
        output = (result.stdout or "") + "\\n" + (result.stderr or "")
        devices = []
        for line in output.splitlines():
            line = line.strip()
            if ":" in line and ("Vulkan" in line or "CUDA" in line or "OpenCL" in line):
                devices.append(line)
        return devices
    except Exception:
        return []


def ensure_local_server(progress=None, backend="CPU", gpu_layers=8, gpu_device=""):
    """Start or reuse the local inference server on CPU or an explicitly selected Vulkan GPU."""
    global _SERVER, _SERVER_BACKEND, _SERVER_GPU_LAYERS, _SERVER_GPU_DEVICE

    selected_backend = "GPU" if str(backend).strip().upper() in ("GPU", "VULKAN") else "CPU"
    selected_layers = max(1, min(28, int(gpu_layers or 8))) if selected_backend == "GPU" else 0
    selected_device = str(gpu_device or "").strip() if selected_backend == "GPU" else ""
    requested_device = selected_device
    port = GPU_PORT if selected_backend == "GPU" else CPU_PORT

    if _SERVER is not None and _SERVER.poll() is None:
        same_config = (
            _SERVER_BACKEND == selected_backend
            and (selected_backend == "CPU" or (_SERVER_GPU_LAYERS == selected_layers and _SERVER_GPU_DEVICE == requested_device))
        )
        if same_config:
            return f"http://127.0.0.1:{port}/v1"
        stop_local_server()

    # Separate ports prevent an old CPU server from being mistaken for a GPU server.
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
        with urllib.request.urlopen(req, timeout=2) as response:
            if response.status == 200:
                if progress:
                    progress("Reutilizando o servidor local de IA já ativo.")
                _SERVER_BACKEND = selected_backend
                _SERVER_GPU_LAYERS = selected_layers
                _SERVER_GPU_DEVICE = requested_device
                return f"http://127.0.0.1:{port}/v1"
    except Exception:
        pass

    device = None
    if selected_backend == "GPU":
        devices = list_gpu_devices()
        vulkan_devices = [item for item in devices if item.lower().startswith("vulkan")]
        if not vulkan_devices:
            raise RuntimeError(
                "O runtime não detectou uma GPU Vulkan compatível. "
                "Mantenha CPU selecionada ou atualize o driver de vídeo."
            )
        available_ids = [item.split(":", 1)[0].strip() for item in vulkan_devices]
        device = selected_device if selected_device in available_ids else available_ids[0]
        selected_device = device
        if progress:
            selected_label = next((item for item in vulkan_devices if item.split(":", 1)[0].strip() == device), vulkan_devices[0])
            progress(f"GPU selecionada: {selected_label}. Preparando offload...")

    model_path = ensure_model(progress)
    exe = runtime_executable()
    log_path = data_dir() / ("llama-server-gpu.log" if selected_backend == "GPU" else "llama-server.log")
    threads = max(4, min(6, (os.cpu_count() or 8) // 3))

    if selected_backend == "GPU":
        acceleration = ["--device", device, "--n-gpu-layers", str(selected_layers)]
        label = f"GPU Vulkan ({device}, {selected_layers} camadas)"
    else:
        acceleration = ["--n-gpu-layers", "0"]
        label = "CPU seguro (GPU desativada)"

    if progress:
        progress(f"Iniciando IA integrada: {label}. Carregando modelo...")
    log_handle = open(log_path, "ab")
    command = [
        str(exe), "--model", str(model_path),
        "--host", "127.0.0.1", "--port", str(port),
        "--ctx-size", "8192", "--threads", str(threads),
        "--threads-batch", str(threads),
        "--batch-size", "128", "--ubatch-size", "64",
        "--parallel", "1", "--alias", "slideforge-local",
        "--no-webui",
    ] + acceleration
    try:
        creation_flags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        )
        _SERVER = subprocess.Popen(
            command,
            cwd=str(exe.parent),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            creationflags=creation_flags,
        )
        if _wait_ready(_SERVER, port=port):
            log_handle.close()
            _SERVER_BACKEND = selected_backend
            _SERVER_GPU_LAYERS = selected_layers
            _SERVER_GPU_DEVICE = requested_device
            atexit.register(stop_local_server)
            if progress:
                progress(f"IA integrada pronta: {label}")
            return f"http://127.0.0.1:{port}/v1"
        stop_local_server()
        log_handle.close()
    except Exception:
        try:
            log_handle.close()
        except Exception:
            pass
        stop_local_server()

    detail = ""
    try:
        detail = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
    except Exception:
        pass
    if selected_backend == "GPU":
        guidance = (
            "A inicialização pela GPU Vulkan falhou. O SlideForge não mudou silenciosamente "
            "para GPU nem alterou o driver. Abra Configurações e selecione CPU para continuar."
        )
    else:
        guidance = "Não foi possível iniciar a IA integrada em CPU."
    raise RuntimeError(guidance + "\\nLog: " + str(log_path) + "\\n" + detail)

[executed on device: X99-PC (ac21863b-926b-4ad0-a2ec-22f8db0d245e)]