#!/bin/bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
PROJ="$HOME/projects/idea-radar"
cd "$PROJ"
LOG="$PROJ/out/daily.log"
mkdir -p "$PROJ/out"

echo "=== $(date '+%Y-%m-%d %H:%M:%S') START ===" >> "$LOG"
if /usr/bin/python3 "$PROJ/run.py" >> "$LOG" 2>&1; then
  # Publish updated static digest in docs/ to GitHub Pages
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git add docs/index.html docs/digest.json docs/.nojekyll docs/runs/ >> "$LOG" 2>&1 || true
    if ! git diff --cached --quiet; then
      git commit -m "digest: $(date '+%Y-%m-%d')" >> "$LOG" 2>&1
      git push origin main >> "$LOG" 2>&1
      echo "Published to GitHub Pages" >> "$LOG"
    else
      echo "No digest changes to publish" >> "$LOG"
    fi
  fi
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') OK ===" >> "$LOG"
  /usr/bin/osascript -e 'display notification "Свежий Топ-5 опубликован на GitHub Pages" with title "AI Idea Radar"' 2>/dev/null || true
else
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') FAILED ===" >> "$LOG"
  /usr/bin/osascript -e 'display notification "Ошибка прогона — проверьте out/daily.log" with title "AI Idea Radar"' 2>/dev/null || true
  exit 1
fi

tail -n 400 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
