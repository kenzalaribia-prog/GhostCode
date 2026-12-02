# Tech Stack

## Runtime
- **Python 3.13** (`.venv/Scripts/python.exe`)
- **Virtual environment**: `.venv/` at the project root

## Core dependencies (`requirements.txt`)
| Package | Version | Role |
|---------|---------|------|
| streamlit | 1.67.0 | Web UI framework |
| ruff | (latest) | Linter, invoked as a subprocess (`python -m ruff`) |

## Standard-library modules used
`ast`, `base64`, `html`, `json`, `os`, `random`, `subprocess`, `sys`, `tempfile`, `datetime`, `pathlib`

## Linting / formatting
- **Ruff** is both a dev tool and a runtime dependency — the app calls `python -m ruff check` on user-submitted code.
- Ruff cache lives in `.ruff_cache/`.

## Streamlit configuration
- `.streamlit/config.toml` sets the primary theme color to `#a879ff` (violet).
- Page config is set in `app.py` via `st.set_page_config` (wide layout, ghost icon).

## Common commands

```bash
# Activate virtual environment (PowerShell)
.\.venv\Scripts\Activate.ps1

# Run the app
streamlit run app.py

# Lint the project source
ruff check app.py

# Install dependencies
pip install -r requirements.txt
```

## Notes
- There is no build step, no test suite, and no CI configuration in the repository.
- The app uses `subprocess.run` internally to call Ruff; keep `ruff` installed in the same Python environment that runs the app.
