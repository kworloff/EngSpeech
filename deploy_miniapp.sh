#!/bin/bash
# Run from Mac: bash deploy_miniapp.sh
# Builds frontend locally, pushes, then deploys on server

set -e

echo "→ Building React app..."
cd miniapp && npm run build && cd ..

echo "→ Pushing to git..."
git add -A && git commit -m "deploy: miniapp build $(date +%Y-%m-%d)" || true
git push

echo "→ Deploying on server..."
ssh root@144.31.165.104 "
  cd /root/engspeech

  # Pull latest
  git pull

  # Install Python deps if needed
  pip install -q fastapi uvicorn[standard]

  # Copy nginx config
  cp config/nginx-miniapp.conf /etc/nginx/sites-available/engspeech.fun
  ln -sf /etc/nginx/sites-available/engspeech.fun /etc/nginx/sites-enabled/engspeech.fun

  # Copy systemd service
  cp config/engspeech-api.service /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable engspeech-api
  systemctl restart engspeech-api

  # Reload nginx
  nginx -t && systemctl reload nginx

  echo 'Done!'
"
