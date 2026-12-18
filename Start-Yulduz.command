#!/bin/zsh
set -e
unsetopt BG_NICE
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
url=http://127.0.0.1:8012
ready() {
  /usr/bin/curl -fs --max-time 1 "$url/" | /usr/bin/grep -q 'Yulduz Bank'
}
if ready; then
  open "$url/admin"
  exit 0
fi
if [[ ! -x .venv/bin/python ]]; then
  if command -v python3.12 >/dev/null; then
    python3.12 -m venv .venv
  else
    python3 -m venv .venv
  fi
fi
if ! .venv/bin/python -c 'import pyotp, qrcode, argon2, fastapi, uvicorn, websockets' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
echo "Yulduz Bank · $url · Для остановки нажми Ctrl+C"
(
 for i in {1..70}; do
   if ready; then open "$url/admin"; exit 0; fi
   sleep 0.2
 done
) &
exec .venv/bin/python serve.py
