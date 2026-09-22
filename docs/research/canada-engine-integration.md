# Canada engine integration: installed-game evidence

Inspected 2026-09-20. All paths below are relative to `D:/SteamLibrary/steamapps/common/Hearts of Iron IV/`. This is static primary-source verification, not an in-game test.

## US faction

- `common/factions/templates/USA.txt:1` declares `faction_template_usa_commonwealth`; line 2 assigns `name = usa_commonwealth_faction`.
- `history/countries/USA - USA.txt:45` creates that template at startup only when `has_dlc = "No Compromise, No Surrender"`.
- `documentation/triggers_documentation.md:3911` documents country-scoped `has_faction_template = template_id` as checking the current country's faction template. This tests identity independently of localized name.
- `documentation/effects_documentation.md:6995` documents `set_faction_name = NEW_LOC_KEY`.
- `common/scripted_effects/AST_scripted_effects.txt:988` uses `JAP = { faction_leader = { add_to_faction = AST } }`, verifying faction-leader scoping for joining the faction of a nonleader.

Derived implementation using those verified primitives:

```text
USA = {
    if = {
        limit = { has_faction_template = faction_template_usa_commonwealth }
        faction_leader = { set_faction_name = afc_can_north_american_federation }
    }
    if = {
        limit = { is_in_faction = yes }
        faction_leader = { add_to_faction = CAN }
    }
}
```

If the USA has no faction, a separate creation branch is required. Template identity persists after renaming, so this guard does not distinguish a previously renamed instance of the original faction.

## Focus interruption and duration

- `common/national_focus/poland.txt:781` uses `cancelable = no` on a normal focus.
- `common/national_focus/canada.txt:47` and `:48` list `cancel_if_invalid` and `continue_if_invalid` in the file's example focus; these govern loss of validity, rather than documenting a separate manual pause switch.
- Searching installed `common/` and `documentation/` found no `pausable` or `can_be_paused` property. Do not present either as verified syntax.
- `common/defines/00_defines.lua:3599` sets `FOCUS_POINT_DAYS = 7` with comment “Each point takes a week”. Thus 150 days corresponds mathematically to `150 / 7 = 21.428571...` focus cost. No decimal-valued top-level `cost` example was found in installed national focus files. Fractional parsing and rounding for an exact 150-day duration remain an engine-test requirement; the arithmetic alone does not verify parser behavior.

## Offsite buildings and subject contributions

- `documentation/effects_documentation.md:1813` documents country-scoped `add_offsite_building`.
- `common/national_focus/lithuania.txt:843` and `:844` use the exact pair:

```text
add_offsite_building = { type = arms_factory level = 2 }
add_offsite_building = { type = industrial_complex level = 2 }
```

- `common/dynamic_modifiers/aat_dynamic_modifiers.txt:721` through `:725` use country variables as values for `cic_to_overlord_factor`, `mic_to_overlord_factor`, `autonomy_manpower_share`, and `autonomy_gain`.
- `common/dynamic_modifiers/TAOG_dynamic_modifiers.txt:27` through `:29` use variable-backed `extra_trade_to_overlord_factor`, `resources_to_overlord_factor`, and `mic_to_overlord_factor`.
- `localisation/english/modifiers_l_english.yml:895` through `:909` distinguishes extra resources *available for trade* (`extra_trade_to_overlord_factor`) from `resources_to_overlord_factor` (“Resources to overlord”). Do not substitute extra trade availability for a requested direct resource share.
- Custom autonomy definitions use `autonomy_state = { id = ... min_freedom_level = ... rule = { ... } modifier = { ... } allowed = { ... } can_take_level = { ... } can_lose_level = { ... } }`. See the complete short country-specific example `common/autonomous_states/taog_associated_dominion_puppet.txt`, with a unique ID and `original_tag = AST`/ENG-overlord constraints. `common/autonomous_states/dominion.txt:4` sets the standard dominion threshold to 0.8.
- Static tier modifiers and dynamic modifiers coexist in native scripts. A dynamic contribution should account for the underlying tier's existing value; simply setting an additional modifier to a desired total is not evidence that the total will equal it.

## Autonomy growth and independence

- `documentation/effects_documentation.md:774` documents country-scoped `add_autonomy_score = { value = 50 localization = "LOC_KEY" }` as adding exact freedom score. Put daily `value = 5` on the subject (CAN), not its overlord. The recurrence belongs in a daily on-action or equivalent; the effect itself is immediate.
- No `autonomy_score` trigger is listed in generated triggers documentation.
- `documentation/triggers_documentation.md:2225` documents `compare_autonomy_progress_ratio > 0.5`. Native UK focus examples at `common/national_focus/uk.txt:9046` and `:9066` compare this ratio. It describes autonomy *progress*, so do not assume it is the overall tier/absolute autonomy ratio.
- `documentation/dynamic_variables_documentation.md:177` documents `autonomy_ratio` as “autonomy of scope country. -1 if not a subject”. This may be read into a variable, but the documentation does not specify its exact relationship to per-tier progress. Confirm the intended full-autonomy condition in the game before claiming it is verified.
- `documentation/effects_documentation.md:6586` documents `set_autonomy = { target = TAG autonomy_state = ... freedom_level = ... end_wars = ... end_civil_wars = ... }`.
- `common/scripted_effects/AST_scripted_effects.txt:1268` scopes to the subject's overlord and calls `set_autonomy = { target = AST autonomy_state = autonomy_free }`. Therefore the verified CAN adaptation is `OVERLORD = { set_autonomy = { target = CAN autonomy_state = autonomy_free } }`, executed from CAN scope.

The native evidence verifies the growth effect, progress trigger, and independence effect individually. It does not establish an exact absolute-autonomy threshold or prove automatic independence on reaching a full bar. Gate any forced-free implementation on the intended tier as well as its completed progress, and verify that behavior in a running game.
