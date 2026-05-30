#!/bin/bash
# Run from Mac: bash deploy.sh
# Pulls latest code on server and restarts the bot

ssh root@144.31.165.104 "cd /root/engspeech && git pull && systemctl restart engspeak && echo 'Bot restarted'"
