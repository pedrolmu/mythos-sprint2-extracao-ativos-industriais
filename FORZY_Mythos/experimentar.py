"""Extract fields from neighbouring OCR blocks."""

import re
from collections import defaultdict

import VC_S4_analise as base

LABELS = {
    "hp": r"H\.?P\.?",
    "kw": r"K\.?W\.?",
    "rpm": r"R\.?P\.?M\.?|R/MIN|MIN[-/'⁻]?[¹1]?",
    "tensao": r"VOLTS?|VAC|V(?:\s*[ΔDY]?[ /]*Y)?",
    "corrente": r"AMPS?\.?|AMPERES|A(?:\s*[ΔDY]?[ /]*Y)?",
    "frequencia": r"HERTZ|HZ|CYC(?:LES)?\.?",
}
NUMERIC = r"\d+(?:[.,]\d+)?(?:\s*[/;–-]\s*\d+(?:[.,]\d+)?)*"
CANONICAL = {"tensao": "V", "corrente": "A", "frequencia": "HZ"}


def parse_number(field, block):
    block = re.sub(r"\s+", " ", block.upper()).strip()
    block = re.sub(r"^[ΔDY]\s+", "", block) if field == "tensao" else block
    block = re.sub(r"\s*V\s*/?\s*[ΔDY]?\s*$", "", block) if field == "tensao" else block
    block = re.sub(r"\s+[ΔDY]$", "", block) if field == "tensao" else block
    if field == "hp" and re.fullmatch(r"[1-9]/(?:2|4|8|16|32)", block):
        numerator, denominator = map(int, block.split("/"))
        if numerator < denominator:
            return base.normalizar_campo(field, str(numerator / denominator))
    return base.normalizar_candidato(field, block)


def extract_label_pair(field, block):
    match = re.match(rf"^(?:{LABELS[field]})\s*[:=. ]*\s*({NUMERIC})(?![\d.,/–-])", block.upper())
    if match:
        return parse_number(field, match[1])
    return None


def table_candidates(blocks):
    """Pair runs of column headings with the first complete numeric row."""
    out = defaultdict(set)
    for i in range(len(blocks)):
        labels = []
        cursor = i
        while cursor < len(blocks) and cursor - i < 9:
            heading = next((k for k, pat in LABELS.items()
                            if re.fullmatch(pat, blocks[cursor].strip().upper())), None)
            if not heading or heading in labels:
                break
            labels.append(heading)
            cursor += 1
        if len(labels) < 3:
            continue
        values = []
        while cursor < len(blocks) and len(values) < len(labels) + 2:
            value = blocks[cursor].strip()
            if re.fullmatch(r"[ΔDY]", value):
                cursor += 1
                continue
            if re.fullmatch(rf"{NUMERIC}(?:\s+[ΔDY])?", value, re.I):
                values.append(value)
                cursor += 1
                continue
            break
        if len(values) < len(labels):
            continue
        row = values[:len(labels)]
        parsed = [(field, parse_number(field, value)) for field, value in zip(labels, row)]
        if all(value is not None for _, value in parsed):
            for field, value in parsed:
                out[field].add(value)
    return out


def extract(blocks, initial):
    result = initial.copy()
    upper = [re.sub(r"\s+", " ", b.strip().upper()) for b in blocks if b.strip()]
    pairs = defaultdict(set)
    for i, block in enumerate(upper):
        for field in LABELS:
            matched = extract_label_pair(field, block)
            if matched:
                pairs[field].add(matched)
            if re.fullmatch(LABELS[field], block) and i + 1 < len(upper):
                matched = parse_number(field, upper[i + 1])
                if matched:
                    pairs[field].add(matched)
    tables = table_candidates(upper)

    # A compact notation on some plates gives the two powers together.
    for block in upper:
        match = re.search(rf"\bH\.?P\.?\s*\(?\s*K\.?W\.?\s*\)?\s*({NUMERIC})\s*\(\s*({NUMERIC})\s*\)", block)
        if match:
            hp, kw = parse_number("hp", match[1]), parse_number("kw", match[2])
            if hp and kw:
                pairs["hp"].add(hp)
                pairs["kw"].add(kw)

    for field in LABELS:
        if len(tables[field]) == 1:
            result[field] = next(iter(tables[field]))
        elif len(pairs[field]) == 1:
            result[field] = next(iter(pairs[field]))
        elif result[field] is not None and result[field] not in pairs[field] and pairs[field]:
            result[field] = None

    # Model and catalog are different fields on some plates. TYPE is usable when
    # it is followed by one unambiguous alphanumeric value.
    model = set()
    types = set()
    for i, block in enumerate(upper):
        match = re.fullmatch(r"(?:MODEL(?:O)?|CAT(?:ALOG)?|TYPE|TIPO)\s*(?:NO\.?|N[°º]|#)?\s*[:#.]?\s*([A-Z0-9][A-Z0-9/._ -]{1,45})", block)
        if match:
            (types if re.match("^(?:TYPE|TIPO)", block) else model).add(match[1].strip())
        elif re.fullmatch(r"(?:MODEL(?:O)?|CAT(?:ALOG)?|TYPE|TIPO)\s*(?:NO\.?|N[°º]|#)?\s*[:#.]?", block) and i + 1 < len(upper):
            (types if re.match("^(?:TYPE|TIPO)", block) else model).add(upper[i + 1])
    model = {m for m in model if re.search(r"\d", m) and len(m) >= 3}
    if not model:
        for block in upper:
            match = re.fullmatch(r"(?:3[-~ ]?MOT\.?|MOTOR)\s*(?:NR\s*[:#.]?\s*)?([A-Z0-9][A-Z0-9/._ -]{3,35})", block)
            if match and re.search(r"\d", match[1]):
                model.add(match[1])
    types = {m for m in types if re.search(r"\w", m) and len(m) >= 6}
    if len(model) == 1:
        candidate = model.pop()
        if result["modelo"] is None or base.normalizar_campo("modelo", candidate).startswith(
            base.normalizar_campo("modelo", result["modelo"])
        ):
            result["modelo"] = candidate
    elif not model and len(types) == 1:
        result["modelo"] = types.pop()

    # Some plates name the manufacturer in two consecutive OCR blocks.
    if result["fabricante"] is None:
        brands = {**base.MARCAS,
                  "busck": r"BUSCK", "nerimotori": r"NERIMOTORI",
                  "fuxing": r"FUXING", "seva": r"SEVA",
                  "boilermaker": r"BOILERMAKER", "tatung": r"TATUNG",
                  "motors-and-drives-international": r"MOTORS\s*&\s*DRIVES\s+INTERNATIONAL"}
        for block in upper:
            brand = next((name for name, pattern in brands.items()
                          if re.search(rf"(?<!\w)(?:{pattern})(?!\w)", block)), None)
            if brand:
                result["fabricante"] = brand
                break
    if result["fabricante"] is None:
        for i, block in enumerate(upper[:-1]):
            if block == "MANUFACTURED BY:" and re.fullmatch(r"[A-Z][A-Z ]{3,35}", upper[i + 1]):
                result["fabricante"] = upper[i + 1].lower().replace(" ", "-")
                break
    return result


