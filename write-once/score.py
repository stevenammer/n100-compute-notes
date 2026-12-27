#!/usr/bin/env python3
"""Score predictions keyed by (chore, item)."""
import argparse
from collections import Counter
from decimal import Decimal
import json
import re

PARTS = ("seen", "same", "changed")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def matches(expected, answer):
    expected = expected.strip()
    answer = answer.strip()
    if NUMBER.fullmatch(expected):
        return bool(NUMBER.fullmatch(answer)) and Decimal(expected) == Decimal(answer)
    return expected.casefold() == answer.casefold()


def read_rows(path, predictions=False):
    rows = {}
    with open(path, encoding="utf8") as source:
        for line_no, line in enumerate(source, 1):
            try:
                row = json.loads(line, parse_float=Decimal)
                if not isinstance(row, dict):
                    raise ValueError("expected an object")
                key = row["chore"], row["item"]
                if not all(isinstance(field, str) and field for field in key):
                    raise ValueError("invalid chore or item")
                if key in rows:
                    raise ValueError(f"duplicate item {key}")
                if predictions:
                    if row["by"] not in ("code", "model", "none"):
                        raise ValueError("invalid by")
                    seconds = row["seconds"]
                    if type(seconds) not in (int, Decimal) or seconds < 0:
                        raise ValueError("expected nonnegative seconds")
                elif row["part"] not in PARTS:
                    raise ValueError("invalid part")
                if not isinstance(row["answer"], str):
                    raise ValueError("expected answer string")
                rows[key] = row
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path} line {line_no}: {exc}") from exc
    return rows


def score(reference, predictions):
    for key in predictions:
        if key not in reference:
            raise ValueError(f"unknown item {key}")
    groups = {}
    for key, row in reference.items():
        parts = groups.setdefault(key[0], {part: Counter() for part in PARTS})
        stats = parts[row["part"]]
        guess = predictions.get(key)
        if guess is None:
            stats["unanswered"] += 1
            continue
        stats["seconds"] += guess["seconds"]
        source = guess["by"]
        if source == "none" or not guess["answer"].strip():
            stats["unanswered"] += 1
            continue
        stats[source] += 1
        if matches(row["answer"], guess["answer"]):
            stats["right"] += 1
        else:
            stats["wrong_" + source] += 1
    print("chore\tpart\tright\twrong_code\twrong_model\tunanswered\tcode_share\tseconds")
    for chore, parts in groups.items():
        for part, stats in parts.items():
            total = stats["code"] + stats["model"] + stats["unanswered"]
            if total:
                print(chore, part, stats["right"], stats["wrong_code"], stats["wrong_model"],
                      stats["unanswered"], f'{stats["code"]/total:.2%}', stats["seconds"], sep="\t")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth")
    parser.add_argument("answers")
    args = parser.parse_args()
    try:
        score(read_rows(args.truth), read_rows(args.answers, predictions=True))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
