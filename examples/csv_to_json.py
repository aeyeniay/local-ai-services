#!/usr/bin/env python3
"""Turns titanic.csv into a request for the chart service (chart_full.json)."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
INTEGERS = {"PassengerId", "Survived", "Pclass", "SibSp", "Parch"}
DECIMALS = {"Age", "Fare"}


def convert(key, value):
    if value == "":
        return None
    if key in INTEGERS:
        return int(value)
    if key in DECIMALS:
        return float(value)
    return value


with open(HERE / "titanic.csv", encoding="utf-8") as f:
    rows = [{key: convert(key, value) for key, value in row.items()} for row in csv.DictReader(f)]

with open(HERE / "chart_full.json", "w", encoding="utf-8") as f:
    json.dump({"table_data": rows, "max_charts": 5}, f, ensure_ascii=False, indent=2)

print(f"{len(rows)} rows written to chart_full.json")
