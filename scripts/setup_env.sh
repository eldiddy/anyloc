#!/usr/bin/env bash
# Python stays inside the checkout by default. Supply TORCH_INDEX for a
# different wheel source, or TORCH_INDEX="" for the normal PyPI package.
set -euo pipefail
cd "$(dirname "$0")/.."
VENV=${VENV:-.venv}
PY=${PYTHON:-python3}
if [ ! -x "$VENV/bin/python" ]; then "$PY" -m venv "$VENV"; fi
python_bin="$VENV/bin/python"
if [ "$(uname -s)" = Linux ]; then
    TORCH_INDEX=${TORCH_INDEX-https://download.pytorch.org/whl/cpu}
fi
if [ -n "${TORCH_INDEX:-}" ]; then
    "$python_bin" -m pip install "torch>=2.3" --index-url "$TORCH_INDEX"
fi
"$python_bin" -m pip install -r requirements.txt
bash scripts/models.sh
"$python_bin" -c 'import torch; print("PyTorch", torch.__version__, "| CUDA available", torch.cuda.is_available())'
echo "Activate with: source $VENV/bin/activate"
