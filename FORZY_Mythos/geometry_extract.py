"""Associate OCR words with the columns and rows printed on a nameplate."""

import re
from collections import defaultdict
from statistics import median

from experimentar import LABELS, parse_number


def recognize_headings(words):
    candidates = []
    for word in words:
        label = word["text"].strip().upper()
        field = next((field for field, regex in LABELS.items()
                      if re.fullmatch(regex, label)), None)
        if field:
            candidates.append({**word, "field": field})
    return candidates


def extract_table(texts, boxes):
    """Choose values directly below adjacent printed column headings."""
    words = [
        {"text": str(text), "x": (box[0] + box[2]) / 2,
         "y": (box[1] + box[3]) / 2, "height": box[3] - box[1]}
        for text, box in zip(texts, boxes)
    ]
    headings = recognize_headings(words)
    tables = []
    for anchor in headings:
        height = max(anchor["height"], 8)
        row = [heading for heading in headings
               if abs(heading["y"] - anchor["y"]) < max(height, heading["height"]) * .8]
        fields = [r["field"] for r in row]
        if len(row) < 3 or len(fields) != len(set(fields)):
            continue
        row.sort(key=lambda word: word["x"])
        h = median(word["height"] for word in row)
        # The detector may miss the voltage heading while retaining the
        # neighbouring Hz/rpm/kW/A headings and their leftmost numeric column.
        if {r["field"] for r in row} >= {"frequencia", "rpm", "kw", "corrente"}:
            leftmost = row[0]
            if leftmost["field"] == "frequencia" and "tensao" not in fields:
                gap = row[1]["x"] - leftmost["x"]
                row.insert(0, {"field": "tensao", "x": leftmost["x"] - 1.6 * gap,
                               "y": leftmost["y"], "height": leftmost["height"], "text": "V"})
        min_y = max(word["y"] for word in row) + h * .15
        candidates = []
        for field, head in [(r["field"], r) for r in row]:
            # The first data row sits immediately beneath the headings.
            below = [w for w in words if min_y < w["y"] < min_y + h * 3.5
                     and abs(w["x"] - head["x"]) < max(h * 1.5, 0.49 *
                            min((abs(head["x"] - other["x"]) for other in row
                                 if other is not head), default=h * 4))
                     and head is min(row, key=lambda other: abs(other["x"] - w["x"]))]
            below.sort(key=lambda word: (word["y"], abs(word["x"] - head["x"])))
            for word in below:
                value = parse_number(field, word["text"])
                if value is not None:
                    candidates.append((field, value, word["y"]))
        if len(candidates) >= 3:
            possible_rows = []
            for anchor_y in sorted({item[2] for item in candidates}):
                near = sorted((item for item in candidates if abs(item[2] - anchor_y) < h * .65),
                              key=lambda item: (abs(item[2] - anchor_y), item[2]))
                selected = {}
                for field, value, y in near:
                    selected.setdefault(field, (value, y))
                possible_rows.append((len(selected), anchor_y,
                                      [(field, value) for field, (value, _) in selected.items()]))
            _, first, same_row = min(possible_rows, key=lambda item: (-item[0], item[1]))
            all_row_numbers = sorted({float(w["text"]) for w in words
                                      if abs(w["y"] - first) < h * .95
                                      and re.fullmatch(r"\d+", w["text"])})
            is_numbered_template = (len(all_row_numbers) >= 4 and
                                    all_row_numbers == list(range(int(min(all_row_numbers)),
                                                                  int(min(all_row_numbers)) + len(all_row_numbers))))
            simple_voltage_row = (len(same_row) == 2 and
                                  {name for name, _ in same_row} == {"tensao", "frequencia"})
            if (len(same_row) >= 3 or simple_voltage_row) and not is_numbered_template:
                first_values = dict(same_row)
                tables.append((len(first_values), min_y, first_values, row, words, h, first))
    if not tables:
        return {}
    tables.sort(key=lambda item: (-item[0], item[1]))
    _, _, first_values, headings, words, h, first = tables[0]
    # Recover variants only when a printed table has a clear row for each
    # voltage and current. One row is otherwise enough for the default value.
    if "tensao" not in first_values or "corrente" not in first_values:
        return first_values
    columns = {}
    for field in ("tensao", "corrente", "frequencia"):
        head = next((item for item in headings if item["field"] == field), None)
        if head is None:
            continue
        columns[field] = sorted((w for w in words if first - h * .7 <= w["y"] <= first + h * 7
                                 and abs(w["x"] - head["x"]) < max(h * 1.5, .49 *
                                     min((abs(head["x"] - other["x"]) for other in headings
                                          if other is not head), default=h * 4))
                                 and head is min(headings, key=lambda other: abs(other["x"] - w["x"]))
                                 and parse_number(field, w["text"]) is not None), key=lambda w: w["y"])
    voltage = columns.get("tensao", [])
    amperage = columns.get("corrente", [])
    frequency = columns.get("frequencia", [])
    if len(voltage) < 2:
        return first_values
    amperage = amperage[:len(voltage)]
    if len(voltage) != len(amperage):
        return first_values
    aligned = all(abs(v["y"] - a["y"]) < h * .75 for v, a in zip(voltage, amperage))
    distinct = len({parse_number("tensao", w["text"]) for w in voltage}) > 1
    same_frequency = len(frequency) >= 2 and parse_number("frequencia", frequency[0]["text"]) == parse_number("frequencia", frequency[1]["text"])
    if aligned and distinct and (len(voltage) >= 3 or same_frequency):
        for field, values in (("tensao", voltage), ("corrente", amperage)):
            first_values[field] = "/".join(parse_number(field, w["text"]) for w in values)
    return first_values


