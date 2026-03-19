#!/bin/bash
LOG_DIR="/opt/meridian/logs"
MAX_AGE=30
MAX_SIZE="100M"

find "$LOG_DIR" -name "*.log" -size +${MAX_SIZE} -exec gzip {} \;
find "$LOG_DIR" -name "*.gz" -mtime +${MAX_AGE} -delete

for logfile in "$LOG_DIR"/*.log; do
    if [ -f "$logfile" ]; then
        size=$(stat -f%z "$logfile" 2>/dev/null || stat --format=%s "$logfile" 2>/dev/null)
        if [ "$size" -gt 104857600 ]; then
            mv "$logfile" "${logfile}.1"
            touch "$logfile"
            chmod 644 "$logfile"
        fi
    fi
done
