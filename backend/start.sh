#!/bin/sh
# Start the app on MyDevil behind the proxy site alebibka.pl -> 127.0.0.1:12001.
# Run from anywhere: nohup ~/domains/alebibka.pl/app/start.sh > ~/domains/alebibka.pl/logs/start.log 2>&1 &
set -e
cd "$(dirname "$0")"
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 12001
