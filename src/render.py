"""Renders the Hardware Lab Editorial morning digest HTML + JSON snapshot."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI Idea Radar — Утренний дайджест сборок</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Golos+Text:wght@400;500;600&family=IBM+Plex+Sans:wght@600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {
      --bg: #F5F4EE;
      --surface: #FFFFFF;
      --surface-2: #ECEAE1;
      --ink: #15171A;
      --muted: #5E636B;
      --border: #DCD9CE;
      --border-strong: #C8C4B6;
      --accent: #DF4B14;
      --accent-soft: #FCECE5;
      --accent-ink: #8E2C08;
      --ok: #157A4B;
      --ok-soft: #E5F4EC;
      --down: #5E636B;
      --down-soft: #E8E7E1;
      --radius-card: 14px;
      --radius-box: 10px;
      --radius-btn: 8px;
      --radius-pill: 6px;
    }

    html[data-theme="dark"] {
      --bg: #101215;
      --surface: #171A1F;
      --surface-2: #20242B;
      --ink: #EDF0F5;
      --muted: #8F96A3;
      --border: #2B303A;
      --border-strong: #3C4352;
      --accent: #F0642E;
      --accent-soft: #2B1A13;
      --accent-ink: #FF9C75;
      --ok: #2DBE78;
      --ok-soft: #132A1F;
      --down: #8F96A3;
      --down-soft: #22262E;
    }

    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: 'Golos Text', -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 15px;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
    }

    a { color: inherit; text-decoration: none; }

    .mono {
      font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
      font-variant-numeric: tabular-nums;
    }

    .display {
      font-family: 'IBM Plex Sans', 'Golos Text', sans-serif;
      letter-spacing: -0.02em;
    }

    /* Top bar */
    .topbar {
      position: sticky;
      top: 0;
      z-index: 30;
      background: color-mix(in srgb, var(--bg) 92%, transparent);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
    }

    .topbar-inner {
      max-width: 1040px;
      margin: 0 auto;
      padding: 12px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .brand-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: var(--accent);
      flex-shrink: 0;
    }

    .brand-title {
      font-family: 'IBM Plex Sans', sans-serif;
      font-weight: 700;
      font-size: 16px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }

    .brand-sub {
      font-size: 12px;
      color: var(--muted);
      border-left: 1px solid var(--border-strong);
      padding-left: 10px;
    }

    .topbar-controls {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .run-select, .icon-btn {
      height: 36px;
      padding: 0 12px;
      border-radius: var(--radius-btn);
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: border-color 0.15s ease, background 0.15s ease;
    }

    .run-select:hover, .icon-btn:hover {
      border-color: var(--ink);
    }

    .sync-badge {
      font-size: 11px;
      color: var(--muted);
      padding: 4px 8px;
      border-radius: var(--radius-pill);
      background: var(--surface-2);
      border: 1px solid var(--border);
    }

    /* Main container */
    .container {
      max-width: 1040px;
      margin: 0 auto;
      padding: 24px 24px 64px;
    }

    /* Issue header */
    .issue-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      padding-bottom: 18px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 18px;
      flex-wrap: wrap;
    }

    .issue-kicker {
      font-size: 12px;
      color: var(--accent);
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      margin-bottom: 4px;
    }

    .issue-h1 {
      margin: 0;
      font-size: clamp(24px, 3.2vw, 32px);
      line-height: 1.15;
      font-weight: 700;
    }

    .issue-meta-row {
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      font-size: 12px;
      color: var(--muted);
    }

    .meta-stat {
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }

    .meta-stat strong {
      color: var(--ink);
      font-weight: 600;
    }

    /* Filter strip */
    .toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 22px;
      flex-wrap: wrap;
    }

    .filter-group {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      align-items: center;
    }

    .ico {
      width: 15px;
      height: 15px;
      flex-shrink: 0;
      vertical-align: -2px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.85;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    .pill-btn {
      height: 34px;
      padding: 0 12px;
      border-radius: var(--radius-btn);
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.14s ease;
    }

    .pill-btn:hover {
      border-color: var(--border-strong);
      color: var(--ink);
    }

    .pill-btn.active {
      background: var(--ink);
      color: var(--bg);
      border-color: var(--ink);
    }

    .calibration-chip {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 6px 12px;
      border-radius: var(--radius-btn);
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 12px;
      color: var(--muted);
    }

    .calibration-chip .ok-num { color: var(--ok); font-weight: 600; }
    .calibration-chip .down-num { color: var(--muted); font-weight: 600; }

    .export-votes-btn {
      border: none;
      background: transparent;
      color: var(--accent);
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      padding: 0 0 0 6px;
      border-left: 1px solid var(--border);
    }
    .export-votes-btn:hover { text-decoration: underline; }

    /* Cards list */
    .cards {
      display: flex;
      flex-direction: column;
      gap: 20px;
    }

    .idea-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-card);
      overflow: hidden;
      transition: opacity 0.2s ease, border-color 0.2s ease;
    }

    .idea-card.lead {
      border-color: var(--border-strong);
    }

    .idea-card.voted-up {
      border-color: var(--ok);
    }

    .idea-card.voted-down {
      opacity: 0.56;
    }

    .card-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 12px 20px;
      background: var(--surface-2);
      border-bottom: 1px solid var(--border);
      flex-wrap: nowrap;
    }

    .head-left {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      min-width: 0;
    }

    .total-score {
      display: inline-flex;
      align-items: baseline;
      gap: 3px;
      font-size: 14px;
      font-weight: 700;
      color: var(--ink);
      white-space: nowrap;
      flex-shrink: 0;
    }

    .rank-tag {
      font-weight: 700;
      font-size: 13px;
      padding: 2px 8px;
      border-radius: var(--radius-pill);
      background: var(--ink);
      color: var(--bg);
    }

    .idea-card.lead .rank-tag {
      background: var(--accent);
      color: #FFFFFF;
    }

    .source-tag {
      font-size: 12px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: var(--radius-pill);
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
    }

    .orig-metrics {
      font-size: 12px;
      color: var(--muted);
    }

    .total-score span {
      font-size: 11px;
      color: var(--muted);
      font-weight: 400;
    }

    .card-body {
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    /* Upper split */
    .upper-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 18px;
      align-items: start;
    }

    .upper-grid.has-thumb {
      grid-template-columns: minmax(0, 1.45fr) minmax(240px, 0.85fr);
    }

    .card-title {
      margin: 0 0 8px 0;
      font-size: clamp(19px, 2.2vw, 23px);
      line-height: 1.24;
      font-weight: 700;
      color: var(--ink);
    }

    .essence {
      margin: 0 0 10px 0;
      color: var(--ink);
      font-size: 15px;
      max-width: 68ch;
    }

    .viral-line {
      font-size: 13px;
      color: var(--muted);
      margin: 0 0 10px 0;
    }

    .viral-line strong {
      color: var(--ink);
      font-weight: 600;
    }

    .orig-links {
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      font-size: 12.5px;
    }

    .orig-link {
      color: var(--accent);
      font-weight: 500;
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }

    .orig-link:hover { text-decoration: underline; }

    .orig-title-raw {
      color: var(--muted);
      font-size: 12px;
      word-break: break-word;
    }

    .thumb-frame {
      border-radius: var(--radius-box);
      overflow: hidden;
      border: 1px solid var(--border);
      background: var(--surface-2);
      aspect-ratio: 16 / 10;
    }

    .thumb-frame img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }

    /* 4-axis telemetry */
    .axes-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      padding: 12px 14px;
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: var(--radius-box);
    }

    .axis-item {
      display: flex;
      flex-direction: column;
      gap: 5px;
    }

    .axis-top {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 6px;
      font-size: 11.5px;
      color: var(--muted);
    }

    .axis-val {
      font-size: 13px;
      font-weight: 600;
      color: var(--ink);
    }

    .axis-track {
      height: 4px;
      border-radius: 99px;
      background: var(--border);
      overflow: hidden;
    }

    .axis-fill {
      height: 100%;
      border-radius: 99px;
      background: var(--ink);
    }

    .axis-item.primary .axis-fill {
      background: var(--accent);
    }

    /* Remix callout */
    .remix-box {
      padding: 14px 16px;
      background: var(--accent-soft);
      border: 1px solid color-mix(in srgb, var(--accent) 26%, var(--border));
      border-left: 3px solid var(--accent);
      border-radius: var(--radius-box);
    }

    .section-label {
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--muted);
      margin-bottom: 6px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    .remix-box .section-label {
      color: var(--accent-ink);
    }

    .remix-text {
      margin: 0;
      font-size: 14.5px;
      color: var(--ink);
      line-height: 1.5;
    }

    /* Video hook + 3-shot storyboard */
    .video-box {
      border: 1px solid var(--border);
      border-radius: var(--radius-box);
      overflow: hidden;
    }

    .hook-strip {
      padding: 12px 16px;
      background: var(--surface-2);
      border-bottom: 1px solid var(--border);
      display: flex;
      gap: 10px;
      align-items: baseline;
      flex-wrap: wrap;
    }

    .hook-badge {
      font-size: 11px;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: var(--radius-pill);
      background: var(--accent);
      color: #FFFFFF;
      flex-shrink: 0;
    }

    .hook-text {
      font-size: 14px;
      font-weight: 500;
      color: var(--ink);
      flex: 1;
      min-width: 200px;
    }

    .storyboard-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      background: var(--surface);
    }

    .shot-cell {
      padding: 12px 14px;
      border-right: 1px solid var(--border);
    }

    .shot-cell:last-child { border-right: none; }

    .shot-tc {
      font-size: 11px;
      font-weight: 600;
      color: var(--accent);
      margin-bottom: 4px;
    }

    .shot-desc {
      margin: 0;
      font-size: 13px;
      line-height: 1.45;
      color: var(--ink);
    }

    /* BOM & stack */
    .bom-row {
      display: flex;
      align-items: center;
      gap: 7px;
      flex-wrap: wrap;
    }

    .build-time-pill {
      font-size: 12px;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: var(--radius-pill);
      background: var(--ink);
      color: var(--bg);
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }

    .bom-chip {
      font-size: 12px;
      padding: 4px 9px;
      border-radius: var(--radius-pill);
      background: var(--surface-2);
      border: 1px solid var(--border);
      color: var(--ink);
    }

    /* Footer actions */
    .card-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 12px 20px;
      border-top: 1px solid var(--border);
      background: var(--surface);
      flex-wrap: wrap;
    }

    .vote-group {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }

    .vote-btn {
      min-height: 44px;
      padding: 0 15px;
      border-radius: var(--radius-btn);
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      font-family: 'Golos Text', sans-serif;
      font-size: 13.5px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      transition: all 0.14s ease;
    }

    .vote-btn:hover { border-color: var(--ink); }

    .vote-btn.up.active {
      background: var(--ok-soft);
      border-color: var(--ok);
      color: var(--ok);
    }

    .vote-btn.down.active {
      background: var(--down-soft);
      border-color: var(--down);
      color: var(--down);
    }

    .copy-btn {
      min-height: 40px;
      padding: 0 13px;
      border-radius: var(--radius-btn);
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--muted);
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
      transition: color 0.14s ease, border-color 0.14s ease;
    }

    .copy-btn:hover { color: var(--ink); border-color: var(--border-strong); }

    /* Runner-ups */
    .runnerups {
      margin-top: 30px;
      border: 1px solid var(--border);
      border-radius: var(--radius-card);
      background: var(--surface);
      overflow: hidden;
    }

    .runnerups summary {
      padding: 14px 20px;
      cursor: pointer;
      font-weight: 600;
      font-size: 14px;
      background: var(--surface-2);
      list-style: none;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .runnerups summary::-webkit-details-marker { display: none; }

    .ru-list {
      display: flex;
      flex-direction: column;
    }

    .ru-row {
      display: grid;
      grid-template-columns: 42px minmax(0, 1fr) auto auto;
      gap: 12px;
      align-items: center;
      padding: 12px 20px;
      border-top: 1px solid var(--border);
    }

    .ru-row.voted-down { opacity: 0.5; }
    .ru-row.voted-up { background: color-mix(in srgb, var(--ok-soft) 55%, var(--surface)); }

    .ru-rank { font-size: 12px; color: var(--muted); font-weight: 600; }

    .ru-title {
      font-weight: 600;
      font-size: 14px;
      margin-bottom: 2px;
      display: inline-block;
    }

    .ru-title:hover { color: var(--accent); }

    .ru-verdict {
      font-size: 12.5px;
      color: var(--muted);
    }

    .ru-scores {
      font-size: 12px;
      color: var(--muted);
      white-space: nowrap;
    }

    .ru-scores strong { color: var(--ink); }

    .mini-votes {
      display: flex;
      gap: 6px;
    }

    .mini-vote {
      width: 34px;
      height: 34px;
      border-radius: var(--radius-btn);
      border: 1px solid var(--border);
      background: var(--surface);
      cursor: pointer;
      font-size: 14px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }

    .mini-vote.up.active { background: var(--ok-soft); border-color: var(--ok); }
    .mini-vote.down.active { background: var(--down-soft); border-color: var(--down); }

    .empty-state {
      padding: 40px 20px;
      text-align: center;
      color: var(--muted);
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius-card);
    }

    .toast {
      position: fixed;
      bottom: 20px;
      right: 20px;
      background: var(--ink);
      color: var(--bg);
      padding: 10px 14px;
      border-radius: var(--radius-btn);
      font-size: 13px;
      opacity: 0;
      transform: translateY(8px);
      pointer-events: none;
      transition: opacity 0.18s ease, transform 0.18s ease;
      z-index: 50;
    }

    .toast.show { opacity: 1; transform: translateY(0); }

    @media (max-width: 780px) {
      .topbar-inner { padding: 10px 14px; }
      .brand-sub { display: none; }
      .container { padding: 16px 14px 56px; }
      .card-head, .card-body, .card-footer { padding-left: 14px; padding-right: 14px; }
      .upper-grid.has-thumb { grid-template-columns: 1fr; }
      .axes-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .storyboard-grid { grid-template-columns: 1fr; }
      .shot-cell { border-right: none; border-bottom: 1px solid var(--border); }
      .shot-cell:last-child { border-bottom: none; }
      .ru-row { grid-template-columns: 34px minmax(0, 1fr); gap: 8px; padding: 12px 14px; }
      .ru-scores, .mini-votes { grid-column: 2; }
      .vote-group { width: 100%; }
      .vote-btn { flex: 1; justify-content: center; }
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <span class="brand-dot" aria-hidden="true"></span>
        <span class="brand-title">Idea Radar</span>
        <span class="brand-sub">AI + Hardware · 1–2 вечера</span>
      </div>
      <div class="topbar-controls">
        <select id="runSelect" class="run-select" aria-label="Выбор выпуска"></select>
        <span id="syncBadge" class="sync-badge mono">sync...</span>
        <button id="themeBtn" class="icon-btn" type="button" title="Переключить тему">Верстак</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="issue-header">
      <div>
        <div class="issue-kicker mono" id="issueKicker">УТРЕННИЙ ВЫПУСК</div>
        <h1 class="issue-h1 display" id="issueTitle">Топ-5 инженерных идей дня</h1>
      </div>
      <div class="issue-meta-row mono" id="issueMeta"></div>
    </section>

    <section class="toolbar" aria-label="Фильтры">
      <div class="filter-group" id="sourceFilters"></div>
      <div class="filter-group">
        <div class="filter-group" id="voteFilters"></div>
        <div class="calibration-chip mono" id="calibrationChip"></div>
      </div>
    </section>

    <section id="top5Container" class="cards"></section>

    <details id="runnerUpsSection" class="runnerups">
      <summary>
        <span id="ruSummaryTitle">Кандидаты в запасе</span>
        <span class="mono" style="font-size:12px;color:var(--muted);">развернуть ▾</span>
      </summary>
      <div id="ruList" class="ru-list"></div>
    </details>
  </main>

  <div id="toast" class="toast mono" role="status" aria-live="polite"></div>

  <script>
    window.__INITIAL_DIGEST__ = __DIGEST_JSON__;
  </script>
  <script>
    (function () {
      const LS_VOTES_KEY = "idea_radar_votes_v1";
      const LS_THEME_KEY = "idea_radar_theme_v1";
      let digest = window.__INITIAL_DIGEST__;
      let votes = {};
      let serverOnline = false;
      let activeSource = "all";
      let activeVoteFilter = "all";

      const ICO_UP = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg>';
      const ICO_DOWN = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/></svg>';
      const ICO_CLOCK = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';

      function esc(str) {
        return String(str || "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }

      function showToast(msg) {
        const el = document.getElementById("toast");
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(el._t);
        el._t = setTimeout(() => el.classList.remove("show"), 2000);
      }

      function loadLocalVotes() {
        try {
          return JSON.parse(localStorage.getItem(LS_VOTES_KEY) || "{}");
        } catch {
          return {};
        }
      }

      function saveLocalVotes() {
        try {
          localStorage.setItem(LS_VOTES_KEY, JSON.stringify(votes));
        } catch {}
      }

      function initVotesFromDigest() {
        const merged = loadLocalVotes();
        const all = [].concat(digest.top5 || [], digest.runner_ups || []);
        for (const item of all) {
          if (item.vote && item.vote !== 0) {
            merged[item.item_id] = item.vote;
          }
        }
        votes = merged;
      }

      function formatAge(unixTs) {
        const diffH = Math.max(1, Math.round((Date.now() / 1000 - unixTs) / 3600));
        if (diffH < 24) return diffH + " ч назад";
        const d = Math.floor(diffH / 24);
        return d + " дн назад";
      }

      function formatDateRu(runId) {
        const m = String(runId || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
        if (!m) return runId || "";
        const months = ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"];
        return `${parseInt(m[3], 10)} ${months[parseInt(m[2], 10) - 1]} ${m[1]}`;
      }

      function sourceGroup(src) {
        if (src === "reddit") return "Reddit";
        if (src === "hn") return "Show HN";
        if (src === "hackaday") return "Hackaday";
        if (src === "hackster") return "Hackster";
        return src;
      }

      function renderHeader() {
        const run = digest.run || {};
        document.getElementById("issueKicker").textContent = "ВЫПУСК · " + formatDateRu(run.run_id);
        document.getElementById("issueTitle").textContent = `Топ-${(digest.top5 || []).length} идей для сборки на 1–2 вечера`;
        const costStr = run.estimated_cost_usd > 0 ? `$${Number(run.estimated_cost_usd).toFixed(4)}` : "локальный скоринг";
        document.getElementById("issueMeta").innerHTML = `
          <span class="meta-stat">Собрано: <strong>${run.total_collected || 0}</strong></span>
          <span class="meta-stat">В LLM ($0 фильтр): <strong>${run.candidates_count || 0}</strong></span>
          <span class="meta-stat">Модель: <strong>${esc(run.model || "gpt-6-luna")}</strong></span>
          <span class="meta-stat">Цена: <strong>${costStr}</strong></span>
        `;

        const sel = document.getElementById("runSelect");
        const runs = digest.available_runs || [run];
        sel.innerHTML = runs.map(r => `<option value="${esc(r.run_id)}" ${r.run_id === run.run_id ? "selected" : ""}>${esc(r.run_id)}</option>`).join("");
      }

      function renderFilters() {
        const sources = [
          { key: "all", label: "Все источники" },
          { key: "reddit", label: "Reddit" },
          { key: "hn", label: "Show HN" },
          { key: "hackaday", label: "Hackaday" },
          { key: "hackster", label: "Hackster" },
        ];
        document.getElementById("sourceFilters").innerHTML = sources.map(s =>
          `<button class="pill-btn ${activeSource === s.key ? "active" : ""}" data-src="${s.key}" type="button">${s.label}</button>`
        ).join("");

        const vFilters = [
          { key: "all", label: "Все" },
          { key: "up", label: ICO_UP + " В работу" },
          { key: "unrated", label: "Без оценки" },
        ];
        document.getElementById("voteFilters").innerHTML = vFilters.map(f =>
          `<button class="pill-btn ${activeVoteFilter === f.key ? "active" : ""}" data-vf="${f.key}" type="button">${f.label}</button>`
        ).join("");

        const upCnt = Object.values(votes).filter(v => v === 1).length;
        const downCnt = Object.values(votes).filter(v => v === -1).length;
        const expBtn = (!serverOnline && (upCnt + downCnt > 0))
          ? `<button id="exportVotesBtn" class="export-votes-btn" type="button" title="Скачать votes.json для импорта в SQLite">экспорт ↓</button>`
          : "";
        document.getElementById("calibrationChip").innerHTML =
          `Вкус: <span class="ok-num">${ICO_UP} ${upCnt}</span> · <span class="down-num">${ICO_DOWN} ${downCnt}</span>${expBtn}`;
        const eb = document.getElementById("exportVotesBtn");
        if (eb) eb.onclick = exportVotesJson;

        document.querySelectorAll("#sourceFilters .pill-btn").forEach(btn => {
          btn.onclick = () => { activeSource = btn.dataset.src; renderAll(); };
        });
        document.querySelectorAll("#voteFilters .pill-btn").forEach(btn => {
          btn.onclick = () => { activeVoteFilter = btn.dataset.vf; renderAll(); };
        });
      }

      function matchesFilters(item) {
        if (activeSource !== "all" && item.source !== activeSource) return false;
        const v = votes[item.item_id] || 0;
        if (activeVoteFilter === "up" && v !== 1) return false;
        if (activeVoteFilter === "unrated" && v !== 0) return false;
        return true;
      }

      function buildBriefMarkdown(item) {
        const c = item.card || {};
        const shots = (c.storyboard || []).map(s => `- ${s.timecode}: ${s.shot}`).join("\n");
        const bom = (c.bom_stack || []).join(", ");
        return [
          `# ${c.title_ru || item.title}`,
          `Источник: ${item.subsource} — ${item.url}`,
          `Оценка Idea Radar: ${item.total_score}/10 (Хук ${item.visual_hook}, 1-2 вечера ${item.weekend_feasibility}, Свежесть ${item.novelty}, Ремикс ${item.remix_potential})`,
          "",
          `## Суть`,
          c.essence_ru || item.verdict_short || "",
          "",
          `## Мой ремикс`,
          c.remix_idea_ru || "",
          "",
          `## Хук 0–2 сек`,
          c.hook_2sec_ru || "",
          "",
          `## Раскадровка`,
          shots,
          "",
          `## На ${c.build_time || "1–2 вечера"}`,
          bom,
        ].join("\n");
      }

      function axisHtml(label, val, isPrimary) {
        const pct = Math.max(0, Math.min(100, (Number(val) || 0) * 10));
        return `
          <div class="axis-item ${isPrimary ? "primary" : ""}">
            <div class="axis-top">
              <span>${label}</span>
              <span class="axis-val mono">${Number(val).toFixed(1)}</span>
            </div>
            <div class="axis-track"><div class="axis-fill" style="width:${pct}%"></div></div>
          </div>
        `;
      }

      function renderTop5() {
        const container = document.getElementById("top5Container");
        const items = (digest.top5 || []).filter(matchesFilters);
        if (!items.length) {
          container.innerHTML = `<div class="empty-state">По выбранным фильтрам идей нет. Сбросьте фильтр, чтобы увидеть выпуск целиком.</div>`;
          return;
        }

        container.innerHTML = items.map(item => {
          const c = item.card || {};
          const v = votes[item.item_id] || 0;
          const voteCls = v === 1 ? "voted-up" : v === -1 ? "voted-down" : "";
          const leadCls = item.rank === 1 ? "lead" : "";
          const hasThumb = Boolean(item.media_url);
          const metrics = [];
          if (item.source === "hn" || (item.source === "reddit" && item.score > 1)) {
            metrics.push(`${item.score} ↑`);
          }
          if (item.num_comments > 0) metrics.push(`${item.num_comments} комм`);
          metrics.push(formatAge(item.published_at));

          const shots = (c.storyboard || []).slice(0, 3);
          const bom = c.bom_stack || [];
          const hasDiscussion = item.permalink && item.permalink !== item.url;

          return `
            <article class="idea-card ${leadCls} ${voteCls}" data-id="${esc(item.item_id)}">
              <div class="card-head">
                <div class="head-left">
                  <span class="rank-tag mono">#0${item.rank}</span>
                  <span class="source-tag mono">${esc(item.subsource)}</span>
                  <span class="orig-metrics mono">${esc(metrics.join(" · "))}</span>
                </div>
                <div class="total-score mono">${Number(item.total_score).toFixed(1)}<span>/ 10</span></div>
              </div>

              <div class="card-body">
                <div class="upper-grid ${hasThumb ? "has-thumb" : ""}">
                  <div>
                    <h2 class="card-title display">${esc(c.title_ru || item.title)}</h2>
                    <p class="essence">${esc(c.essence_ru || item.verdict_short || "")}</p>
                    ${c.why_viral_ru ? `<p class="viral-line"><strong>Почему цепляет:</strong> ${esc(c.why_viral_ru)}</p>` : ""}
                    <div class="orig-links">
                      <a class="orig-link" href="${esc(item.url)}" target="_blank" rel="noopener noreferrer">Оригинал ↗</a>
                      ${hasDiscussion ? `<a class="orig-link" href="${esc(item.permalink)}" target="_blank" rel="noopener noreferrer">Обсуждение ↗</a>` : ""}
                      <span class="orig-title-raw">${esc(item.title)}</span>
                    </div>
                  </div>
                  ${hasThumb ? `
                    <div class="thumb-frame">
                      <img src="${esc(item.media_url)}" alt="${esc(c.title_ru || item.title)}" loading="lazy" referrerpolicy="no-referrer"
                           onerror="this.closest('.thumb-frame').remove(); this.closest('.upper-grid')?.classList.remove('has-thumb');" />
                    </div>
                  ` : ""}
                </div>

                <div class="axes-grid">
                  ${axisHtml("Хук 0–2с", item.visual_hook, true)}
                  ${axisHtml("1–2 вечера", item.weekend_feasibility, false)}
                  ${axisHtml("Свежесть", item.novelty, false)}
                  ${axisHtml("Ремикс", item.remix_potential, false)}
                </div>

                ${c.remix_idea_ru ? `
                  <div class="remix-box">
                    <div class="section-label mono"><span>Идея твоего ремикса</span><span>под твой верстак</span></div>
                    <p class="remix-text">${esc(c.remix_idea_ru)}</p>
                  </div>
                ` : ""}

                ${(c.hook_2sec_ru || shots.length) ? `
                  <div class="video-box">
                    <div class="hook-strip">
                      <span class="hook-badge mono">ХУК 0–2 С</span>
                      <span class="hook-text">${esc(c.hook_2sec_ru || "")}</span>
                    </div>
                    ${shots.length ? `
                      <div class="storyboard-grid">
                        ${shots.map((s, idx) => `
                          <div class="shot-cell">
                            <div class="shot-tc mono">Кадр ${idx + 1} · ${esc(s.timecode)}</div>
                            <p class="shot-desc">${esc(s.shot)}</p>
                          </div>
                        `).join("")}
                      </div>
                    ` : ""}
                  </div>
                ` : ""}

                <div class="bom-row mono">
                  ${c.build_time ? `<span class="build-time-pill">${ICO_CLOCK} ${esc(c.build_time)}</span>` : ""}
                  ${bom.map(b => `<span class="bom-chip">${esc(b)}</span>`).join("")}
                </div>
              </div>

              <div class="card-footer">
                <div class="vote-group">
                  <button class="vote-btn up ${v === 1 ? "active" : ""}" data-vote="1" data-id="${esc(item.item_id)}" type="button">${ICO_UP} В работу</button>
                  <button class="vote-btn down ${v === -1 ? "active" : ""}" data-vote="-1" data-id="${esc(item.item_id)}" type="button">${ICO_DOWN} Мимо</button>
                </div>
                <button class="copy-btn mono" data-copy="${esc(item.item_id)}" type="button">Скопировать бриф</button>
              </div>
            </article>
          `;
        }).join("");

        container.querySelectorAll(".vote-btn").forEach(btn => {
          btn.onclick = () => handleVote(btn.dataset.id, parseInt(btn.dataset.vote, 10));
        });
        container.querySelectorAll(".copy-btn").forEach(btn => {
          btn.onclick = () => {
            const it = (digest.top5 || []).find(x => x.item_id === btn.dataset.copy);
            if (!it) return;
            navigator.clipboard?.writeText(buildBriefMarkdown(it))
              .then(() => showToast("Бриф скопирован в буфер"))
              .catch(() => showToast("Не удалось скопировать"));
          };
        });
      }

      function renderRunnerUps() {
        const sec = document.getElementById("runnerUpsSection");
        const rus = (digest.runner_ups || []).filter(matchesFilters);
        document.getElementById("ruSummaryTitle").textContent = `Кандидаты в запасе (${rus.length})`;
        if (!rus.length) {
          sec.style.display = "none";
          return;
        }
        sec.style.display = "block";
        const list = document.getElementById("ruList");
        list.innerHTML = rus.map(item => {
          const v = votes[item.item_id] || 0;
          const cls = v === 1 ? "voted-up" : v === -1 ? "voted-down" : "";
          return `
            <div class="ru-row ${cls}">
              <div class="ru-rank mono">#${String(item.rank).padStart(2, "0")}</div>
              <div>
                <a class="ru-title" href="${esc(item.url)}" target="_blank" rel="noopener noreferrer">${esc(item.title)} ↗</a>
                <div class="ru-verdict"><span class="mono">[${esc(item.subsource)}]</span> ${esc(item.verdict_short || "")}</div>
              </div>
              <div class="ru-scores mono">
                <strong>${Number(item.total_score).toFixed(1)}</strong> · Х:${item.visual_hook} В:${item.weekend_feasibility} С:${item.novelty} Р:${item.remix_potential}
              </div>
              <div class="mini-votes">
                <button class="mini-vote up ${v === 1 ? "active" : ""}" data-id="${esc(item.item_id)}" data-vote="1" title="В работу" type="button">${ICO_UP}</button>
                <button class="mini-vote down ${v === -1 ? "active" : ""}" data-id="${esc(item.item_id)}" data-vote="-1" title="Мимо" type="button">${ICO_DOWN}</button>
              </div>
            </div>
          `;
        }).join("");

        list.querySelectorAll(".mini-vote").forEach(btn => {
          btn.onclick = () => handleVote(btn.dataset.id, parseInt(btn.dataset.vote, 10));
        });
      }

      async function handleVote(itemId, desiredVote) {
        const current = votes[itemId] || 0;
        const nextVote = current === desiredVote ? 0 : desiredVote;
        if (nextVote === 0) delete votes[itemId];
        else votes[itemId] = nextVote;
        saveLocalVotes();
        renderAll();

        if (serverOnline) {
          try {
            const resp = await fetch("/api/vote", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ item_id: itemId, vote: nextVote }),
            });
            if (resp.ok) {
              showToast(nextVote === 1 ? "Сохранено в SQLite · В работу" : nextVote === -1 ? "Сохранено в SQLite · Мимо" : "Оценка снята");
              return;
            }
          } catch {}
        }
        showToast(nextVote === 1 ? "Сохранено локально · В работу" : nextVote === -1 ? "Сохранено локально · Мимо" : "Оценка снята");
      }

      function renderAll() {
        renderHeader();
        renderFilters();
        renderTop5();
        renderRunnerUps();
      }

      function exportVotesJson() {
        const blob = new Blob([JSON.stringify({ votes }, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "idea-radar-votes.json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        showToast("Сохранено в idea-radar-votes.json");
      }

      async function syncWithServer() {
        const badge = document.getElementById("syncBadge");
        try {
          const resp = await fetch("/api/votes", { cache: "no-store" });
          if (!resp.ok) throw new Error("no api");
          const data = await resp.json();
          serverOnline = true;
          for (const [iid, info] of Object.entries(data.votes || {})) {
            if (info && info.vote) votes[iid] = info.vote;
          }
          saveLocalVotes();
          badge.textContent = "SQLite live";
          badge.style.color = "var(--ok)";
          renderAll();
        } catch {
          serverOnline = false;
          badge.textContent = "Pages";
          renderAll();
        }
      }

      async function switchRun(runId) {
        const url = serverOnline
          ? ("/api/digest?run_id=" + encodeURIComponent(runId))
          : ("./runs/" + encodeURIComponent(runId) + ".json");
        try {
          const resp = await fetch(url, { cache: "no-store" });
          if (!resp.ok) return;
          digest = await resp.json();
          initVotesFromDigest();
          renderAll();
        } catch {}
      }

      function initTheme() {
        const saved = localStorage.getItem(LS_THEME_KEY) || "light";
        document.documentElement.setAttribute("data-theme", saved);
        const btn = document.getElementById("themeBtn");
        btn.textContent = saved === "dark" ? "День" : "Верстак";
        btn.onclick = () => {
          const cur = document.documentElement.getAttribute("data-theme");
          const nxt = cur === "dark" ? "light" : "dark";
          document.documentElement.setAttribute("data-theme", nxt);
          localStorage.setItem(LS_THEME_KEY, nxt);
          btn.textContent = nxt === "dark" ? "День" : "Верстак";
        };
      }

      document.getElementById("runSelect").addEventListener("change", (e) => switchRun(e.target.value));
      initTheme();
      initVotesFromDigest();
      renderAll();
      syncWithServer();
    })();
  </script>
</body>
</html>
"""


def render_digest_html(digest: Dict[str, Any]) -> str:
    payload = json.dumps(digest, ensure_ascii=False).replace("</", "<\\/")
    return HTML_TEMPLATE.replace("__DIGEST_JSON__", payload)


def write_digest_files(
    digest: Dict[str, Any],
    out_dir: Path,
    site_dir: Path,
    all_run_digests: Dict[str, Dict[str, Any]] | None = None,
) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    site_dir.mkdir(parents=True, exist_ok=True)
    runs_dir = site_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    html_str = render_digest_html(digest)
    json_str = json.dumps(digest, ensure_ascii=False, indent=2)

    out_html = out_dir / "index.html"
    out_json = out_dir / "digest_latest.json"
    site_html = site_dir / "index.html"
    site_json = site_dir / "digest.json"
    nojekyll = site_dir / ".nojekyll"

    out_html.write_text(html_str, encoding="utf-8")
    out_json.write_text(json_str, encoding="utf-8")
    site_html.write_text(html_str, encoding="utf-8")
    site_json.write_text(json_str, encoding="utf-8")
    if not nojekyll.exists():
        nojekyll.write_text("", encoding="utf-8")

    # Export per-run JSON snapshots so date switcher works on static GitHub Pages
    to_export = all_run_digests or {}
    cur_id = (digest.get("run") or {}).get("run_id")
    if cur_id:
        to_export = dict(to_export)
        to_export[cur_id] = digest
    for rid, rdig in to_export.items():
        (runs_dir / f"{rid}.json").write_text(
            json.dumps(rdig, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return {
        "out_html": out_html,
        "out_json": out_json,
        "site_html": site_html,
        "site_json": site_json,
    }
