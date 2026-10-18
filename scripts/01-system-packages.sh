#!/usr/bin/env bash
# System packages for a local coding-agent box on WSL2 Ubuntu 24.04.
# Needs sudo. Safe to re-run.
set -euo pipefail

sudo apt-get update
sudo apt-get install -y build-essential cmake ninja-build git-lfs pkg-config \
  libcurl4-openssl-dev ccache

# CUDA toolkit from NVIDIA's WSL-Ubuntu repo.
# This repo ships NO Linux GPU driver — WSL uses the Windows driver via /usr/lib/wsl/lib.
# Never install `cuda`, `cuda-drivers` or `nvidia-driver-*` inside WSL.
if ! dpkg -s cuda-keyring >/dev/null 2>&1; then
  tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/cuda-keyring.deb" \
    https://developer.download.nvidia.com/compute/cuda/repos/wsl-ubuntu/x86_64/cuda-keyring_1.1-1_all.deb
  sudo dpkg -i "$tmp/cuda-keyring.deb"
  rm -rf "$tmp"
  sudo apt-get update
fi
sudo apt-get install -y cuda-toolkit

git lfs install --skip-repo

# Put nvcc on PATH for future shells.
if ! grep -q '/usr/local/cuda/bin' ~/.zshrc; then
  # shellcheck disable=SC2016  # write the literal $PATH into .zshrc
  echo 'export PATH="/usr/local/cuda/bin:$PATH"' >> ~/.zshrc
fi

echo
/usr/local/cuda/bin/nvcc --version | tail -2
"$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)" --query-gpu=name,memory.total,driver_version --format=csv
