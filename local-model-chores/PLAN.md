# Plan, written before any run (2026-12-25)
Question: which local model should take which chore on the N100, and do the new drafters speed it up?
Measures: tasks passed (mechanical graders), wall seconds, peak memory. 40 tasks, temperature 0, 4 threads, reasoning off.
Pick rule: per family, most passes; ties by least time. A difference of one task in eight is treated as noise.
Drafting: LFM3 QAD-Q4_0 alone vs +DFlash2 vs +DSpark, run forward then reversed. Count it a win only if faster in both orders.
