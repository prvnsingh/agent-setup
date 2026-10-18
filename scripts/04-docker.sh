#!/usr/bin/env bash
# Docker Engine inside WSL + NVIDIA Container Toolkit,
# plus bubblewrap/socat for pi's OS-level sandbox.
# Needs sudo. Safe to re-run.
#
# Use Docker Engine here OR Docker Desktop's WSL integration for this distro, never both:
# they fight over the `docker` CLI and socket.
set -euo pipefail

say() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }

# --- Pre-flight -------------------------------------------------------------------------------
# Desktop's WSL integration symlinks its CLI tools into /usr/bin and /usr/local/bin, and leaves those
# links behind (dangling) when integration is turned off. Live links = integration active -> stop.
# Dangling links = leftovers -> remove them so Docker Engine's own binaries take their place.
desktop_links=$(find /usr/bin /usr/local/bin -maxdepth 1 -type l -lname '/mnt/wsl/docker-desktop/*' 2>/dev/null || true)
for link in $desktop_links; do
  if [ -e "$link" ]; then
    echo "Docker Desktop's WSL integration is still active for this distro ($link works)."
    echo "Disable it: Docker Desktop > Settings > Resources > WSL integration > turn off Ubuntu-24.04 > Apply,"
    echo "then run 'wsl --shutdown' from PowerShell, reopen the terminal and re-run this script."
    exit 1
  fi
done
NVSMI="$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)"   # WSL ships it outside PATH
if ! "$NVSMI" -L >/dev/null 2>&1; then
  echo "nvidia-smi is not working in WSL - fix the Windows NVIDIA driver first."; exit 1
fi
sudo -v   # ask for the password once, up front
if [ -n "$desktop_links" ]; then
  echo "Removing leftover Docker Desktop links:"
  # shellcheck disable=SC2086  # one link per word
  printf '  %s\n' $desktop_links
  # shellcheck disable=SC2086
  sudo rm -f $desktop_links
fi

# --- Docker Engine from Docker's official apt repo ----------------------------------------
say "Adding Docker apt repository"
sudo install -m 0755 -d /etc/apt/keyrings
if [ ! -f /etc/apt/keyrings/docker.asc ]; then
  sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  sudo chmod a+r /etc/apt/keyrings/docker.asc
fi
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null

# --- NVIDIA Container Toolkit repo --------------------------------------------------------
say "Adding NVIDIA Container Toolkit repository"
if [ ! -f /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg ]; then
  curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
    | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
fi
curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
  | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
  | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list >/dev/null

# --- Install ----------------------------------------------------------------------------------
say "Installing packages"
sudo apt-get update
sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin \
  nvidia-container-toolkit \
  bubblewrap socat

# --- Configure --------------------------------------------------------------------------------
say "Configuring Docker"
sudo usermod -aG docker "$USER"
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl enable --now docker containerd
sudo systemctl restart docker

# --- Verify -----------------------------------------------------------------------------------
say "Verifying"
sudo docker --version
sudo docker compose version
sudo docker run --rm hello-world >/dev/null && echo "hello-world container: OK"
echo -n "GPU inside a container: "
sudo docker run --rm --gpus all ubuntu nvidia-smi -L
bwrap --version

say "Done"
echo "Open a NEW terminal (or run: newgrp docker) so 'docker' works without sudo."
echo "If image pulls fail with TLS/proxy errors, configure your proxy for dockerd (see docs/troubleshooting.md)."
