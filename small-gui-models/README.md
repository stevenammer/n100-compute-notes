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
