# AI Idea Radar

Автоматический утренний радар свежих инженерных **AI + Hardware / Edge / Mobile** идей для прототипов на **1–2 вечера** и коротких роликов (Reels / TikTok / Threads) с вау-хуком в первые 2 секунды.

- **Живой дайджест (GitHub Pages):** https://s1mplesanya.github.io/idea-radar/
- **Zero-dependency Python** (чистый stdlib, работает на macOS Python 3.9+ и Linux Python 3.12).
- **Zero servers:** никаких фоновых веб-серверов — Mac просыпается в 08:30 на ~40 секунд, обновляет `docs/index.html` и пушит на GitHub Pages.

## Пайплайн (`$0 предфильтр → gpt-6-luna Structured Output → GitHub Pages`)

1. **Сбор (`src/collectors.py`)**:
   - **Reddit** (`r/esp32`, `r/arduino`, `r/DIYelectronics`, `r/hardware`, `r/SideProject`, `r/LocalLLaMA`, `r/InternetIsBeautiful`) — через открытый API **Arctic Shift** (плюс задел под `REDDIT_CLIENT_ID/SECRET`).
   - **Hacker News (`Show HN`)** — официальный Algolia HN API с порогом по `points`.
   - **Hackaday** — RSS (`/blog/feed/`, 2 страницы).
   - **Hackster.io** — публичный Atom (`/projects.atom` с обложками проектов).
2. **$0-предфильтр (`src/prefilter.py`)**:
   - Дедупликация в локальном `data/radar.db` (SQLite, не коммитится в git), отсев вопросов/help/шума/SaaS, буст за медиа и вовлечение, квоты по площадкам → **Топ-36 кандидатов**.
3. **LLM-скоринг (`src/scorer.py`)**:
   - Модель: **`gpt-6-luna`** (`$0.10 / 1M in`, `$0.50 / 1M out` → **~$0.003 за выпуск / ~$0.09 в месяц**), OpenAI Responses API со строгим `json_schema` (`strict: true`), порогом `weekend_feasibility >= 5.0` для Топ-5 и предохранителем бюджета `$0.05`.
4. **Публикация (`src/render.py` → `docs/`)**:
   - Генерирует `docs/index.html` и архив `docs/runs/<дата>.json` (переключатель выпусков работает прямо на статике GitHub Pages).
   - Кнопки **«В работу / Мимо»** сохраняются в браузере; при желании оценки выгружаются кнопкой **«экспорт ↓»** и загружаются в локальный SQLite для калибровки вкуса: `python3 run.py import-votes ~/Downloads/idea-radar-votes.json`.

## Команды

```bash
# Настройка ключа (хранится только локально, в .gitignore)
cp .env.example .env

# Ручной прогон + автопубликация на GitHub Pages
~/projects/idea-radar/scripts/daily_run.sh

# Только локальный прогон без git push
python3 run.py

# Импортировать оценки с телефона/браузера в SQLite для калибровки вкуса
python3 run.py import-votes ~/Downloads/idea-radar-votes.json

# Логи утренних автозапусков (launchd 08:30)
tail -n 30 out/daily.log
```
