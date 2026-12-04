param(
    [int]$Port = 8000,
    [string]$CacheDir = ".neuroos_cache",
    [switch]$CpuOnly
)
$env:PYTHONPATH = "src"
$env:NEUROOS_CACHE_DIR = $CacheDir
if ($CpuOnly) { $env:CUDA_VISIBLE_DEVICES = "" }
python -m uvicorn neuroos.api.app:create_app --factory --host 127.0.0.1 --port $Port
