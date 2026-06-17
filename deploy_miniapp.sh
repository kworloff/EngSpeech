#!/bin/bash
# Deploy miniapp + bot/API changes to production
# Usage: bash deploy_miniapp.sh [--bot] [--api]
#   --bot   also restart the Telegram bot service
#   --api   also restart the FastAPI service

set -e

SERVER="root@144.31.165.104"
SERVER_DIR="/root/engspeech"
DIST_DIR="miniapp/dist"
SSHPASS="sshpass -p '20maybest'"

_ssh() { sshpass -p '20maybest' ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 "$SERVER" "$@"; }
_scp() { sshpass -p '20maybest' scp -o StrictHostKeyChecking=no -r "$@"; }

RESTART_BOT=false
RESTART_API=false
for arg in "$@"; do
  case $arg in
    --bot) RESTART_BOT=true ;;
    --api) RESTART_API=true ;;
  esac
done

echo "→ Building React app..."
cd miniapp && npm run build && cd ..

echo "→ Committing source changes..."
git add -A
git diff --cached --quiet || git commit -m "deploy: miniapp $(date +%Y-%m-%d\ %H:%M)"
git push

echo "→ Pulling latest on server..."
_ssh "cd $SERVER_DIR && git pull"

echo "→ Uploading dist to server..."
_scp ${DIST_DIR}/* ${SERVER}:${SERVER_DIR}/${DIST_DIR}/

if $RESTART_API; then
  echo "→ Restarting API + CRM services..."
  _ssh "systemctl restart engspeech-api engspeech-crm"
fi

if $RESTART_BOT; then
  echo "→ Restarting bot service..."
  _ssh "cd $SERVER_DIR && source .venv/bin/activate && alembic upgrade head && systemctl restart engspeak"
fi

echo "✓ Done! https://engspeech.fun"
