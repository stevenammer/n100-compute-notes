#!/bin/sh
# The scripts expect the folder names I worked in. This links those names to the published files.
cd "$(dirname "$0")" || exit 1
mkdir -p data-maker out follow-on
ln -sf ../chores.jsonl ../truth.jsonl data-maker/
ln -sf ../main/code.jsonl out/code.jsonl
ln -sf ../main/answers_A.jsonl out/model.jsonl
ln -sfn ../run1 follow-on/gemini
ln -sfn ../run2 follow-on/gemini-both
