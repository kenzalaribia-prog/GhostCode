# GhostCode — Product Summary

GhostCode is a Halloween-themed Python static analysis web app. Users paste Python source code into a browser editor; the app analyzes it without executing it and reports code quality and security findings.

## What it does

- Runs two analysis engines in sequence: a custom AST visitor (`GhostCodeVisitor`) and Ruff (via subprocess).
- Reports findings with severity levels: Critical, High, Medium.
- Categorizes findings with ghost-themed names (e.g. "The Phantom Variable", "The Mutable Mummy").
- Shows a "haunting level" summary (Clean / Lightly haunted / Haunted / Cursed) based on finding counts.
- Optionally triggers a CSS jump-scare animation when findings are detected.
- Lets users download a plain-text investigation report.

## Key constraints

- Submitted code is **never executed** — analysis is purely static (AST parse + Ruff lint).
- Single-file application (`app.py`); no backend service, no database, no authentication.
- All UI styling is injected via `st.markdown(..., unsafe_allow_html=True)` with inline CSS.
