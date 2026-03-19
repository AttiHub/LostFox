#!/bin/bash
ENDPOINT="http://localhost:5000/health"
SLACK_HOOK="${SLACK_WEBHOOK_URL:-}"
LOGFILE="/opt/meridian/logs/healthcheck.log"

response=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$ENDPOINT")

if [ "$response" != "200" ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') FAIL: health check returned $response" >> "$LOGFILE"
    if [ -n "$SLACK_HOOK" ]; then
        curl -s -X POST "$SLACK_HOOK" \
            -H 'Content-Type: application/json' \
            -d "{\"text\":\"Meridian health check FAILED (HTTP $response)\"}"
    fi
    exit 1
fi

echo "$(date '+%Y-%m-%d %H:%M:%S') OK" >> "$LOGFILE"
