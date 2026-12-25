# Ten Laps Ahead

Stop any 2026 Formula 1 race at any lap. The model has seen nothing after it, and says how fast each driver will go over the next ten laps if they stay on the same tyres. Then you see what happened.

**[Open it](https://agreeablestructure95.github.io/ten-laps-ahead/)**

![A race stopped at lap 20, with the forecast, what happened and the running order](docs/page.jpg)

## Does it work?

Yes, by a little. Average error over 133,878 forecasts in all 23 races of 2026, a season the model never trained on:

| Method | Next lap | 5 laps on | 10 laps on | All |
|---|---|---|---|---|
| **The model** | **0.39 s** | **0.57 s** | **0.69 s** | **0.547 s** |
| No change from the last three laps | 0.43 s | 0.60 s | 0.73 s | 0.583 s |
| Same as the last lap | 0.42 s | 0.61 s | 0.73 s | 0.586 s |
| Tyre wear seen at this circuit in past years | 0.43 s | 0.62 s | 0.77 s | 0.599 s |
| Carry on the current trend | 0.46 s | 0.79 s | 1.17 s | 0.777 s |

It beats "no change" in 21 of 23 races. The range it calls 80% held 77% of the laps.

The gain is 6%, and that is the finding: over ten laps in the dry, "same as now" is hard to beat, and following the current trend is worse than ignoring it. Traffic, battery use and tyre saving move a lap by more than wear does.

## How it works

1. **Data.** 104,224 laps from 93 races (2023 to 2026) from [OpenF1](https://openf1.org), joined with tyre stints, weather and race control messages.
2. **Clean laps.** Pit laps, wet laps, laps under a safety car or red flag, and laps well off a driver's own pace are left out, which leaves 84,081.
3. **Features.** Tyre age and compound, how far into the race, the last few laps, track temperature, the field's pace, and how fast that compound wore at that circuit in earlier years.
4. **Model.** LightGBM predicts the change from the driver's current pace. Two more models give the range, widened until it held 80% of 2025.
5. **Split by season.** Train on 2023 and 2024, tune on 2025, test on 2026, which brought new cars and two circuits with no earlier data.

A test changes every lap after a given point and checks that no forecast made before it moves.

## Limits

- It doesn't foresee safety cars, rain, mistakes or traffic.
- It only learns from tyres that teams kept on. A set about to fall apart was usually changed first, so it will underrate a sudden drop.
- It doesn't recommend a pit stop. That needs traffic and the time lost in the pits as well.

## Run it

```sh
pip install -r requirements.txt pytest
python fetch.py data/raw                              # about 25 minutes: the free API allows 30 requests a minute
python stint_data.py data/raw data/laps.pkl
python forecast.py data/laps.pkl data                 # trains and scores, about a minute
python export.py data/laps.pkl data/raw data web/data
python -m http.server -d web
```

## Licences

Code: MIT. The data in `web/data` comes from OpenF1 and stays under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), so it can't be used commercially. The B612 typeface is under the SIL Open Font License.

Not associated with Formula 1, the FIA or any team. F1 and FORMULA ONE are trademarks of Formula One Licensing B.V.
