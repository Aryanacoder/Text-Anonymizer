#!/usr/bin/env bash
# Call a running `textanon serve` from the shell.
#   TEXTANON_URL=http://127.0.0.1:8092 TEXTANON_API_TOKEN=change-me examples/curl.sh report.pdf
set -eu
URL=${TEXTANON_URL:-http://127.0.0.1:8092}
AUTH=()
[ -n "${TEXTANON_API_TOKEN:-}" ] && AUTH=(-H "Authorization: Bearer $TEXTANON_API_TOKEN")
FILE=${1:?usage: curl.sh FILE}

curl -s "$URL/api/health"; echo
# masked Markdown, ready for an LLM
curl -s "${AUTH[@]}" -F "file=@$FILE" -F "format=md" "$URL/api/anonymize" -o masked.md
# the masked PDF
curl -s "${AUTH[@]}" -F "file=@$FILE" -F "format=pdf" "$URL/api/anonymize" -o masked.pdf
# JSON: pages, RAG chunks, labels
curl -s "${AUTH[@]}" -F "file=@$FILE" -F "format=json" "$URL/api/anonymize" -o masked.json
# plain text
curl -s "${AUTH[@]}" -H "Content-Type: application/json" \
     -d '{"text": "Dr. John Smith of Example Trading Co., Ltd. called 090-1234-5678"}' "$URL/api/anonymize/text"; echo
ls -l masked.md masked.pdf masked.json
