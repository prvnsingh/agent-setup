#!/usr/bin/env bash
# Build llama.cpp with CUDA for the RTX 3500 Ada (sm_89). No sudo. Re-run to update.
set -euo pipefail

SRC="${SRC:-$HOME/src/llama.cpp}"
export PATH="/usr/local/cuda/bin:$PATH"
command -v nvcc >/dev/null || { echo "nvcc not found - run 01-system-packages.sh first"; exit 1; }

if [ -d "$SRC/.git" ]; then git -C "$SRC" pull --ff-only
else git clone --depth 1 https://github.com/ggml-org/llama.cpp "$SRC"; fi

cmake -S "$SRC" -B "$SRC/build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=ON \
  -DCMAKE_CUDA_ARCHITECTURES=89 \
  -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
cmake --build "$SRC/build" -j 6 --target llama-server llama-cli llama-bench

mkdir -p ~/.local/bin
for b in llama-server llama-cli llama-bench; do ln -sf "$SRC/build/bin/$b" ~/.local/bin/$b; done
llama-server --version
