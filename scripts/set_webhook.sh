#!/usr/bin/env bash
set -euo pipefail

curl "https://api.telegram.org/bot${API_KEY}/setWebhook?url=${WORKER_URL}/${BOT_NAME}"