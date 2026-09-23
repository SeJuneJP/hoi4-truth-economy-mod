# 1936 Economy

The system uses current 1936 US dollars internally as million-dollar variables.
The static baseline is generated from the installed map and history with:

```powershell
python tools/build_economy_profiles.py --game-dir "D:/SteamLibrary/steamapps/common/Hearts of Iron IV"
```

The generated report is `docs/economy/baseline-1936.json`. It records the
source state file, population, buildings, geographical profile, and calibration
target. It is intentionally a static baseline: DLC effects, focuses, wars and
startup effects are applied by the live script and are not baked into the report.

Verified anchors are US `$84.830bn` (BEA A191RC) and UK `$24.258bn` (Bank of
England GBP series multiplied by its 1936 average exchange rate). Germany,
France, Italy and Japan use same-database historical estimates from the JST R6
dataset. The user's `$27.5bn` UK figure is not used as a verified historical
anchor.

Every controlled state is counted once, through its current controller. Core
states contribute 100%; non-core states contribute 25% at 0 compliance and
50% at 100 compliance. A geographical profile persists through conquest.


## Economic conditions (2026-09-23)

GDP valuation is now separate from national production modifiers. In particular,
Japan's nominal-dollar calibration coefficient no longer applies a permanent
industrial penalty, and population surplus no longer gives China, the USSR or
Mongolia a national production bonus. All start at neutral health (50/100).

Uncalibrated Chinese regions use person value 20 and valuation coefficient 0.35;
Mongolia/Tannu Tuva use 20 and 0.12; Soviet regions use 45 and 0.8. These are
explicit gameplay estimates for rural/industrial structure, NOT verified GDP
observations or comparable PPP estimates. The six existing sourced nominal GDP
anchors are retained. The model is a bounded simulation, not an econometric
reconstruction of historical national accounts.

Health advances only on the daily hook: war costs 0.05 points/day; damaged
civilian/military factories cost up to 0.5 points/day in proportion to damage;
undamaged industry at peace recovers 0.03 points/day. Health is capped at 0–100.
GDP already loses the contribution of damaged factories immediately; health
adds a non-compounding 0.9–1.1 business-cycle multiplier to national GDP.
Repairs restore factory GDP; ending war and completing repairs permit recovery.
Bombing is observed through actual factory damage, not an invented air-raid hook.
There is no separate blockade/trade or civilian-casualty simulation in this version.

Health yields four bounded modifiers: stability, war support, construction speed,
and factory output, each (health - 50) / 500, i.e. -10% to +10%. No factories
means neutral modifiers. GDP trend compares consecutive daily GDP snapshots;
a change within 0.001M is stable. At the health cap an unchanged GDP is stable.

The ranking selects ten distinct living countries by descending GDP across the
world, rebuilt when opened and every seven days while open. Ties use country
iteration order. Names, GDP and population share the same saved country scopes.
Money displays M below 1000M and B at or above 1000M. National population uses M;
state population uses three decimals in M to retain small settlements.
State cards contain only local population and local GDP. Opening/closing UI and
state transfers never advance the health clock. Existing saves get versioned
profile/cache refresh, while health persists across subsequent loads.

Validation: production-script subset tests cover damage/repair, daily war
pressure, health bounds, neutral Japan/China/USSR/Mongolia, non-compounding
refresh and top-ten ordering/rebuild. They do not replace in-engine UI or
long-running save/load validation.

Final verification: 123 automated checks passed. All 120 installed runtime files
match source hashes. A 90-second isolated engine load reached map/history loading
with no economy-module errors; it was stopped at the time limit, so main-menu/UI
acceptance and long-running simulation are not claimed. Launcher gameDataPath
was restored to the normal Documents user directory.


## Expansion and bubbles

Hovering the economic conditions icon now uses the engine's
`custom_modifier_tooltip` and exposes GDP, population, condition, core/non-core
factory counts and remaining expansion days, including at neutral zero bonuses.
The state card is 260x96 with a matching border-preserving texture.

Each country records a 30-day baseline. Net +3 civilian/military buildings awards
90 days of expansion (+10% efficiency growth, +5% efficiency cap); net +10 awards
180 days of takeoff (+20% growth, +10% cap). Gaining controlled states with GDP
above 105% / 125% of the baseline also qualifies. Startup/load migration only
initializes the baseline and never awards a boom. Repairs alone are not new
factories; refreshes do not advance timers or repeatedly award the same tier.
A smaller award never downgrades an active takeoff. Timers persist in saves.

Non-core physical factories strictly greater than core factories immediately
activate a bubble: +15% production efficiency growth, +5% efficiency cap and
-15 percentage points stability, added to the health stability modifier. This
replaces expansion efficiency bonuses instead of stacking. It stays active
while that strict majority holds; equal counts are not a bubble. Core conversion
and territory losses recalculate it. Damaged factories count in the structure
comparison; damage still reduces GDP through the existing health/damage model.

Expansion verification: 128 automated tests passed; 90-second engine smoke
reached map/history loading with no economy-module errors, then stopped at the
time limit. Actual hover rendering and long-running balance remain unverified.
All 121 runtime files were hash-verified after sync.
