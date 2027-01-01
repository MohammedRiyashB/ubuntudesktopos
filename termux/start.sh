#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg update -y
pkg install -y python
python -m pip install --upgrade pip
python -m pip install fastapi uvicorn
cd "$HOME/ubuntudesktopos"
python termux/keyboard_server.py
