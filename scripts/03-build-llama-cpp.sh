#!/usr/bin/env bash
# Build llama.cpp with CUDA for this machine's GPU. No sudo. Re-run to update.
# The CUDA architecture is detected from nvidia-smi (e.g. 8.9 -> 89); override with CUDA_ARCH=86.
set -euo pipefail

SRC="${SRC:-$HOME/src/llama.cpp}"
export PATH="/usr/local/cuda/bin:$PATH"
command -v nvcc >/dev/null || { echo "nvcc not found - run 01-system-packages.sh first"; exit 1; }
NVSMI="$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)"
CUDA_ARCH="${CUDA_ARCH:-$("$NVSMI" --query-gpu=compute_cap --format=csv,noheader | head -1 | tr -d '.')}"
[ -n "$CUDA_ARCH" ] || { echo "could not detect the GPU's compute capability; set CUDA_ARCH"; exit 1; }
echo "Building for CUDA architecture sm_$CUDA_ARCH"

if [ -d "$SRC/.git" ]; then git -C "$SRC" pull --ff-only
else git clone --depth 1 https://github.com/ggml-org/llama.cpp "$SRC"; fi

cmake -S "$SRC" -B "$SRC/build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=ON \
  -DCMAKE_CUDA_ARCHITECTURES="$CUDA_ARCH" \
  -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
cmake --build "$SRC/build" -j 6 --target llama-server llama-cli llama-bench

mkdir -p ~/.local/bin
for b in llama-server llama-cli llama-bench; do ln -sf "$SRC/build/bin/$b" ~/.local/bin/$b; done
llama-server --version
