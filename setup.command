#!/bin/zsh
set -eu
cd -- "${0:A:h}"
export PATH="/Library/Frameworks/Python.framework/Versions/3.14/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
python3 -c 'import sys; assert sys.version_info >= (3,12), "Install Python 3.12 or later."'
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
./scripts/build-app.sh
.venv/bin/python -m agora.control doctor
echo "Ready. Double-click Agora.app to open your workspace."
