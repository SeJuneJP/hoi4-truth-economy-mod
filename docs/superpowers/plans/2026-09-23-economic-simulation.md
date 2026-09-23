# 经济排名与动态经济情况 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Implement GDP-sorted top-ten ranking, M/B display, local-only state cards, and a realistic dynamic economy health system.

**Architecture:** Keep state profiles and country aggregation in `afc_economy_effects.txt`, add separate health/trend variables and damage/recovery inputs, and expose their values through one dynamic modifier. Select ten saved country scopes and use scripted localisation so country names and values follow actual descending GDP order.

**Tech Stack:** HOI4 scripted effects/on_actions/dynamic modifiers/localisation/GUI, Python unittest subset, PowerShell launcher sync.

**Spec:** `docs/superpowers/specs/2026-09-23-economic-simulation-design.md`

## Global Constraints

- GDP is stored in million 1936 US dollars.
- Ranking is GDP descending and limited to ten rows.
- Region cards show local population and local GDP only.
- Economy health remains in the 0–100 range and has stable/rising/falling trends.
- Existing state profiles remain geographical and independent of current controller tags.

---

### Task 1: Model regression coverage

**Files:**
- Modify: `tools/afc_economy_model.py`
- Test: `tests/test_economy_model.py`

- [x] Test actual scripted daily health/GDP transitions, rank selection and Japan/China/Soviet/Mongolia baseline separation.
- [x] Run the focused tests and confirm they fail before implementation.
- [x] Use the real effect-script executor; avoid disconnected helper-only tests.
- [x] Run focused tests until green.

### Task 2: Scripted economy health and calibrated profiles

**Files:**
- Modify: `common/scripted_effects/afc_economy_effects.txt`
- Modify: `common/scripted_effects/afc_economy_profiles.txt`
- Modify: `common/on_actions/afc_economy_on_actions.txt`
- Modify: `common/dynamic_modifiers/afc_economy_modifiers.txt`
- Modify: `localisation/simp_chinese/afc_economy_l_simp_chinese.yml`
- Modify: `localisation/english/afc_economy_l_english.yml`

- [x] Add bounded health/trend variables and derive modifiers from health, not raw GDP calibration.
- [x] Add war and damaged-building penalties plus peaceful recovery to the daily update.
- [x] Keep population and local GDP aggregation in M and derive B only for display.
- [x] Add stability, war support, construction and factory output modifier keys.
- [x] Update localisation from “经济工业产能” to “经济情况”.
- [x] Recalibrate Japan and add explicit China/Soviet/Mongolia industrial baselines.

### Task 3: Ranking and regional GUI

**Files:**
- Modify: `interface/afc_economy_hud.gui`
- Modify: `localisation/simp_chinese/afc_economy_l_simp_chinese.yml`
- Modify: `localisation/english/afc_economy_l_english.yml`
- Modify: `tests/test_economy_ui.py`

- [x] Replace fixed-order ranking text with ten GDP-selected country scopes.
- [x] Render population on the right as `M`, and GDP as `M` or `B` based on a threshold.
- [x] Remove captured GDP, factories, productivity and capture share from state cards.
- [x] Add tests that require rank slots 1–10 and local-only state fields.

### Task 4: Verification and launcher sync

**Files:**
- Modify: `README.md` only if verification instructions need updating.

- [x] Run `python -B -m unittest discover -s tests -v` using the bundled runtime if system Python is unavailable.
- [x] Run `tools/validate_hoi4.py` or its documented equivalent.
- [x] Use `tools/runtime_package.py --sync-userdir` to install and hash-check the portable runtime and launcher cached path.
- [x] Review `git diff` and confirm unrelated existing work remains untouched.

Engine UI acceptance remains explicitly unverified; automated checks are not in-game acceptance.
