#!/usr/bin/env bash
# Mở Voice Studio cho mạng nội bộ (không cần đăng nhập). Lần đầu sẽ tự cài thư viện.
# Chỉ dùng trên máy này: VOICE_HOST=127.0.0.1 ./run.sh
export VOICE_HOST="${VOICE_HOST:-0.0.0.0}"
cd "$(dirname "$0")" && exec uv run python app.py
