# Requirements Document

## Introduction

This feature improves the analysis engine of GhostCode (`app.py`) in five targeted areas: eliminating duplicate findings caused by Ruff/AST rule overlap, making the app resilient when Ruff is unavailable, hardening the Ruff subprocess invocation, ensuring every Ruff rule has a ghost identity for the results UI, and adding a new custom AST rule that flags unseeded calls to `train_test_split`. No UI layout, CSS, hero section, or jump-scare animation is changed.

## Glossary

- **App**: The GhostCode Streamlit application (`app.py`).
- **AST_Engine**: The `GhostCodeVisitor` class and `analyze_with_ast()` function that parse and walk the Python AST.
- **Ruff_Engine**: The `analyze_with_ruff()` function that invokes `python -m ruff check` as a subprocess.
- **Analyzer**: The `analyze_code()` function that combines results from the AST_Engine and Ruff_Engine.
- **Finding**: A dict with keys `line`, `type`, `severity`, `engine`, `message`, `explanation`, and `fix`, produced by any engine.
- **GHOST_IDENTITIES**: The dict mapping Ruff rule codes to `(ghost_name, emoji)` tuples, consumed by `ghost_identity()`.
- **RUFF_EXPLANATIONS**: The dict mapping Ruff rule codes to `(explanation, fix)` tuples.
- **Scanner_Status_Panel**: The HTML block in the Streamlit UI that displays the readiness status of each analysis engine.
- **Ruff_Availability**: A runtime boolean that reflects whether Ruff is installed and callable in the current Python environment.
- **train_test_split**: A function from scikit-learn that splits arrays into train and test subsets. Its `random_state` parameter seeds the shuffle for reproducibility.

---

## Requirements

### Requirement 1: Deduplicate Ruff Rules That Overlap With AST Rules

**User Story:** As a developer reviewing scan results, I want each issue reported only once, so that I am not confused by seeing the same finding from two different engines.

#### Acceptance Criteria

1. THE Ruff_Engine SHALL exclude rule `E722` from its output by omitting any Finding whose rule code equals `"E722"` before returning results to the Analyzer.
2. THE Ruff_Engine SHALL exclude rule `B006` from its output by omitting any Finding whose rule code equals `"B006"` before returning results to the Analyzer.
3. WHEN `analyze_code()` returns results for a code sample containing a bare except block, THE Analyzer SHALL produce exactly one Finding for that bare except block, with `engine` equal to `"GhostCode AST"`.
4. WHEN `analyze_code()` returns results for a code sample containing a mutable default argument, THE Analyzer SHALL produce exactly one Finding for that mutable default argument, with `engine` equal to `"GhostCode AST"`.

---

### Requirement 2: Graceful Ruff Degradation

**User Story:** As a user running GhostCode in an environment where Ruff is not installed, I want the app to still return AST findings and clearly indicate that Ruff is unavailable, so that I can still get partial analysis results rather than a hard error.

#### Acceptance Criteria

1. WHEN the Ruff_Engine raises `FileNotFoundError`, `PermissionError`, or `OSError` during analysis, THE Analyzer SHALL return the AST findings collected prior to the Ruff failure without propagating the exception to the caller.
2. WHEN the Ruff_Engine fails, THE App SHALL display a Streamlit warning message containing the word "Ruff" and the phrase "AST results only" to indicate that Ruff could not run.
3. WHEN the Ruff_Engine fails for any reason, THE Scanner_Status_Panel SHALL display the text `UNAVAILABLE` for the Ruff lint engine row instead of `READY`.
4. WHEN the Ruff_Engine succeeds, THE Scanner_Status_Panel SHALL display the text `READY` for the Ruff lint engine row, preserving existing behaviour.
5. WHEN a scan completes, THE App SHALL persist Ruff_Availability in `st.session_state` so that Scanner_Status_Panel reflects the outcome of that scan.
6. WHEN the App initialises and no scan has yet been performed, THE Scanner_Status_Panel SHALL display the text `READY` for the Ruff lint engine row as its default state.

---

### Requirement 3: Ruff Subprocess Hardening

**User Story:** As a maintainer deploying GhostCode, I want the Ruff subprocess call to use `--isolated` and `--no-cache` flags, so that project-level Ruff configuration files and caches do not affect the analysis of user-submitted code snippets.

#### Acceptance Criteria

1. THE Ruff_Engine SHALL pass the flag `--isolated` to the Ruff subprocess command so that Ruff ignores any `ruff.toml` or `pyproject.toml` configuration present in the working directory.
2. THE Ruff_Engine SHALL pass the flag `--no-cache` to the Ruff subprocess command so that Ruff does not read from or write to its file-system cache during analysis.
3. IF both `--isolated` and `--no-cache` are present in the Ruff subprocess command, THEN THE Ruff_Engine SHALL also include `--output-format json` and `--select E4,E7,E9,F,B` as flags in that same command invocation, with the rule set string `E4,E7,E9,F,B` unchanged.

---

### Requirement 4: Complete Ghost Identities for All Ruff Rules

**User Story:** As a user reading a scan result card, I want every finding to display a ghost name and a thematic emoji, so that the Halloween-themed UI is consistent and no card falls back to a generic label.

#### Acceptance Criteria

1. THE App SHALL define a `GHOST_IDENTITIES` entry for every rule code present in `RUFF_EXPLANATIONS`: `F821`, `F841`, `F401`, `E722`, `E701`, `E702`, `E711`, `F541`, and `B006`.
2. WHEN `ghost_identity()` is called with a Ruff Finding whose rule code is any of the nine codes listed above, THE App SHALL return a non-empty ghost name string and a non-empty emoji string.
3. THE App SHALL NOT return the fallback tuple `(item["type"], "🦇")` for any of the nine rule codes listed above.

---

### Requirement 5: New AST Rule — Unseeded Randomness

**User Story:** As a data scientist using GhostCode to review ML code, I want the scanner to flag `train_test_split` calls that omit `random_state`, so that I am reminded to set a seed before training a model and can reproduce my results later.

#### Acceptance Criteria

1. WHEN the AST_Engine visits a `Call` node whose function is named `train_test_split` and that call has no `random_state` keyword argument and no `**kwargs` argument, THE AST_Engine SHALL produce a Finding with `type` equal to `"Unseeded Randomness"`, `severity` equal to `"Medium"`, `engine` equal to `"GhostCode AST"`, and `line` equal to the line number of that `Call` node.
2. WHEN a `train_test_split` call includes a keyword argument named `random_state`, THE AST_Engine SHALL NOT produce an Unseeded Randomness Finding for that call.
3. WHEN a `train_test_split` call includes a `**kwargs` double-star argument, THE AST_Engine SHALL NOT produce an Unseeded Randomness Finding for that call, because `random_state` may be passed indirectly.
4. THE Finding produced by the Unseeded Randomness rule SHALL include an explanation stating that omitting `random_state` causes the split to differ between runs, making results non-reproducible.
5. THE Finding produced by the Unseeded Randomness rule SHALL include a fix suggestion that instructs the developer to pass an explicit integer value to the `random_state` parameter.
6. THE App SHALL define an entry for `"Unseeded Randomness"` in the `ICONS` dict mapping to a non-empty emoji string, so that the finding card renders with a thematic icon.

---

### Requirement 6: Preservation of Existing Behaviour

**User Story:** As an existing user of GhostCode, I want all current features to continue working after the engine improvements, so that my workflow is not disrupted.

#### Acceptance Criteria

1. THE App SHALL continue to display severity filter and engine filter multiselects such that selecting a subset of severity values hides all findings whose `severity` is not in that subset, and selecting a subset of engine values hides all findings whose `engine` is not in that subset.
2. THE App SHALL continue to produce a downloadable plain-text investigation report via the existing `report_text()` function and `st.download_button`.
3. WHEN the jump-scare toggle is enabled and at least one finding with `severity` equal to `"Critical"` or `"High"` is present in the scan result, THE App SHALL trigger the jump-scare animation.
4. THE App SHALL continue to load and display exactly five built-in code samples, with the key names and Python source content of each sample identical to those defined in the `SAMPLES` dictionary before this change.
5. THE Analyzer SHALL continue to deduplicate findings by `(line, message)` key and sort results by `(line, severity, type)`.
