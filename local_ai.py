import atexit
import hashlib
import json
import re
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from version import __version__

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
IS_WINDOWS = os.name == "nt"
SERVER_NAME = "llama-server.exe" if IS_WINDOWS else "llama-server"
GPU_MAX_LAYERS = 28          # camadas Transformer do Qwen2.5-7B
DEFAULT_CTX_SIZE = 8192
MIN_CTX_SIZE, MAX_CTX_SIZE = 2048, 32768
MAX_LOG_BYTES = 5 * 1024 * 1024
CPU_PORT = 39391
GPU_PORT = 39392
PORT = CPU_PORT
_SERVER = None
_SERVER_BACKEND = None
_SERVER_GPU_LAYERS = 0
_SERVER_GPU_DEVICE = ""
_SERVER_CTX = DEFAULT_CTX_SIZE
_SERVER_MODEL = ""
_REMOTE_HASHES = None


def resource_dir():
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def data_dir():
    if IS_WINDOWS:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        path = base / APP_NAME
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
        path = base / APP_NAME.lower()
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

        headers = {"User-Agent": "SlideForge/" + __version__, "Accept": "*/*"}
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


def _remote_sha256(filename):
    """SHA-256 publicado pelo Hugging Face (LFS) para um arquivo do modelo; None se indisponível."""
    global _REMOTE_HASHES
    if _REMOTE_HASHES is None:
        _REMOTE_HASHES = {}
        try:
            request = urllib.request.Request(
                f"https://huggingface.co/api/models/{MODEL_REPO}/tree/main",
                headers={"User-Agent": "SlideForge/" + __version__, "Accept": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=15) as response:
                for entry in json.loads(response.read().decode("utf-8")):
                    oid = (entry.get("lfs") or {}).get("oid")
                    if entry.get("path") and oid:
                        _REMOTE_HASHES[entry["path"]] = str(oid).lower()
        except Exception:
            pass
    return _REMOTE_HASHES.get(filename)


def _file_sha256(path, progress=None, label=""):
    digest = hashlib.sha256()
    total = max(1, Path(path).stat().st_size)
    done = 0
    last_report = 0.0
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(8 * 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            done += len(chunk)
            now = time.monotonic()
            if progress and now - last_report >= 0.5:
                progress(f"{label}: verificando integridade {done * 100 // total}%")
                last_report = now
    return digest.hexdigest()


def _marker(path):
    return Path(str(path) + ".sha256ok")


def verify_model_file(path, progress=None, label="Modelo"):
    """Confere o SHA-256 do arquivo. Retorna True/False, ou None se o hash remoto não pôde ser obtido."""
    path = Path(path)
    marker = _marker(path)
    size = path.stat().st_size
    if marker.exists() and marker.read_text(encoding="utf-8", errors="ignore").strip() == str(size):
        return True
    expected = _remote_sha256(path.name)
    if not expected:
        return None
    if _file_sha256(path, progress, label) != expected:
        return False
    marker.write_text(str(size), encoding="utf-8")
    return True


def ensure_model(progress=None):
    folder = model_dir()
    for index, filename in enumerate(MODEL_FILES, start=1):
        target = folder / filename
        expected = MODEL_SIZES[filename]
        label = f"Baixando modelo Qwen 7B ({index}/2)"
        if not (target.exists() and target.stat().st_size == expected):
            _download(MODEL_BASE + filename, target, progress, label, expected)
        elif progress:
            progress(f"Modelo verificado: arquivo {index}/2")
        result = verify_model_file(target, progress, f"Modelo Qwen 7B ({index}/2)")
        if result is False:
            target.unlink(missing_ok=True)
            _marker(target).unlink(missing_ok=True)
            raise RuntimeError(
                f"O arquivo {filename} está corrompido (SHA-256 diferente do publicado). "
                "Ele foi removido; execute novamente para baixar de novo."
            )
        if result is None and progress:
            progress("Aviso: não foi possível obter o SHA-256 publicado; integridade conferida só pelo tamanho.")
    return folder / MODEL_FILES[0]


def runtime_executable():
    exe = resource_dir() / RUNTIME_RELATIVE / SERVER_NAME
    if not exe.is_file():
        raise RuntimeError(
            "O mecanismo de IA integrado não foi encontrado. Recompile o SlideForge "
            "incluindo a pasta runtime/llama."
        )
    if not IS_WINDOWS and not os.access(exe, os.X_OK):
        try:
            exe.chmod(exe.stat().st_mode | 0o111)
        except OSError:
            pass
    return exe


def _runtime_env(exe):
    """Ambiente do llama-server; no Linux as bibliotecas .so ficam ao lado do executável."""
    env = os.environ.copy()
    if not IS_WINDOWS:
        folder = str(Path(exe).parent)
        current = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = folder + (os.pathsep + current if current else "")
    return env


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
    global _SERVER, _SERVER_BACKEND, _SERVER_GPU_LAYERS, _SERVER_GPU_DEVICE, _SERVER_CTX, _SERVER_MODEL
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
    _SERVER_CTX = DEFAULT_CTX_SIZE
    _SERVER_MODEL = ""


def server_state():
    """Estado estruturado do servidor local, para a interface (sem interpretar texto de progresso)."""
    return {
        "running": _SERVER_BACKEND is not None,
        "backend": _SERVER_BACKEND,
        "layers": _SERVER_GPU_LAYERS,
        "device": _SERVER_GPU_DEVICE,
        "ctx_size": _SERVER_CTX,
    }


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
            env=_runtime_env(exe),
        )
        output = (result.stdout or "") + "\n" + (result.stderr or "")
        devices = []
        for line in output.splitlines():
            line = line.strip()
            if ":" in line and ("Vulkan" in line or "CUDA" in line or "OpenCL" in line):
                devices.append(line)
        return devices
    except Exception:
        return []



def _find_existing_server_posix(port):
    """Varre /proc procurando um llama-server iniciado com --port <port>."""
    proc = Path("/proc")
    if not proc.is_dir():
        return None
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            parts = (entry / "cmdline").read_bytes().split(b"\0")
            args = [p.decode("utf-8", "replace") for p in parts if p]
            # args[0] é o binário; args[1] cobre o caso de wrappers/scripts interpretados.
            named = next((a for a in args[:2] if Path(a).name == SERVER_NAME), None)
            if named is None:
                continue
            command = " ".join(args)
            match = re.search(r"--port(?:=|\s+)(\d+)", command)
            if not match or int(match.group(1)) != int(port):
                continue
            executable = named
            if not Path(named).is_absolute():
                try:
                    executable = os.readlink(entry / "exe")
                except OSError:
                    pass
            return {"ProcessId": int(entry.name), "ExecutablePath": executable, "CommandLine": command}
        except (OSError, ValueError):
            continue
    return None


def _find_existing_server(port):
    """Read the actual command line of llama-server on a reserved SlideForge port."""
    if not IS_WINDOWS:
        return _find_existing_server_posix(port)

    script = (
        "$p = Get-CimInstance Win32_Process -Filter \"Name='llama-server.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*--port {int(port)}*' }} | "
        "Select-Object ProcessId, ExecutablePath, CommandLine; "
        "ConvertTo-Json -InputObject @($p) -Compress"
    )
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            creationflags=flags,
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        data = json.loads(result.stdout)
        if isinstance(data, dict):
            data = [data]
        return next((item for item in data if isinstance(item, dict)), None)
    except Exception:
        return None


def _server_cli_matches(info, port, backend, layers, device, ctx_size=None, model_path=None):
    """Return true only when an existing process was started with this exact configuration."""
    if not isinstance(info, dict):
        return False

    command = str(info.get("CommandLine") or "")
    port_match = re.search(r"--port(?:=|\s+)(\d+)", command)
    layers_match = re.search(r"--n-gpu-layers(?:=|\s+)(\d+)", command)
    device_match = re.search(r"--device(?:=|\s+)([^\s\"']+)", command)

    if not port_match or int(port_match.group(1)) != int(port):
        return False
    if ctx_size is not None:
        ctx_match = re.search(r"--ctx-size(?:=|\s+)(\d+)", command)
        if not ctx_match or int(ctx_match.group(1)) != int(ctx_size):
            return False
    if model_path:
        model_match = re.search(r"--model(?:=|\s+)(\"[^\"]+\"|\S+)", command)
        found = model_match.group(1).strip('"') if model_match else ""
        if found.replace("/", "\\").lower() != str(model_path).replace("/", "\\").lower():
            return False
    if backend == "GPU":
        return bool(
            layers_match
            and int(layers_match.group(1)) == int(layers)
            and device_match
            and device_match.group(1) == str(device)
        )
    return bool(layers_match and int(layers_match.group(1)) == 0)


def _stop_owned_existing_server(info, progress=None):
    """Stop an orphan only when its executable belongs to this SlideForge project."""
    if not isinstance(info, dict):
        return False

    executable = Path(str(info.get("ExecutablePath") or ""))
    project_root = resource_dir().resolve()
    try:
        owned = (
            executable.name.lower() in ("llama-server.exe", "llama-server")
            and executable.resolve().is_relative_to(project_root)
        )
    except Exception:
        owned = False

    pid = int(info.get("ProcessId") or 0)
    if not owned or pid <= 0:
        return False

    if not _terminate_pid(pid):
        return False
    if progress:
        progress("Encerrando o servidor antigo para aplicar o novo offload...")
    return True


def _pid_alive(pid):
    """True se o processo existe e não é um zumbi (POSIX)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(errors="replace")
        return stat.rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def _terminate_pid(pid):
    """Encerra um processo (e filhos no Windows). Retorna True se ele deixou de existir."""
    if IS_WINDOWS:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            result = subprocess.run(
                ["taskkill.exe", "/PID", str(pid), "/T", "/F"],
                capture_output=True, text=True, timeout=10, creationflags=flags,
            )
            return result.returncode == 0
        except Exception:
            return False
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.1)
    try:
        os.kill(pid, signal.SIGKILL)
        return True
    except ProcessLookupError:
        return True
    except OSError:
        return False



def ensure_local_server(progress=None, backend="CPU", gpu_layers=8, gpu_device="",
                        ctx_size=DEFAULT_CTX_SIZE, model_path=""):
    """Start the local inference server and verify that the requested offload is active."""
    global _SERVER, _SERVER_BACKEND, _SERVER_GPU_LAYERS, _SERVER_GPU_DEVICE, _SERVER_CTX, _SERVER_MODEL

    try:
        selected_ctx = int(ctx_size or DEFAULT_CTX_SIZE)
    except (TypeError, ValueError):
        selected_ctx = DEFAULT_CTX_SIZE
    selected_ctx = max(MIN_CTX_SIZE, min(MAX_CTX_SIZE, selected_ctx))
    custom_model = str(model_path or "").strip()
    if custom_model and not Path(custom_model).is_file():
        raise RuntimeError(f"O arquivo de modelo personalizado não foi encontrado: {custom_model}")

    selected_backend = "GPU" if str(backend).strip().upper() in ("GPU", "VULKAN") else "CPU"
    selected_layers = max(1, min(GPU_MAX_LAYERS, int(gpu_layers or 8))) if selected_backend == "GPU" else 0
    selected_device = str(gpu_device or "").strip() if selected_backend == "GPU" else ""
    port = GPU_PORT if selected_backend == "GPU" else CPU_PORT

    if selected_backend == "GPU":
        devices = list_gpu_devices()
        vulkan_devices = [item for item in devices if item.lower().startswith("vulkan")]
        if not vulkan_devices:
            raise RuntimeError(
                "O runtime não detectou uma GPU Vulkan compatível. "
                "Mantenha CPU selecionada ou atualize o driver de vídeo."
            )

        available_ids = [item.split(":", 1)[0].strip() for item in vulkan_devices]
        selected_device = selected_device if selected_device in available_ids else available_ids[0]
        selected_label = next(
            (
                item for item in vulkan_devices
                if item.split(":", 1)[0].strip() == selected_device
            ),
            vulkan_devices[0],
        )
        if progress:
            progress(
                f"GPU selecionada: {selected_label}. "
                f"Offload solicitado: {selected_layers}/{GPU_MAX_LAYERS} camadas."
            )

    if _SERVER is not None and _SERVER.poll() is None:
        same_config = (
            _SERVER_BACKEND == selected_backend
            and _SERVER_CTX == selected_ctx
            and _SERVER_MODEL == custom_model
            and (
                selected_backend == "CPU"
                or (
                    _SERVER_GPU_LAYERS == selected_layers
                    and _SERVER_GPU_DEVICE == selected_device
                )
            )
        )
        if same_config:
            if progress:
                progress(
                    f"Servidor local ativo com configuração verificada: "
                    f"{selected_layers}/{GPU_MAX_LAYERS} camadas."
                )
            return f"http://127.0.0.1:{port}/v1"
        stop_local_server()

    # A healthy port is not proof that the process uses the requested layer count.
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
        with urllib.request.urlopen(req, timeout=2) as response:
            if response.status == 200:
                existing = _find_existing_server(port)
                if _server_cli_matches(
                    existing, port, selected_backend, selected_layers, selected_device,
                    ctx_size=selected_ctx, model_path=custom_model or None,
                ):
                    if progress:
                        progress(
                            "Reutilizando o servidor local de IA "
                            f"(configuração verificada): {selected_layers}/{GPU_MAX_LAYERS} camadas."
                        )
                    _SERVER_BACKEND = selected_backend
                    _SERVER_GPU_LAYERS = selected_layers
                    _SERVER_GPU_DEVICE = selected_device
                    _SERVER_CTX = selected_ctx
                    _SERVER_MODEL = custom_model
                    return f"http://127.0.0.1:{port}/v1"

                if not _stop_owned_existing_server(existing, progress):
                    raise RuntimeError(
                        "Já existe um servidor na porta local, mas ele não está usando "
                        "o offload solicitado. O SlideForge não vai reutilizá-lo como "
                        "se estivesse configurado corretamente."
                    )

                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                            time.sleep(0.25)
                    except OSError:
                        break
                else:
                    raise RuntimeError(
                        "O servidor antigo não liberou a porta para aplicar o novo offload."
                    )
    except RuntimeError:
        raise
    except Exception:
        pass

    model_file = Path(custom_model) if custom_model else ensure_model(progress)
    exe = runtime_executable()
    log_path = data_dir() / (
        "llama-server-gpu.log" if selected_backend == "GPU" else "llama-server.log"
    )
    threads = max(4, min(6, (os.cpu_count() or 8) // 3))

    if selected_backend == "GPU":
        acceleration = [
            "--device", selected_device,
            "--n-gpu-layers", str(selected_layers),
        ]
        label = f"GPU Vulkan ({selected_device}, {selected_layers}/{GPU_MAX_LAYERS} camadas)"
    else:
        acceleration = ["--n-gpu-layers", "0"]
        label = "CPU seguro (GPU desativada)"

    if progress:
        progress(f"Iniciando IA integrada: {label}. Carregando modelo...")

    try:
        if log_path.exists() and log_path.stat().st_size > MAX_LOG_BYTES:
            log_path.replace(log_path.with_suffix(".log.1"))
    except OSError:
        pass
    log_handle = open(log_path, "ab")
    command = [
        str(exe), "--model", str(model_file),
        "--host", "127.0.0.1", "--port", str(port),
        "--ctx-size", str(selected_ctx), "--threads", str(threads),
        "--threads-batch", str(threads),
        "--batch-size", "128", "--ubatch-size", "64",
        "--parallel", "1", "--alias", "slideforge-local",
        "--no-webui",
    ] + acceleration

    try:
        popen_options = {}
        if IS_WINDOWS:
            popen_options["creationflags"] = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
            )
        else:
            popen_options["preexec_fn"] = lambda: os.nice(5)
        _SERVER = subprocess.Popen(
            command,
            cwd=str(exe.parent),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            env=_runtime_env(exe),
            **popen_options,
        )
        if _wait_ready(_SERVER, port=port):
            log_handle.close()
            _SERVER_BACKEND = selected_backend
            _SERVER_GPU_LAYERS = selected_layers
            _SERVER_GPU_DEVICE = selected_device
            _SERVER_CTX = selected_ctx
            _SERVER_MODEL = custom_model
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
            "para CPU nem alterou o driver. Reduza o offload ou selecione CPU para continuar."
        )
    else:
        guidance = "Não foi possível iniciar a IA integrada em CPU."
    raise RuntimeError(guidance + "\nLog: " + str(log_path) + "\n" + detail)
