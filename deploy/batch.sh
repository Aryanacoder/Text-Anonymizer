#!/usr/bin/env bash
# Mask a whole folder tree in the background; safe to stop and start again (it resumes).
#
#   deploy/batch.sh "<source folder>" "<output folder>" [name]
#   tail -f <app>/batch/<name>.log            progress, files/h, ETA
#   JOBS=8 FORMATS=pdf,md,json deploy/batch.sh ...
#   RETRY=1 deploy/batch.sh ...                 run again: also retry the files that failed
#
# Output mirrors the source folders; file names are masked. What was done is listed in
# <app>/batch/<name>.jsonl -- it contains the ORIGINAL paths, so it stays here and is never
# copied with the masked files.
set -eu
SRC=$1; OUT=$2; NAME=${3:-batch}
. "$(dirname "$0")/env.sh"
mkdir -p "$APP/batch"
export TEXTANON_LLM_WORKERS=${TEXTANON_LLM_WORKERS:-3}      # model calls per file
export TEXTANON_LLM_WINDOW=${TEXTANON_LLM_WINDOW:-3000}     # characters per call
export TEXTANON_OCR_THREADS=${TEXTANON_OCR_THREADS:-$(( $(nproc) / ${JOBS:-8} > 0 ? $(nproc) / ${JOBS:-8} : 1 ))}   # CPU threads per OCR: cores / files in parallel
export TEXTANON_LLM_CACHE=${TEXTANON_LLM_CACHE:-$APP/batch/llm-lines.sqlite}
export PYTHONWARNINGS=ignore
cd "$APP"
nohup "$PY" -m textanon.cli mask "$SRC" -o "$OUT" -j "${JOBS:-8}" --format "${FORMATS:-pdf,md}" \
  --manifest "$APP/batch/$NAME.jsonl" ${RETRY:+--retry-errors} >> "$APP/batch/$NAME.log" 2>&1 &
echo "started (pid $!): log $APP/batch/$NAME.log"
