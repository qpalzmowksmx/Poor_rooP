#!/usr/bin/env python3
"""Recompute the published High comparison offline. No prompts or model needed."""

import csv
import math
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "high-600.csv"
SUITES = "humaneval mbpp livecodebench mmlu mmlu_pro arc_challenge".split()
# Correct, prefill/s, decode/s, output tokens, HTTP seconds, judged seconds, forced stops
EXPECTED = {
    "stock085": (565, 56.22, 22.47, 1251850, 58995, 59206, 8),
    "g4_085": (565, 97.09, 34.40, 1388000, 42252, 42398, 11),
    "g4_096_det": (559, 94.78, 34.49, 1582051, 47821, 47970, 13),
}


def check(ok, message):
    if not ok:
        raise SystemExit("FAIL: " + message)


def total(rows, field):
    return sum(r[field] for r in rows)


def speed(rows, stage):
    return round(1000 * total(rows, stage + "_n") / total(rows, stage + "_ms"), 2)


def parse(row, line):
    label = f"line {line}"
    for field, value in row.items():
        if field in ("run", "suite", "finish", "status"):
            continue
        number = float if field.endswith(("_s", "_ms", "_pct")) else int
        row[field] = number(value)
        check(math.isfinite(row[field]) and row[field] >= 0, f"{label} {field}")
    check(row["status"] in ("correct", "wrong", "test_failed", "parse_error"), label)
    check(row["correct"] == int(row["status"] == "correct"), label)
    check(row["cache_n"] == 0 and row["forced_think_end"] in (0, 1), label)
    check(row["finish"] in ("length", "stop"), label)
    check(0 < row["first_piece_s"] <= row["inference_s"] <= row["elapsed_s"], label)
    check(0 < row["prompt_ms"] and 0 < row["predicted_ms"] and row["vram_hit_pct"] <= 100, label)
    limit = 16384 if row["suite"] == "livecodebench" else 8192
    check(row["answer_tokens"] <= row["answer_limit"] == limit, label)
    check(row["prompt_n"] + row["completion_tokens"] <= 65536, label)
    check(row["completion_tokens"] == row["predicted_n"] + 1, label)
    # DET item 202 stopped without an answer. Its token counters differ by one.
    control = 1 if (row["run"], row["pos"]) == ("g4_096_det", 202) else 2
    check(row["completion_tokens"] == row["reasoning_tokens"] + row["answer_tokens"] + control, label)
    return row


def main():
    runs = {name: [] for name in EXPECTED}
    with DATA.open(encoding="utf-8", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            check(row["run"] in runs, f"line {line} unknown run")
            runs[row["run"]].append(parse(row, line))

    print("run          correct   pp/s   tg/s    output   HTTP_s   judged_s   forced")
    for name, rows in runs.items():
        check(len(rows) == 600, f"{name} count")
        for i, row in enumerate(rows):
            check(row["pos"] == i + 1 and row["suite"] == SUITES[i // 100], f"{name} order")
        check(total(rows, "prompt_n") == 185070, f"{name} input tokens")
        result = (total(rows, "correct"), speed(rows, "prompt"), speed(rows, "predicted"),
                  total(rows, "completion_tokens"), round(total(rows, "inference_s")),
                  round(total(rows, "elapsed_s")), total(rows, "forced_think_end"))
        print(f"{name:12}", "{:7d} {:6.2f} {:6.2f} {:9d} {:8d} {:10d} {:8d}".format(*result))
        check(result == EXPECTED[name], f"{name} summary differs from published numbers")

    pairs = list(zip(*runs.values()))
    check(all(a["prompt_n"] == b["prompt_n"] == c["prompt_n"] for a, b, c in pairs), "input lengths")
    patterns = Counter("".join(str(x["correct"]) for x in triple) for triple in pairs)
    check(patterns == {"111": 551, "000": 25, "110": 8, "101": 2, "100": 4,
                       "011": 2, "010": 4, "001": 4}, "paired scores")
    print("Correct by suite in the same run order")
    for suite in SUITES:
        print(f"{suite:16}", *(total([r for r in rows if r["suite"] == suite], "correct")
                                for rows in runs.values()))
    print("Paired results (1 = correct)", dict(sorted(patterns.items())))
    stock, g4, det = runs.values()
    saved = 1 - total(g4, "elapsed_s") / total(stock, "elapsed_s")
    extra = total(det, "elapsed_s") - total(g4, "elapsed_s")
    outliers = sum(det[i]["elapsed_s"] - g4[i]["elapsed_s"] for i in (304, 344))
    check(round(100 * saved, 1) == 28.4 and round(outliers, 2) == 3003.79, "timing deltas")
    print(f"Time saved by g4 vs stock {saved:.1%}. #305 and #345 account for "
          f"{outliers / extra:.1%} of the net increase from g4 to 096+DET.")
    print("PASS: 1,800 numeric records. Answer grading was not rerun.")


if __name__ == "__main__":
    main()
