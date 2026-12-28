# Can a tiny GUI model tap the right button?

Microsoft's open [Sico-GUI](https://huggingface.co/microsoft/Sico-GUI-2B) models (MIT), run on a free Kaggle Tesla T4 against screenshots of a small offline children's app at phone size. Each task is "Tap the X button." A pass means the tap lands inside that button.

| Model | Right taps | Median seconds per tap |
|---|---|---|
| 0.8B | 14/15 | 13.5 |
| 2B | 15/15 | 17.2 |
| 4B | 15/15 | 22.2 |

Read this before trusting it: 15 tasks, 14 screens, one step each, every target has a readable label. This is far easier than a real multi-step task (the authors report 29 to 62% on AndroidWorld). The seconds are for this simple script with reasoning turned on, not a tuned server.

Files: `shoot.mjs` makes the screenshots and true button boxes, `probe.py` runs the models, the JSON files hold per-task results.

## Same test without a graphics card (added later)

Kaggle processor only, same script, unquantized weights.

| Model | Right taps | Median seconds per tap |
|---|---|---|
| 0.8B | 13/15 | 200 |
| 2B | 15/15 | 366 |

Three to six minutes a tap is too slow to use. A quantized build (GGUF files exist) may be far faster; that was not tested.

## Harder test: 40 plain-English clicks (December 26, 2026)

Ten made-up pages (settings, files, calendar and so on), 1280 x 800, one click per task. Some tasks don't name the button, such as "Make the bedroom warmer." Colab T4, one run.

| Model | Right clicks | Easy | Medium | Hard | Median seconds per click |
|---|---|---|---|---|---|
| Sico-GUI 4B (float16) | 35 of 40 | 13 of 15 | 15 of 15 | 7 of 10 | 7 |
| UI-Venus-Ground 7B (4-bit) | 34 of 40 | 13 of 15 | 14 of 15 | 7 of 10 | 44 |

- One click apart is a tie. Bigger didn't win here.
- The speeds aren't a fair race: UI-Venus ran compressed and with the large image size its page recommends.
- Both missed the same two "easy" tasks, where only the small text label counted. Clicking the photo above the label would have been scored wrong, so those two may be the test's fault. We didn't save where they clicked.
- On 83 "tap this button" tasks from the children's app, on a Kaggle T4, Sico 0.8B got 47, 2B got 42 and 4B got 65. That's well below the 15-task test above, so don't trust the small one.
- About one click in eight was wrong. That's too many for unattended use.

Results per task: `click-test-rows.json`.

## Second run: the bigger model wins on the app, ties on the pages (December 26, 2026)

Free Kaggle graphics card, one run each.

| Model | Children's app, "tap this button" | Median seconds | 40 plain-English clicks | Median seconds |
|---|---|---|---|---|
| UI-Venus-Ground 7B (4-bit) | **80 of 83** | 67 | 35 of 40 | 66 |
| Sico-GUI 4B | 65 of 83 (earlier run) | 47 | 35 of 40 | 9 |

- On the 40 pages they still tie, and UI-Venus is about seven times slower there (66 seconds a click against 9). On the app the bigger model was far better, at 67 seconds a tap against Sico's 47. (An earlier version of this page mixed the two tests and said seven times slower on the app.)
- We then corrected the two unfair "easy" tasks (t17 and t26) so the photo counts as well as its label. On that version Sico 4B got **38 of 40**. Don't compare that with the 35s above: the test changed. UI-Venus hasn't been run on it.
- Sico's two misses there: it ticked a box instead of pressing Save, and it unticked an item when asked to tidy ticked ones away.

Results: `app-ui-venus-7b.json`, `pages-v2-sico-4b.json`. Every other run on this page, task by task: `more-runs/rows.jsonl`.
