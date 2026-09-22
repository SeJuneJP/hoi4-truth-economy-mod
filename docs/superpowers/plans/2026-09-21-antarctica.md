# Antarctica implementation plan

**Goal:** Implement the approved half-visible Antarctic coastline and eight colonizable states in HOI4 1.19.3.
**Architecture:** Append a southern raster band without resampling existing land. Allocate new province/state/region IDs after the installed baseline; migrate all bottom-origin positions by the added height. A reproducible builder produces map assets and state history. Independent scripted decisions provide colonization.
**Tech stack:** Python, Pillow, NumPy, SciPy, Clausewitz scripts; installed vanilla documentation as API evidence.
**Spec:** User-approved `docs/antarctica-layout-half.png` and conversation: 200 PP/120 days or 300 PP instant, coastal owners eligible, 50 PP core, 2/5 base slots, no resistance/garrison, 5% penguin event giving 50 PP and 0.05 stability. Southern interior ends outside frame.

## Constraints and rulings
- Work in this existing mod folder; it is not a Git checkout. Do not write into game installation.
- Use a height divisible by 256. Keep old bitmap rows exact, shift world z positions by added height.
- No fictional land bridges or scripted teleport routes. Every Antarctic region needs an ordinary buildable coastal port and navigable adjacent sea.
- Keep map generation, gameplay scripts, and verification separate. Changes are authorized; no further design approval needed.
- Colony and core slot values are base capacity; normal technology modifiers apply.
- User did not specify cancellation: lock each state at start; canceled expeditions refund and clear their own reservation only. Completed land cannot be awarded twice.

## Tasks
- [ ] Map: tests first for original-pixel preservation, ID uniqueness, complete province/state/region assignment, land/sea connectivity, coastal spawn placement, and coordinate shifts. Implement `tools/build_antarctica_map.py`, generate `map/`, `history/states/`, and manifest/preview under `docs/antarctica/`.
- [ ] Gameplay: test actual decision/effect structures and reservation lifecycle. Implement dedicated `afc_antarctica` triggers/effects/decisions/events/on-actions/state categories and bilingual localization. State interface is `afc_antarctica_state` flag and `afc_antarctic_colony` initial category.
- [ ] Integration: run full unittest suite and map audit, inspect generated preview, review scripts against installed engine documentation, attempt engine startup validation if available without interrupting a running game.
- [ ] Delivery: document rebuild command, modified map compatibility, new-game requirement, validation evidence and any remaining engine-only checks. Review final implementation independently and resolve actionable findings.

## Verification commands
Use bundled Python `C:/Users/Sejune/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe`.
`python -B -m unittest discover -s tests -v`
`python tools/build_antarctica_map.py --game-dir "D:/SteamLibrary/steamapps/common/Hearts of Iron IV"`
Tests must distinguish static validation from actual HOI4 engine execution.
