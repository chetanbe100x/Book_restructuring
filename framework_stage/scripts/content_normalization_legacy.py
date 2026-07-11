#!/usr/bin/env python3
"""Shared, conservative Unicode/Hindi/chemistry normalization helpers.

The manifest remains the source of truth. This module only applies
high-confidence corrections and records every automatic change so uncertain
content can be routed to review instead of being guessed.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import json
import re
from pathlib import Path
import unicodedata


LANGUAGE_CHUNK_RE = re.compile(r"[\u0900-\u097f]+|[A-Za-z]+|[^\u0900-\u097fA-Za-z]+")
TOKEN_RE = re.compile(r"[A-Z][a-z]?|\d+|[().+\-·]|[xX]")
CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z][a-z]?|\d+|[().+\-·]|[xX])+(?![A-Za-z0-9])")

ELEMENTS = {
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar",
    "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Kr",
    "Rb", "Sr", "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn", "Sb", "Te", "I", "Xe",
    "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu",
    "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg", "Tl", "Pb", "Bi", "Po", "At", "Rn", "Fr", "Ra",
    "Ac", "Th", "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf", "Es", "Fm", "Md", "No", "Lr", "Rf", "Db",
    "Sg", "Bh", "Hs", "Mt", "Ds", "Rg", "Cn", "Nh", "Fl", "Mc", "Lv", "Ts", "Og",
}

# These are deliberately small and high-confidence. Add new entries only
# when the before/after meaning is unambiguous and covered by a fixture.
LEGACY_HINDI_MAP = {
    "gsesVkbV": "बॉक्साइट",
    "ckDlkbV": "डोलोमाइट",
    "MksyksekbV": "हेमेटाइट",
    "vk;ju ikbjkbV": "आयरन पाइराइट",
    "ykbeLVksu": "लाइमस्टोन",
}

HINDI_REPLACEMENTS = {
    "उ°रीय": "उत्तरीय",
    "सल्पल्यूरकि": "सल्फ्यूरिक",
    "हाइड्रोकलोरकि": "हाइड्रोक्लोरिक",
    "पप्ट्टीरी": "पट्टी",
    "पपटीरी": "पट्टी",
    "सल्पफर": "सल्फर",
    "हाइड्राक्साइड": "हाइड्रॉक्साइड",
    "सामानयतः": "सामान्यतः",
    "निर्धारति": "निर्धारित",
    "परविर्तन": "परिवर्तन",
    "रकिस्थानों": "रिक्त स्थानों",
    "ताम्बे": "तांबे",
}

FORMULA_REPLACEMENTS = {
    "Al2O3.2H2O": "Al2O3·2H2O",
    "Al2O32H2O": "Al2O3·2H2O",
    "Al2O3.xH2O": "Al2O3·xH2O",
    "Fe2O3.xH2O": "Fe2O3·xH2O",
    "Fe3O4.xH2O": "Fe3O4·xH2O",
    "Fe2O3H2O": "Fe2O3·H2O",
    "Al2O3H2O": "Al2O3·H2O",
    "MgCO3. CaCO3": "MgCO3·CaCO3",
    "MgCO3.CaCO3": "MgCO3·CaCO3",
    "3Mg (s)": "3Mg(s)",
    "Mg3 N2": "Mg3N2",
    "Cl2 (g)": "Cl2(g)",
    "H2 O": "H2O",
    "Mg O2": "MgO2",
    "Mn O2": "MnO2",
    "NH4Cl(ag)": "NH4Cl(aq)",
    "NaCl(ag)": "NaCl(aq)",
    "NaOH(ag)": "NaOH(aq)",
    "NaOH aq": "NaOH(aq)",
}

MOJIBAKE_MARKERS = ("à¤", "Ã", "Â", "â")


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= char <= "\u097f" for char in text)


def chemistry_tokens(candidate: str) -> list[str] | None:
    tokens = TOKEN_RE.findall(candidate)
    if "".join(tokens) != candidate or not any(token in ELEMENTS for token in tokens):
        return None
    if not any(token.isdigit() for token in tokens) and not any(token in {"+", "-"} for token in tokens):
        return None
    return tokens


def charge_layout(tokens: list[str]) -> tuple[set[int], set[int]]:
    """Return charge digit/sign indexes without mistaking NH4+'s 4 for charge."""
    if not tokens or tokens[-1] not in {"+", "-"}:
        return set(), set()
    signs = {len(tokens) - 1}
    base = tokens[:-1]
    elements = [token for token in base if token in ELEMENTS]
    if len(elements) == 1 and base and base[-1].isdigit():
        return {len(base) - 1}, signs
    return set(), signs


def _replace_bound(text: str, raw: str, new: str) -> str:
    return re.sub(rf"(?<![A-Za-z]){re.escape(raw)}(?![A-Za-z0-9])", new, text)


def normalize_text(text: str, *, source_ids: list[str] | None = None, location: str = "", changes: list[dict] | None = None) -> str:
    original = text
    normalized = unicodedata.normalize("NFC", text)
    category = set()
    for raw, new in LEGACY_HINDI_MAP.items():
        normalized = normalized.replace(raw, new)
    for raw, new in HINDI_REPLACEMENTS.items():
        normalized = normalized.replace(raw, new)
    if normalized != text:
        category.add("unicode/hindi")

    for raw, new in sorted(FORMULA_REPLACEMENTS.items(), key=lambda item: len(item[0]), reverse=True):
        updated = _replace_bound(normalized, raw, new)
        if updated != normalized:
            category.add("chemistry formula/notation")
            normalized = updated

    if has_devanagari(normalized) or any(token in original for token in LEGACY_HINDI_MAP):
        updated = re.sub(r" +([।,;:?!])", r"\1", normalized)
        updated = re.sub(r"([।?!])(?=\S)", r"\1 ", updated)
        updated = updated.replace(":.", ":").replace("|", "।")
        if updated != normalized:
            category.add("hindi punctuation/spacing")
            normalized = updated

    if changes is not None and normalized != original:
        changes.append({
            "location": location,
            "source_ids": list(source_ids or []),
            "category": ", ".join(sorted(category)) or "unicode normalization",
            "before": original,
            "after": normalized,
            "confidence": "high",
        })
    return normalized


def _formula_specs(text: str) -> list[tuple[dict, int, int]]:
    specs: list[tuple[dict, int, int]] = []
    cursor = 0
    for match in CANDIDATE_RE.finditer(text):
        if match.start() > cursor:
            specs.append(({"text": text[cursor:match.start()]}, cursor, match.start()))
        candidate = match.group(0)
        tokens = chemistry_tokens(candidate)
        if tokens is None:
            specs.append(({"text": candidate}, match.start(), match.end()))
            cursor = match.end()
            continue
        token_matches = list(TOKEN_RE.finditer(candidate))
        charge_digits, charge_signs = charge_layout(tokens)
        for index, token_match in enumerate(token_matches):
            token = token_match.group(0)
            spec = {"text": token}
            if index in charge_digits or index in charge_signs:
                spec["superscript"] = True
            elif token.isdigit() and index > 0 and tokens[index - 1] not in {".", "·", "x", "X"}:
                spec["subscript"] = True
            specs.append((spec, match.start() + token_match.start(), match.start() + token_match.end()))
        cursor = match.end()
    if cursor < len(text):
        specs.append(({"text": text[cursor:]}, cursor, len(text)))
    return specs


def contains_formula_candidate(text: str) -> bool:
    return any(chemistry_tokens(match.group(0)) for match in CANDIDATE_RE.finditer(text))


def normalize_rich_runs(value: list[dict], *, source_ids: list[str] | None = None, location: str = "", changes: list[dict] | None = None) -> list[dict]:
    runs = [deepcopy(run) for run in value if isinstance(run, dict)]
    for index, run in enumerate(runs):
        run["text"] = normalize_text(str(run.get("text", "")), source_ids=source_ids, location=f"{location}/run {index + 1}", changes=changes)
    joined = "".join(str(run.get("text", "")) for run in runs)
    if not contains_formula_candidate(joined):
        return runs

    offsets = []
    cursor = 0
    for run in runs:
        text = str(run.get("text", ""))
        offsets.append((cursor, cursor + len(text), run))
        cursor += len(text)

    output = []
    for spec, start, _ in _formula_specs(joined):
        template = {}
        for left, right, run in offsets:
            if left <= start < max(right, left + 1):
                template = {key: deepcopy(val) for key, val in run.items() if key not in {"text", "subscript", "superscript"}}
                break
        template.update(spec)
        output.append(template)
    if output != runs and changes is not None:
        changes.append({
            "location": location,
            "source_ids": list(source_ids or []),
            "category": "chemistry rich-run formatting",
            "before": joined,
            "after": "".join(item.get("text", "") for item in output),
            "confidence": "high",
        })
    return output


def normalize_value(value, *, source_ids: list[str] | None = None, location: str = "", changes: list[dict] | None = None):
    if isinstance(value, str):
        normalized = normalize_text(value, source_ids=source_ids, location=location, changes=changes)
        if contains_formula_candidate(normalized):
            specs = _formula_specs(normalized)
            if any(spec.get("subscript") or spec.get("superscript") for spec, _, _ in specs):
                return [spec for spec, _, _ in specs]
        return normalized
    if isinstance(value, list) and all(isinstance(item, dict) for item in value):
        return normalize_rich_runs(value, source_ids=source_ids, location=location, changes=changes)
    return value


def normalize_manifest(manifest: dict) -> tuple[dict, list[dict]]:
    normalized = deepcopy(manifest)
    changes: list[dict] = []
    for section_index, section in enumerate(normalized.get("sections", []), start=1):
        source_ids = section.get("source_ids", [])
        base = f"section {section_index}"
        for key in ("text", "caption", "fallback"):
            if key in section:
                section[key] = normalize_value(section[key], source_ids=source_ids, location=f"{base}/{key}", changes=changes)
        if "runs" in section:
            section["runs"] = normalize_value(section["runs"], source_ids=source_ids, location=f"{base}/runs", changes=changes)
        for pair_index, pair in enumerate(section.get("pairs", []), start=1):
            pair_location = f"{base}/pair {pair_index}"
            if "text" in pair:
                pair["text"] = normalize_value(pair["text"], source_ids=source_ids, location=pair_location, changes=changes)
            if "runs" in pair:
                pair["runs"] = normalize_value(pair["runs"], source_ids=source_ids, location=pair_location, changes=changes)
        for row_index, row in enumerate(section.get("rows", []), start=1):
            for cell_index, cell in enumerate(row, start=1):
                row[cell_index - 1] = normalize_value(cell, source_ids=source_ids, location=f"{base}/row {row_index}/cell {cell_index}", changes=changes)
    return normalized, changes


def write_normalization_reports(book_dir: Path, book_name: str, changes: list[dict]) -> tuple[Path, Path]:
    work_path = book_dir / "work" / "normalization_report.json"
    review_path = book_dir / "review" / f"{book_name} - Correction Report.md"
    work_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.parent.mkdir(parents=True, exist_ok=True)
    work_path.write_text(json.dumps({"changes": changes, "count": len(changes)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts = Counter(change.get("category", "unknown") for change in changes)
    lines = [f"# {book_name} - Correction Report", "", "## Summary", "", f"- Automatic changes: {len(changes)}"]
    for category, count in sorted(counts.items()):
        lines.append(f"- {category}: {count}")
    lines.extend(["", "## Detailed Change Log", ""])
    for index, change in enumerate(changes, start=1):
        source_ids = ", ".join(change.get("source_ids", [])) or "not supplied"
        lines.extend([
            f"{index}. **{change.get('location', '')}** ({change.get('confidence', 'high')})",
            f"   - Source IDs: `{source_ids}`",
            f"   - Category: {change.get('category', '')}",
            f"   - Before: `{change.get('before', '')}`",
            f"   - After: `{change.get('after', '')}`",
            "",
        ])
    review_path.write_text("\n".join(lines), encoding="utf-8")
    return work_path, review_path
