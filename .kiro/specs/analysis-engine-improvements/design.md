# Design Document

## Overview

This design covers five targeted improvements to the GhostCode analysis engine (`app.py`). Every change is confined to that single file. No UI structure, CSS, hero section, or jump-scare animation is modified.

The five improvements are:

1. **Deduplication** — Filter `E722` and `B006` out of Ruff output so bare-except and mutable-default issues appear exactly once, attributed to the AST engine.
2. **Graceful Ruff degradation** — Catch Ruff subprocess failures in `analyze_code()` and fall back to AST-only results with a visible warning and a dynamic scanner status panel.
3. **CLI hardening** — Add `--isolated` and `--no-cache` to the Ruff subprocess call to prevent ambient config and cache interference.
4. **Complete `GHOST_IDENTITIES`** — Ensure all nine Ruff rule codes map to a ghost name and emoji so no finding card falls back to `"🦇"`.
5. **Unseeded Randomness AST rule** — Flag `train_test_split` calls that omit `random_state`, surfacing a reproducibility risk for data-science code.

---

## Architecture

GhostCode is a single-file Streamlit application. The analysis pipeline is entirely in-process:

```mermaid
flowchart TD
    A[User submits code] --> B[analyze_code]
    B --> C[analyze_with_ast]
    C --> D[GhostCodeVisitor]
    B --> E[analyze_with_ruff\ntry/except wrapper]
    E -->|success| F[Ruff subprocess\n--isolated --no-cache]
    E -->|failure| G[Set session_state\nghoscode_ruff_available=False\nst.warning]
    D --> H[deduplicate + sort]
    F --> H
    H --> I[Results displayed in UI]
```

All changes are purely additive or narrowly surgical: no new modules, no new files, no new external dependencies.

---

## Components and Interfaces

### `analyze_with_ruff(code: str) -> list[dict]`

**Current**: runs `python -m ruff check --output-format json --select E4,E7,E9,F,B`.

**Changes**:
- Add `--isolated` before `--no-cache`, then `--output-format json`, then `--select E4,E7,E9,F,B` — preserving the existing select set.
- After parsing the JSON response, filter the returned list to drop any finding whose `code` field is `"E722"` or `"B006"` before returning.

The function signature and return type are unchanged. The existing `FileNotFoundError` re-raise at the bottom of the function is **not** changed — the try/except wrapper moves up to `analyze_code()`.

```python
# Deduplication filter added at the end of the success path:
RUFF_AST_OVERLAP = {"E722", "B006"}
results = [f for f in results if item.get("code") not in RUFF_AST_OVERLAP]
```

> **Note**: the filter applies to the raw Ruff JSON items (which have a `"code"` field), not to the already-constructed `finding()` dicts. The correct check is on `item.get("code")` inside the list-comprehension that builds results, before `finding()` is called.

### `analyze_code(code: str) -> list[dict]`

**Current**: calls `analyze_with_ruff(code)` without any exception handling (exceptions propagate to the UI `st.error`).

**Changes**: wrap the `analyze_with_ruff` call in a try/except that catches `FileNotFoundError`, `PermissionError`, `OSError`, and `RuntimeError`. On failure:

1. Store `st.session_state["ghostcode_ruff_available"] = False`.
2. Call `st.warning(...)` with a message containing both `"Ruff"` and `"AST results only"`.
3. Return `ast_results` only (already collected before the Ruff call).

On success:
1. Store `st.session_state["ghostcode_ruff_available"] = True`.
2. Continue combining and deduplicating as before.

The deduplication and sort logic is unchanged.

### Scanner Status Panel (HTML in the Streamlit UI)

**Current**: the HTML block hard-codes `● READY` for the Ruff lint engine row.

**Change**: during the session state initialisation block (where `ghostcode_editor`, `ghostcode_findings`, etc. are initialised), add:

```python
if "ghostcode_ruff_available" not in st.session_state:
    st.session_state["ghostcode_ruff_available"] = None
```

The Scanner Status Panel must handle three states:

| `ghostcode_ruff_available` value | Displayed text | CSS class |
|---|---|---|
| `None` (not yet scanned) | `● CHECKING` | `ready` |
| `True` (Ruff succeeded on last scan) | `● READY` | `ready` |
| `False` (Ruff failed on last scan) | `● UNAVAILABLE` | `unavailable` |

Before rendering the scanner block, resolve the status text and CSS class:

```python
ruff_avail = st.session_state.get("ghostcode_ruff_available", None)
if ruff_avail is None:
    ruff_status_text = "CHECKING"
    ruff_status_class = "ready"
elif ruff_avail:
    ruff_status_text = "READY"
    ruff_status_class = "ready"
else:
    ruff_status_text = "UNAVAILABLE"
    ruff_status_class = "unavailable"
```

Add a minimal CSS rule for `.unavailable` so the UNAVAILABLE state is visually distinct from READY. This is the only CSS addition permitted — it does not touch the hero, jump-scare, or any layout:

```css
.unavailable { color: var(--orange); font: 10px 'DM Mono', monospace; }
```

### `GhostCodeVisitor.visit_Call`

**Current**: checks for `eval`/`exec` and `subprocess.run(..., shell=True)`.

**Change**: add a third branch after the existing checks (or as a separate `elif`). When:

- `node.func` is an `ast.Name` and `node.func.id in self._train_test_split_aliases`, **and**
- no keyword argument has `arg == "random_state"`, **and**
- no keyword argument has `arg is None` (double-star splat),

emit a `finding(...)` with:

| Field | Value |
|---|---|
| `type` | `"Unseeded Randomness"` |
| `severity` | `"Medium"` |
| `engine` | `"GhostCode AST"` |
| `line` | `node.lineno` |
| `message` | `"train_test_split() called without random_state."` |
| `explanation` | `"Omitting random_state means the train/test split differs between runs. Results become non-reproducible and experiments cannot be reliably compared."` |
| `fix` | `"Pass an explicit integer seed: random_state=42 (or any fixed integer). This ensures the same split is produced every time the code runs."` |

The check must call `self.generic_visit(node)` after the custom logic so nested calls are still walked.

#### Alias Detection: Approach and Limitations

To detect aliased imports of `train_test_split`, `GhostCodeVisitor` maintains an instance variable:

```python
self._train_test_split_aliases: set[str] = {"train_test_split"}
```

A new `visit_ImportFrom` override populates this set when it encounters a `from ... import train_test_split as <alias>` statement. When `alias.asname` is not `None`, the alias string is added to the set. When `alias.asname` is `None`, `"train_test_split"` is already present by default.

The `visit_Call` check then becomes:

```python
node.func.id in self._train_test_split_aliases
```

**Known limitations** (deliberate scope decisions, not defects):

1. **Attribute calls are not detected**: `sklearn.model_selection.train_test_split(X, y)` (fully-qualified, no import) will not be flagged. Attribute-call tracking requires resolving module paths and is out of scope.
2. **Dynamic aliases are not detected**: assignments like `split = train_test_split` or aliases resolved at runtime are not tracked.
3. **Cross-file aliases are not detected**: the visitor only sees the AST of the submitted snippet. If `train_test_split` is re-exported from another module in the user's project, those calls will not be flagged.
4. **False-positive suppression is preserved**: the `random_state` keyword check and `**kwargs` check continue to work correctly for aliased calls, since those checks operate on the keyword list of the call node, not on the function name.

### `GHOST_IDENTITIES` dict

**Current state** (from `app.py`):

| Code | Present? |
|---|---|
| `F821` | ✅ `("The Phantom Variable", "👻")` |
| `F841` | ✅ `("The Forgotten Variable", "🫥")` |
| `F401` | ✅ `("The Unused Import Specter", "📜")` |
| `E722` | ✅ `("The Exception Wraith", "🕷️")` |
| `E701` | ✅ `("The One-Line Poltergeist", "⚡")` |
| `E702` | ✅ `("The Semicolon Specter", "👻")` |
| `E711` | ✅ `("The None Seer", "🔮")` |
| `F541` | ✅ `("The Hollow F-String", "🕯️")` |
| `B006` | ✅ `("The Mutable Mummy", "🧟")` |

All nine entries already exist. The requirement is already met by the current code. No additions are needed; the design simply confirms completeness and specifies a test to enforce it.

### `ICONS` dict

**Change**: add one entry:

```python
"Unseeded Randomness": "🎲",
```

The dice emoji fits the randomness theme and is distinct from the existing icons.

---

## Data Models

No new data structures are introduced. All findings continue to use the existing `finding()` factory:

```python
{
    "line": int,        # 1-based line number
    "type": str,        # human-readable rule name
    "severity": str,    # "Critical" | "High" | "Medium"
    "engine": str,      # "GhostCode AST" | "Python Parser" | "Ruff"
    "message": str,     # one-line description
    "explanation": str, # why it matters
    "fix": str,         # suggested remediation
}
```

**Session state additions**:

| Key | Type | Default | Description |
|---|---|---|---|
| `ghostcode_ruff_available` | `bool \| None` | `None` (explicitly initialised before first scan) | Set to `None` on app start; set to `True` or `False` by `analyze_code()` after each scan. `None` means no scan has yet been attempted; the Scanner Status Panel shows `● CHECKING` in this state. |

The key is read exclusively by the Scanner Status Panel rendering code and by tests. It is never written outside `analyze_code()` (after the first scan).

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Deduplication — bare except appears exactly once

*For any* Python source that contains exactly N bare-except blocks, `analyze_code()` SHALL return exactly N findings of type `"Bare Except"` with engine `"GhostCode AST"` and zero findings with type `"Ruff: E722"`.

**Validates: Requirements 1.1, 1.3**

---

### Property 2: Deduplication — mutable default appears exactly once

*For any* Python source that contains exactly N functions with mutable default arguments, `analyze_code()` SHALL return exactly N findings of type `"Mutable Default Argument"` with engine `"GhostCode AST"` and zero findings with type `"Ruff: B006"`.

**Validates: Requirements 1.2, 1.4**

---

### Property 3: Unseeded Randomness — flag when random_state is absent

*For any* Python source containing a `train_test_split(...)` call with no `random_state` keyword and no `**kwargs`, `analyze_code()` SHALL include at least one finding of type `"Unseeded Randomness"` with severity `"Medium"` and engine `"GhostCode AST"` at the correct line number.

**Validates: Requirements 5.1**

---

### Property 4: Unseeded Randomness — suppress when random_state is present

*For any* Python source containing a `train_test_split(...)` call that includes `random_state=<value>` for any value (integer, `None`, or variable reference as a keyword), `analyze_code()` SHALL return zero findings of type `"Unseeded Randomness"`.

**Validates: Requirements 5.2**

---

### Property 5: Unseeded Randomness — suppress when **kwargs is present

*For any* Python source containing a `train_test_split(...)` call that includes a double-star splat argument (`**anything`), `analyze_code()` SHALL return zero findings of type `"Unseeded Randomness"`.

**Validates: Requirements 5.3**

---

### Property 6: ghost_identity never falls back for the nine known Ruff codes

*For any* finding dict constructed with engine `"Ruff"` and type `"Ruff: <code>"` where `<code>` is one of `F821`, `F841`, `F401`, `E722`, `E701`, `E702`, `E711`, `F541`, `B006`, calling `ghost_identity(finding)` SHALL return a tuple `(name, emoji)` where `name` is a non-empty string and `emoji` is a non-empty string that is not `"🦇"`.

**Validates: Requirements 4.1, 4.2, 4.3**

---

### Property 7: Ruff failure returns non-empty AST results

*For any* Python source that contains at least one AST-detectable issue, when `analyze_with_ruff` is simulated to raise `FileNotFoundError`, `PermissionError`, `OSError`, or `RuntimeError`, `analyze_code()` SHALL return a non-empty list of findings and `st.session_state["ghostcode_ruff_available"]` SHALL be `False`.

**Validates: Requirements 2.1, 2.5**

---

## Error Handling

| Failure scenario | Handling |
|---|---|
| `FileNotFoundError` from Ruff subprocess | Caught in `analyze_code()`; AST results returned; `ruff_available = False`; `st.warning` shown |
| `PermissionError` from Ruff subprocess | Same as above |
| `OSError` from Ruff subprocess | Same as above |
| `RuntimeError` raised internally by `analyze_with_ruff` (non-zero Ruff exit, stderr non-empty) | Same as above |
| `subprocess.TimeoutExpired` | Already handled inside `analyze_with_ruff`; re-raised as `RuntimeError`; caught by the new wrapper in `analyze_code()` |
| `SyntaxError` in submitted code | Unchanged — `analyze_with_ast` returns a Syntax Error finding; Ruff call is skipped (existing guard) |
| Malformed JSON from Ruff | `json.loads` raises `json.JSONDecodeError`; this propagates to the new wrapper and is treated as a Ruff failure (falls back to AST results) — add `json.JSONDecodeError` to the caught exception types |

The `analyze_with_ruff` function's internal `FileNotFoundError` catch (which currently re-raises as `RuntimeError`) is left unchanged. The new outer wrapper in `analyze_code()` catches the resulting `RuntimeError`.

---

## Preservation of Existing Features

This section acts as an implementation guard. The items below must not be modified by any task implementing this spec. Any change to these items should be treated as a regression risk.

| Item | Constraint |
|---|---|
| `SAMPLES` dict | All five entries are frozen — key names and Python source content must be identical to their pre-change values. |
| `report_text()` function | Signature and plain-text output format are unchanged. |
| `finding()` factory function | Signature (parameter names and order) is unchanged. |
| `RUFF_EXPLANATIONS` dict | Existing entries are not modified. Only the subprocess call and filter logic change. |
| Jump-scare animation | HTML markup, all CSS keyframes and classes (`boo-scare`, `boo-ghost`, `boo-copy`, `boo-severe`, etc.), and the triggering condition in the scan handler are unchanged. |
| Severity filter multiselect | Continues to hide findings not in the selected subset; default is all three severities. |
| Engine filter multiselect | Continues to hide findings not in the selected subset; default is all three engines. |
| Metrics panel | The four counters (Total Findings, Critical, High, Medium) continue to render from the same calculation logic. |
| `code_viewer_html()` function | Signature and HTML output structure are unchanged. |
| `ICONS` dict | All existing entries are preserved as-is. Only `"Unseeded Randomness"` is added. |
| `GHOST_IDENTITIES` dict | Confirmed complete for all nine Ruff rule codes. No entries are added, removed, or modified. |
| Session state keys | `ghostcode_scan_count`, `ghostcode_boo_shown_for_scan`, `ghostcode_scan_had_findings`, `ghostcode_last_code`, `ghostcode_editor`, and `ghostcode_findings` are not renamed or removed. |

---

## Testing Strategy

### Test file location

All tests live in `tests/test_analysis_engine.py`. Create `tests/__init__.py` as an empty file so pytest discovers the package. No other test files are created.

### Dependencies

Hypothesis and pytest are **dev-only** — they must NOT be added to `requirements.txt` (which is the runtime dependency file). Install them into the existing `.venv`:

```bash
# Windows PowerShell (project default shell)
.\.venv\Scripts\python.exe -m pip install pytest hypothesis

# Unix
.venv/bin/python -m pip install pytest hypothesis
```

### Running tests

```bash
# From the workspace root
.\.venv\Scripts\python.exe -m pytest tests/ -v
```

No `pytest.ini`, `pyproject.toml`, or `setup.cfg` is created — pytest's default discovery is sufficient.

### Hypothesis settings

Each property-based test is decorated with `@settings(max_examples=100)`. The Hypothesis database directory (`.hypothesis/`) is gitignored by default and no special configuration is needed.

### Test isolation

- Tests that call `analyze_code()` or `analyze_with_ruff()` must patch `subprocess.run` using `unittest.mock.patch`.
- `st.session_state` is patched by replacing it with a plain `dict` via `unittest.mock.patch.object(st, "session_state", new_callable=dict)` or equivalent.
- `st.warning` is patched with `unittest.mock.patch("app.st.warning")` to capture calls without rendering Streamlit.
- Tests that call `analyze_with_ast()` or `GhostCodeVisitor` directly need no Streamlit mocking.

### Unit Tests

Unit tests (example-based) cover the following:

- **CLI flags**: mock `subprocess.run`; assert `--isolated`, `--no-cache`, `--output-format json`, and `--select E4,E7,E9,F,B` all appear in the command list.
- **GHOST_IDENTITIES completeness**: assert all nine rule codes are keys in the dict.
- **ICONS entry**: assert `ICONS["Unseeded Randomness"]` is a non-empty string.
- **Warning message text**: mock Ruff to raise `FileNotFoundError`; assert `st.warning` is called with a string containing both `"Ruff"` and `"AST results only"`.
- **Scanner status — None (default)**: assert that when `ghostcode_ruff_available` is `None` in `session_state`, the rendered HTML contains `CHECKING`.
- **Scanner status after failure**: assert that when `session_state["ghostcode_ruff_available"]` is `False`, the rendered HTML contains `UNAVAILABLE`.
- **Scanner status after success**: assert that when `session_state["ghostcode_ruff_available"]` is `True`, the rendered HTML contains `READY`.
- **Explanation and fix content**: trigger the Unseeded Randomness rule on a minimal snippet; assert `explanation` contains `"random_state"` and `"reproducib"`, and `fix` contains `"random_state"`.
- **Alias detection**: trigger the Unseeded Randomness rule on a snippet using `from sklearn.model_selection import train_test_split as split` followed by `split(X, y)`; assert a finding is produced.

### Property-Based Tests

Property-based tests use **Hypothesis**. Each test is decorated with `@settings(max_examples=100)` and tagged with a comment in the format:

`# Feature: analysis-engine-improvements, Property N: <property_text>`

| Property | Generator strategy | Assertion |
|---|---|---|
| **P1** (bare-except dedup) | Generate Python source with 1–5 bare-except blocks using template strings | Count of `"Bare Except"` findings == N; count of `"Ruff: E722"` findings == 0 |
| **P2** (mutable-default dedup) | Generate Python source with 1–5 mutable-default functions | Count of `"Mutable Default Argument"` == N; count of `"Ruff: B006"` == 0 |
| **P3** (unseeded — flag) | Generate `train_test_split` calls with varying positional arg counts (1–5) and no keyword args | At least one `"Unseeded Randomness"` finding at the correct line |
| **P4** (unseeded — suppress random_state) | Generate calls with `random_state=` set to `integers()` or `none()` | Zero `"Unseeded Randomness"` findings |
| **P5** (unseeded — suppress **kwargs) | Generate calls with `**<identifier>` as the last argument | Zero `"Unseeded Randomness"` findings |
| **P6** (ghost_identity no fallback) | Sample from the nine known rule codes | `ghost_identity` returns `(str, str)` where emoji ≠ `"🦇"` |
| **P7** (Ruff failure fallback) | Generate code with AST issues; mock one of the four exception types at random | Non-empty return; `session_state["ghostcode_ruff_available"]` is `False` |
