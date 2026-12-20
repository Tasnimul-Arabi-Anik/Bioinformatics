#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
codex login status
mkdir -p "$HOME/.config/systemd/user" "$HOME/.local/share/bioresearch/chat"
cat > "$HOME/.config/systemd/user/bioresearch-codex.service" <<EOF
[Unit]
Description=BioResearch private Codex chat
[Service]
Type=simple
WorkingDirectory=%h/.local/share/bioresearch/chat
Environment=PATH=$(dirname "$(command -v codex)"):/usr/bin:/bin
Environment=CODEX_HOME=%h/.codex
ExecStart=/usr/bin/python3 "$PWD/scripts/codex-chat.py"
UMask=0077
NoNewPrivileges=yes
LimitCORE=0
MemoryMax=1G
Environment=TOKIO_WORKER_THREADS=4 RAYON_NUM_THREADS=4
TasksMax=512
Restart=on-failure
RestartSec=5
[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now bioresearch-codex
systemctl --user restart bioresearch-codex
