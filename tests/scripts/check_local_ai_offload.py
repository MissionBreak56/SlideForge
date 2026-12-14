import local_ai


gpu_28 = {
    "ProcessId": 9991,
    "ExecutablePath": r"C:\SlideForge\runtime\llama\llama-server.exe",
    "CommandLine": (
        r"C:\SlideForge\runtime\llama\llama-server.exe "
        "--host 127.0.0.1 --port 39392 --device Vulkan0 --n-gpu-layers 28"
    ),
}
gpu_8 = {
    **gpu_28,
    "CommandLine": gpu_28["CommandLine"].replace("--n-gpu-layers 28", "--n-gpu-layers 8"),
}
cpu = {
    "ProcessId": 9992,
    "ExecutablePath": r"C:\SlideForge\runtime\llama\llama-server.exe",
    "CommandLine": (
        r"C:\SlideForge\runtime\llama\llama-server.exe "
        "--host 127.0.0.1 --port 39391 --n-gpu-layers 0"
    ),
}

assert local_ai._server_cli_matches(gpu_28, 39392, "GPU", 28, "Vulkan0")
assert not local_ai._server_cli_matches(gpu_8, 39392, "GPU", 28, "Vulkan0")
assert local_ai._server_cli_matches(gpu_8, 39392, "GPU", 8, "Vulkan0")
assert local_ai._server_cli_matches(cpu, 39391, "CPU", 0, "")
assert not local_ai._server_cli_matches(cpu, 39392, "GPU", 28, "Vulkan0")

print("GPU_OFFLOAD_COMMAND_VERIFICATION_OK")
