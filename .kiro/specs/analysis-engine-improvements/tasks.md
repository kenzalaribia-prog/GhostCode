# Implementation Plan: Analysis Engine Improvements

## Overview

Five targeted improvements to `app.py`, implemented in dependency order: harden the Ruff CLI call first, then apply the deduplication filter that depends on it, then add the new AST rule, then wire up graceful degradation (which references session state and HTML), and finally build the test suite that validates all four code changes.

All `app.py` edits are surgical — no UI layout, CSS outside the one `.unavailable` addition, hero section, or jump-scare animation is touched. Two new files are created under `tests/`.

---

## Tasks

- [ ] 1. Harden the Ruff subprocess CLI flags
  - [ ] 1.1 Add `--isolated` and `--no-cache` to the `subprocess.run` call inside `analyze_with_ruff`
    - Locate the `subprocess.run([sys.executable, "-m", "ruff", "check", ...]` call in `analyze_with_ruff`.
    - Insert `"--isolated"` and `"--no-cache"` before `"--output-format"` in the command list, so the final order is: `ruff check --isolated --no-cache --output-format json --select E4,E7,E9,F,B <file>`.
    - The `--select` rule set string `E4,E7,E9,F,B` must remain unchanged.
    - _Requirements: 3.1, 3.2, 3.3_

- [ ] 2. Add deduplication filter for Ruff/AST-overlapping rules
  - [ ] 2.1 Define `RUFF_AST_OVERLAP` constant and apply it inside `analyze_with_ruff`
    - Add `RUFF_AST_OVERLAP = {"E722", "B006"}` as a module-level constant near `RUFF_EXPLANATIONS` (the natural grouping for Ruff-related data).
    - Inside the `for item in json.loads(...)` loop in `analyze_with_ruff`, add a guard: `if item.get("code") in RUFF_AST_OVERLAP: continue` before the `finding()` call. The check is on the raw JSON `item`, not the constructed finding dict.
    - _Requirements: 1.1, 1.2_

- [ ] 3. Implement alias-aware Unseeded Randomness AST rule
  - [ ] 3.1 Initialise alias tracking in `GhostCodeVisitor.__init__`
    - Add `self._train_test_split_aliases: set[str] = {"train_test_split"}` to `GhostCodeVisitor.__init__`.
    - _Requirements: 5.1_

  - [ ] 3.2 Add `visit_ImportFrom` to capture aliased imports
    - Add a `visit_ImportFrom` method to `GhostCodeVisitor`.
    - For each `alias` in `node.names`, if `alias.name == "train_test_split"` and `alias.asname is not None`, add `alias.asname` to `self._train_test_split_aliases`.
    - Call `self.generic_visit(node)` at the end.
    - _Requirements: 5.1_

  - [ ] 3.3 Add unseeded-randomness detection inside `visit_Call`
    - In `GhostCodeVisitor.visit_Call`, after the existing `eval`/`exec` and `shell=True` checks, add a new branch.
    - Condition: `isinstance(node.func, ast.Name)` and `node.func.id in self._train_test_split_aliases`.
    - Skip (do not emit a finding) if any keyword has `keyword.arg == "random_state"` or `keyword.arg is None` (double-star splat).
    - Otherwise emit `finding(node.lineno, "Unseeded Randomness", "Medium", "GhostCode AST", "train_test_split() called without random_state.", "Omitting random_state means the train/test split differs between runs. Results become non-reproducible and experiments cannot be reliably compared.", "Pass an explicit integer seed: random_state=42 (or any fixed integer). This ensures the same split is produced every time the code runs.")`.
    - `self.generic_visit(node)` must already be called at the end of `visit_Call`; confirm it is not removed.
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

  - [x] 3.4 Add `"Unseeded Randomness"` entry to `ICONS`
    - In the `ICONS` dict, add `"Unseeded Randomness": "🎲"`.
    - All existing `ICONS` entries must be preserved unchanged.
    - _Requirements: 5.6_

- [ ] 4. Checkpoint — verify deduplication and new AST rule work in isolation
  - Run `analyze_with_ast` and `analyze_with_ruff` manually against test snippets or via the app UI to confirm: (a) bare-except and mutable-default findings each appear only once from the AST engine; (b) a `train_test_split(X, y)` call triggers a Medium "Unseeded Randomness" finding; (c) a `train_test_split(X, y, random_state=42)` call does not. Ask the user if any behaviour looks wrong.

- [x] 5. Implement graceful Ruff degradation and dynamic Scanner Status Panel
  - [x] 5.1 Initialise `ghostcode_ruff_available` in the session state block
    - In the session state initialisation block (where `ghostcode_editor`, `ghostcode_findings`, etc. are guarded with `if ... not in st.session_state`), add:
      ```python
      if "ghostcode_ruff_available" not in st.session_state:
          st.session_state["ghostcode_ruff_available"] = None
      ```
    - _Requirements: 2.5, 2.6_

  - [x] 5.2 Restructure `analyze_code` to catch Ruff failures gracefully
    - Refactor `analyze_code` so `analyze_with_ast` is called first and its result stored in `ast_results`.
    - Wrap the `analyze_with_ruff(code)` call in a `try/except` catching `FileNotFoundError`, `PermissionError`, `OSError`, `RuntimeError`, and `json.JSONDecodeError`.
    - On **failure**: set `st.session_state["ghostcode_ruff_available"] = False`, call `st.warning` with a message that contains both the word `"Ruff"` and the phrase `"AST results only"`, then `return ast_results`.
    - On **success**: set `st.session_state["ghostcode_ruff_available"] = True`, then continue with the existing combine/dedup/sort logic unchanged.
    - The existing early-return guard for Syntax Error findings must remain in place.
    - _Requirements: 2.1, 2.2, 2.5_

  - [x] 5.3 Add `.unavailable` CSS rule to the stylesheet block
    - In the large `st.markdown('''<style>...</style>''', ...)` block, append the following rule after the `.ready` rule:
      ```css
      .unavailable { color: var(--orange); font: 10px 'DM Mono', monospace; }
      ```
    - No other CSS rules are modified.
    - _Requirements: 2.3_

  - [x] 5.4 Replace the hardcoded Ruff `● READY` row with dynamic rendering in the Scanner Status Panel
    - Before the `st.markdown(...)` call that renders the `.scanner` HTML block, add logic to resolve status text and CSS class:
      ```python
      ruff_avail = st.session_state.get("ghostcode_ruff_available", None)
      if ruff_avail is None:
          ruff_status_text, ruff_status_class = "CHECKING", "ready"
      elif ruff_avail:
          ruff_status_text, ruff_status_class = "READY", "ready"
      else:
          ruff_status_text, ruff_status_class = "UNAVAILABLE", "unavailable"
      ```
    - In the Scanner Status Panel HTML, replace the hardcoded `<span class="ready">● READY</span>` for the Ruff lint engine row with:
      `f'<span class="{html.escape(ruff_status_class)}">● {html.escape(ruff_status_text)}</span>'`
    - Use an f-string for the entire scanner block, or build the Ruff row separately and interpolate. `html.escape` must wrap both variables before insertion.
    - The `● READY` rows for "Custom AST rules" and `● DISABLED` for "Submitted code execution" remain hardcoded and unchanged.
    - _Requirements: 2.3, 2.4, 2.6_

- [ ] 6. Checkpoint — verify full analysis pipeline end-to-end
  - Run the app. Confirm: (a) default Scanner Status Panel shows `● CHECKING`; (b) a successful scan changes it to `● READY`; (c) `analyze_code` combines AST and Ruff results, deduplicates correctly, and sorts by `(line, severity, type)`; (d) no existing UI element (severity filter, engine filter, download button, jump-scare) is broken. Ask the user if anything looks wrong before proceeding to tests.

- [ ] 7. Build the test suite
  - [ ] 7.1 Create `tests/__init__.py`
    - Create an empty file at `tests/__init__.py` so pytest discovers the package.
    - _Requirements: (supports all test coverage)_

  - [ ] 7.2 Write unit tests in `tests/test_analysis_engine.py`
    - Create `tests/test_analysis_engine.py`. Add the following unit tests (each in its own `test_` function using `pytest`):
      - **CLI flags**: mock `subprocess.run`; assert `--isolated`, `--no-cache`, `--output-format`, and `--select E4,E7,E9,F,B` all appear in the captured command list passed to `subprocess.run`.
      - **GHOST_IDENTITIES completeness**: assert all nine rule codes (`F821`, `F841`, `F401`, `E722`, `E701`, `E702`, `E711`, `F541`, `B006`) are keys in `GHOST_IDENTITIES`.
      - **ICONS entry**: assert `ICONS["Unseeded Randomness"]` is a non-empty string.
      - **Warning message text**: mock `analyze_with_ruff` to raise `FileNotFoundError`; patch `st.warning`; call `analyze_code("x = 1")` (clean code with at least one AST finding if needed, or any code); assert `st.warning` was called with a string containing both `"Ruff"` and `"AST results only"`.
      - **Scanner status — None**: assert that when `ghostcode_ruff_available` is `None` in a mocked `st.session_state`, the string `"CHECKING"` appears in the rendered status context (or test the resolution logic directly).
      - **Scanner status — False**: assert `"UNAVAILABLE"` is produced when `ghostcode_ruff_available` is `False`.
      - **Scanner status — True**: assert `"READY"` is produced when `ghostcode_ruff_available` is `True`.
      - **Explanation and fix content**: call `analyze_with_ast("from sklearn.model_selection import train_test_split\ntrain_test_split(X, y)")` (or equivalent); find the "Unseeded Randomness" finding; assert `explanation` contains `"random_state"` and `"reproducib"`; assert `fix` contains `"random_state"`.
      - **Alias detection**: parse `"from sklearn.model_selection import train_test_split as split\nsplit(X, y)"` through `analyze_with_ast`; assert at least one "Unseeded Randomness" finding is produced.
    - _Requirements: 1.1–1.3, 2.2–2.4, 3.1, 4.1–4.3, 5.1, 5.4, 5.5, 5.6_

  - [ ] 7.3 Write property-based tests P1–P7 in `tests/test_analysis_engine.py`
    - Add all seven property-based tests to the same file, each decorated with `@settings(max_examples=100)`. Each test must include a comment `# Feature: analysis-engine-improvements, Property N: <property_text>` as described in the design.
    - Patch `subprocess.run` with a valid mock Ruff JSON response (empty list `[]`) for tests P1–P5 and P7 that call `analyze_code()`, so real Ruff is not invoked.
    - For P7, additionally mock `analyze_with_ruff` to raise one of `FileNotFoundError`, `PermissionError`, `OSError`, `RuntimeError` (chosen randomly or via `st.one_of`), and patch `st.session_state` as a plain dict.

    | Task | Property | Validates |
    |---|---|---|
    | P1 | Generate Python source with 1–5 bare-except blocks; count of "Bare Except" findings == N; count of "Ruff: E722" == 0 | Req 1.1, 1.3 |
    | P2 | Generate Python source with 1–5 mutable-default functions; count of "Mutable Default Argument" == N; count of "Ruff: B006" == 0 | Req 1.2, 1.4 |
    | P3 | Generate `train_test_split(...)` calls with varying positional args and no keyword args; assert at least one "Unseeded Randomness" finding at the correct line | Req 5.1 |
    | P4 | Generate calls with `random_state=<value>`; assert zero "Unseeded Randomness" findings | Req 5.2 |
    | P5 | Generate calls with `**<identifier>`; assert zero "Unseeded Randomness" findings | Req 5.3 |
    | P6 | Sample from the nine known Ruff rule codes; call `ghost_identity`; assert `(str, str)` returned where emoji ≠ `"🦇"` | Req 4.1–4.3 |
    | P7 | Generate code with an AST-detectable issue; mock one of four exception types on `analyze_with_ruff`; assert non-empty return and `session_state["ghostcode_ruff_available"] is False` | Req 2.1, 2.5 |

    - _Requirements: 1.1–1.4, 2.1, 2.5, 4.1–4.3, 5.1–5.3_
    - _Design properties: P1–P7_

- [ ] 8. Final checkpoint — run the full test suite
  - Install `pytest` and `hypothesis` into `.venv` if not already present:
    ```
    .\.venv\Scripts\python.exe -m pip install pytest hypothesis
    ```
  - Run all tests:
    ```
    .\.venv\Scripts\python.exe -m pytest tests/ -v
    ```
  - All tests must pass. Fix any failures before marking this task done. Ask the user if questions arise.

---

## Notes

- Tasks marked with `*` are optional and can be skipped for an MVP (none in this plan — all tests are required by the design strategy).
- Each `app.py` task references the function/section to edit so the implementer can navigate directly.
- Tasks 1–4 are purely internal to `analyze_with_ruff` and `GhostCodeVisitor`; they do not touch any UI code.
- Task 5 is the only task that modifies the Streamlit UI section and session state initialisation.
- The `GHOST_IDENTITIES` dict already contains all nine required entries — no changes are needed there (design section confirms this).
- Hypothesis and pytest are dev-only; do **not** add them to `requirements.txt`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["3.1", "3.4"] },
    { "id": 3, "tasks": ["3.2"] },
    { "id": 4, "tasks": ["3.3"] },
    { "id": 5, "tasks": ["5.1", "5.3"] },
    { "id": 6, "tasks": ["5.2"] },
    { "id": 7, "tasks": ["5.4"] },
    { "id": 8, "tasks": ["7.1"] },
    { "id": 9, "tasks": ["7.2"] },
    { "id": 10, "tasks": ["7.3"] }
  ]
}
```
