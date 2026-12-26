# Bar for "real", written before any run
Model: Granite 4.1 3B Q4_K_M on the N100. Task: summarize a long document (~2000 tokens in, up to 120 out), whole request wall time.
Win = at least 20% less total time than the daily llama-server, on every document, in both run orders, with summaries that still match the document (read by eye) .
Anything less is reported as not real. Later attempts and failures all stay in this file.

Control added after first results: the new build with graphics off (newcpu), to separate build from graphics, and to compare summaries.
