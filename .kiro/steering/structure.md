# Project Structure

```
GhostCode/
├── app.py                  # Entire application — UI, analysis engines, helpers
├── requirements.txt        # Runtime dependencies (streamlit, ruff)
├── assets/
│   └── hero-bg.webp        # Optional hero background image (≤ 800 KB)
├── .streamlit/
│   └── config.toml         # Streamlit theme (primaryColor = #a879ff)
├── .kiro/
│   └── steering/           # Kiro steering documents
├── .ruff_cache/            # Ruff lint cache (auto-generated, committed in repo)
├── .venv/                  # Python virtual environment (not committed)
├── .gitignore
└── LICENSE
```

## `app.py` internal layout (top-to-bottom)

| Section | What it contains |
|---------|-----------------|
| Imports & page config | Standard-library imports, `st.set_page_config` |
| Constants | `HERO_IMAGE_MAX_BYTES`, format tuples, spinner messages |
| Hero image loading | `cached_hero_data_uri`, `load_hero_background` — caches base64 data URI |
| CSS injection | Large `st.markdown` block with all custom styles |
| `finding()` helper | Factory function that returns a finding dict |
| `GhostCodeVisitor` (AST engine) | `ast.NodeVisitor` subclass; detects eval/exec, shell=True, bare except, mutable defaults |
| `analyze_with_ast()` | Parses code, runs visitor, adds unreachable-code heuristic |
| `analyze_with_ruff()` | Writes code to a temp file, calls `python -m ruff check --output-format json`, parses JSON |
| `analyze_code()` | Combines both engines, deduplicates by (line, message), sorts results |
| UI helpers | `ghost_identity()`, `code_viewer_html()`, `report_text()` |
| Streamlit UI | Header, sample selector, editor, scan/clear buttons, results display, footer |

## Conventions

- **Single-file**: all logic lives in `app.py`. Do not split into modules unless the file grows significantly.
- **Finding dict schema**: `{line, type, severity, engine, message, explanation, fix}`. All findings must use this shape.
- **Severity values**: `"Critical"`, `"High"`, `"Medium"` only — these map directly to CSS class names.
- **Engine values**: `"GhostCode AST"`, `"Python Parser"`, `"Ruff"` — used for UI filters.
- **HTML rendering**: all custom UI components are rendered via `st.markdown(..., unsafe_allow_html=True)`. Always escape user-derived content with `html.escape()` before inserting into HTML strings.
- **No code execution**: never add any path that runs user-submitted code, even in a sandbox.
- **Assets**: place static assets in `assets/`. The hero image must be ≤ 800 KB and in one of: `.webp`, `.jpg`, `.jpeg`, `.png`.
