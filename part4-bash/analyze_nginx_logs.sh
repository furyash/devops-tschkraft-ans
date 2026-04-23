#!/bin/bash

# ==============================================================================
# analyze_nginx_logs.sh
# Purpose: Parses Nginx access logs to extract metrics, top IPs, and error rates.
# Usage: ./analyze_nginx_logs.sh <path_to_log_file>
# ==============================================================================

# Ensure strict error handling
set -euo pipefail

# 1. Input Validation
if [[ $# -ne 1 ]]; then
    echo "Usage: $0 <path_to_log_file>" >&2
    exit 1
fi

LOG_FILE="$1"

if [[ ! -f "$LOG_FILE" ]]; then
    echo "Error: File '$LOG_FILE' not found or is not a regular file." >&2
    exit 1
fi

if [[ ! -r "$LOG_FILE" ]]; then
    echo "Error: File '$LOG_FILE' is not readable. Check permissions." >&2
    exit 1
fi

# 2. Extract Data using awk in a single pass for efficiency
# We will create temporary files to hold processed data for sorting and reporting
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

# Extract columns assuming standard combined log format:
# IP [date] "Method Endpoint Protocol" Status Bytes ...
awk '{
    # Basic validation: ensure we have at least 9 fields
    if (NF >= 9) {
        ip = $1
        status = $9
        
        # Endpoint is typically field 7. Strip query params if needed, but we keep it simple here.
        endpoint = $7
        
        print ip > "'"$TMP_DIR"'/ips.txt"
        print status > "'"$TMP_DIR"'/statuses.txt"
        print endpoint > "'"$TMP_DIR"'/endpoints.txt"
    }
}' "$LOG_FILE"

# Handle case where file was empty or unparseable
if [[ ! -f "$TMP_DIR/ips.txt" ]]; then
    echo "Error: No valid log entries found in '$LOG_FILE'." >&2
    exit 1
fi

# 3. Calculate Global Metrics
TOTAL_REQUESTS=$(wc -l < "$TMP_DIR/ips.txt" | tr -d ' ')
UNIQUE_IPS=$(sort -u "$TMP_DIR/ips.txt" | wc -l | tr -d ' ')

if [[ "$TOTAL_REQUESTS" -eq 0 ]]; then
    echo "No requests found."
    exit 0
fi

# Calculate Errors (using awk for precision math instead of bc, to avoid dependencies)
ERR_4XX=$(awk '$1 ~ /^4/ {count++} END {print count+0}' "$TMP_DIR/statuses.txt")
ERR_5XX=$(awk '$1 ~ /^5/ {count++} END {print count+0}' "$TMP_DIR/statuses.txt")

PCT_4XX=$(awk -v err="$ERR_4XX" -v tot="$TOTAL_REQUESTS" 'BEGIN { printf "%.2f", (err/tot)*100 }')
PCT_5XX=$(awk -v err="$ERR_5XX" -v tot="$TOTAL_REQUESTS" 'BEGIN { printf "%.2f", (err/tot)*100 }')

# 4. Generate Report
echo "=== Nginx Log Analysis Report ==="
echo "Total Requests: $TOTAL_REQUESTS"
echo "Unique IPs: $UNIQUE_IPS"
echo "4xx Errors: $ERR_4XX (${PCT_4XX}%)"
echo "5xx Errors: $ERR_5XX (${PCT_5XX}%)"
echo ""

echo "Top 10 IPs:"
# sort | uniq -c gives count followed by IP, sort -nr sorts numerically descending
sort "$TMP_DIR/ips.txt" | uniq -c | sort -nr | head -n 10 | awk '{ printf "  %2d. %-15s %5s requests\n", NR, $2, $1 }'
echo ""

echo "Top 10 Endpoints:"
sort "$TMP_DIR/endpoints.txt" | uniq -c | sort -nr | head -n 10 | awk '{ printf "  %2d. %-25s %5s requests\n", NR, $2, $1 }'
