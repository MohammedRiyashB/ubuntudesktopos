#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

pkg update -y
pkg install -y python git

REPO="$HOME/ubuntudesktopos"
if [ ! -d "$REPO/.git" ]; then
  git clone --depth 1 https://github.com/MohammedRiyashB/ubuntudesktopos.git "$REPO"
else
  git -C "$REPO" pull --ff-only
fi

python -m venv "$HOME/.venvs/ubuntukeyboard"
"$HOME/.venvs/ubuntukeyboard/bin/python" -m pip install --upgrade pip
"$HOME/.venvs/ubuntukeyboard/bin/python" -m pip install fastapi uvicorn

cd "$REPO"
echo
echo "Starting local phone keyboard server. Keep this Termux session running."
"$HOME/.venvs/ubuntukeyboard/bin/python" termux/keyboard_server.py
