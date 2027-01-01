#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

pkg update -y
pkg install -y python git iproute2

REPO="$HOME/ubuntudesktopos"
if [ ! -d "$REPO/.git" ]; then
  git clone --depth 1 https://github.com/MohammedRiyashB/ubuntudesktopos.git "$REPO"
else
  git -C "$REPO" pull --ff-only
fi

python -m venv "$HOME/.venvs/ubuntukeyboard"
"$HOME/.venvs/ubuntukeyboard/bin/python" -m pip install --upgrade pip
"$HOME/.venvs/ubuntukeyboard/bin/python" -m pip install --extra-index-url https://termux-user-repository.github.io/pypi/ "pydantic==2.12.5" "fastapi>=0.115,<1" "uvicorn>=0.30,<1" "websockets>=12,<16"

cd "$REPO"
echo
echo "Starting local phone keyboard server. Keep this Termux session running."
"$HOME/.venvs/ubuntukeyboard/bin/python" termux/keyboard_server.py &
SERVER_PID=$!
sleep 2
echo "Opening the local keyboard in Chrome: http://127.0.0.1:8765"
am start -n com.android.chrome/com.google.android.apps.chrome.Main -a android.intent.action.VIEW -d "http://127.0.0.1:8765" >/dev/null 2>&1 || am start -a android.intent.action.VIEW -d "http://127.0.0.1:8765"
wait "$SERVER_PID"
