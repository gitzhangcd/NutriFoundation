#!/bin/bash
h=$(hostname) || exit 91
printf 'HOST=%s\n' "$h"
[ "$h" = node01 ] || exit 92
[ "$(id -un)" = zcd ] && [ "$(pwd -P)" = /data/home/zcd/projects/NutriFoundation ] || exit 93
set -euo pipefail
umask 077
base="$PWD/.runtime"
out="$PWD/runs/B2/U3-B/C2/R2/P2/A2/p4_remote_preparation_001"
export HOME="$base/runtime-home" HF_HOME="$base/cache/hf" PIP_CACHE_DIR="$base/cache/pip" TMPDIR="$base/tmp" XDG_CACHE_HOME="$base/cache/xdg" UV_CACHE_DIR="$base/cache/uv" UV_PYTHON_INSTALL_DIR="$base/envs/python"
export TORCH_HOME="$base/cache/torch" TRITON_CACHE_DIR="$base/cache/triton" CUDA_CACHE_PATH="$base/cache/cuda"
export UV_NO_CONFIG=1 UV_CONCURRENT_DOWNLOADS=2 UV_CONCURRENT_INSTALLS=2 UV_CONCURRENT_BUILDS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HUGGINGFACE_HUB_TOKEN PIP_INDEX_URL PIP_EXTRA_INDEX_URL
mkdir -p "$HOME" "$TORCH_HOME" "$TRITON_CACHE_DIR" "$CUDA_CACHE_PATH"
set -C
printf '%s\n' "$$" > "$out/ProvisioningPID_attempt002.txt"
set +C
trap 'x=$?; printf "PROVISIONING_EXIT_CODE=%s\n" "$x"' EXIT
echo "PROVISIONING_STARTED_NO_GPU"
uv="$base/bin/uv"
py="$base/envs/p4-cuda-v02/bin/python"
input="configs/udf/u3r2p2a2/A28P4RemoteRequirements_v0.2.in"
lock="$out/RemoteRequirements.lock"
[ ! -e "$lock" ] && [ ! -e "$out/RemoteEnvironmentManifest.json" ] || { echo EXISTING_PROVISIONING_OUTPUT_STOP; exit 94; }
printf 'ENVIRONMENT_LOCK_BEGIN\n'
"$uv" --no-config pip compile --python "$py" --generate-hashes --only-binary :all: --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cu128 --output-file "$lock" "$input"
printf 'ENVIRONMENT_INSTALL_BEGIN\n'
"$uv" --no-config pip install --python "$py" --require-hashes --only-binary :all: --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cu128 -r "$lock"
"$uv" --no-config pip check --python "$py"
"$py" -B - <<'PY'
from pathlib import Path
import json,hashlib,importlib.metadata as md,sys,os,torch,transformers
assert os.environ["CUDA_VISIBLE_DEVICES"]==""
assert torch.version.cuda=="12.8" and torch.__version__=="2.8.0+cu128" and transformers.__version__=="4.55.4"
root=Path("runs/B2/U3-B/C2/R2/P2/A2/p4_remote_preparation_001")
r={"version":"A2.8-P4-REMOTE-ENVIRONMENT-MANIFEST-v0.2","status":"PASS_PINNED_PYTHON_IMPORTS_CUDA_BUILD_ONLY","python":sys.version.split()[0],"torch":torch.__version__,"torch_cuda_build":torch.version.cuda,"transformers":transformers.__version__,"requirements_lock_sha256":hashlib.sha256((root/"RemoteRequirements.lock").read_bytes()).hexdigest(),"packages":{x.metadata["Name"]:x.version for x in md.distributions()},"gpu_runtime_executed":False,"source_data_read":False}
raw=(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n").encode()
with (root/"RemoteEnvironmentManifest.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({"status":r["status"],"manifest_sha256":hashlib.sha256(raw).hexdigest(),"torch":r["torch"],"cuda_build":r["torch_cuda_build"]}),flush=True)
PY
echo "PUBLIC_MODEL_DOWNLOAD_BEGIN"
"$py" -B scripts/a28_p41b_download_model.py
echo "PROVISIONING_COMPLETED_NO_GPU_GENERATION"
