#!/usr/bin/env bash
# ============================================================
#  AutoPost Studio - Smart launcher (Mac / Linux)
#  Installs only what's missing; waits for the server before
#  opening the browser.
# ============================================================
set -e
cd "$(dirname "$0")"

command -v python3 >/dev/null 2>&1 || { echo "[ERROR] python3 nahi mila."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "[ERROR] node nahi mila (nodejs.org se LTS)."; exit 1; }

echo "[1/5] Environment file..."
python3 scripts/setup_env.py

echo "[2/5] Backend setup..."
[ -d backend/venv ] || python3 -m venv backend/venv
if [ ! -f backend/venv/.deps_ok ]; then
  echo "  Backend packages install (pehli baar)..."
  backend/venv/bin/pip install -q -r backend/requirements.txt
  touch backend/venv/.deps_ok
else
  echo "  Backend packages ready - skip."
fi

echo "[3/5] Backend server start (background)..."
(cd backend && venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &)

echo "[4/5] Dashboard setup..."
cd frontend
[ -f .env ] || cp .env.example .env
if [ ! -d node_modules ]; then
  echo "  Dashboard packages install (pehli baar)..."
  npm install --silent
else
  echo "  Dashboard packages ready - skip."
fi

echo "[5/5] Dashboard start..."
(npm run dev &)

echo "  Server tayyar hone ka intezar..."
for i in $(seq 1 60); do
  if (echo > /dev/tcp/127.0.0.1/5173) >/dev/null 2>&1; then
    echo "  Ready! Browser khul raha hai."
    ( command -v xdg-open >/dev/null && xdg-open http://localhost:5173 ) 2>/dev/null || \
    ( command -v open >/dev/null && open http://localhost:5173 ) 2>/dev/null || true
    break
  fi
  sleep 2
done

echo "  Chal raha hai: http://localhost:5173  (rokne ke liye Ctrl+C)"
wait
