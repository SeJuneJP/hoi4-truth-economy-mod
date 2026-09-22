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
