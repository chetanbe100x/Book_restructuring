"""High-confidence chemistry rules.

This module intentionally owns chemistry semantics only. Common Unicode,
Hindi, DOCX, and reporting behavior remains in the shared framework layer.
"""
from __future__ import annotations

import re


RULE_NAME = "chemistry"
ELEMENTS = {
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar",
    "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Kr",
    "Rb", "Sr", "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn", "Sb", "Te", "I", "Xe",
    "Cs", "Ba", "La", "Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu",
    "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg", "Tl", "Pb", "Bi", "Po", "At", "Rn", "Fr", "Ra",
    "Ac", "Th", "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf", "Es", "Fm", "Md", "No", "Lr", "Rf", "Db",
    "Sg", "Bh", "Hs", "Mt", "Ds", "Rg", "Cn", "Nh", "Fl", "Mc", "Lv", "Ts", "Og",
}
TOKEN_RE = re.compile(r"[A-Z][a-z]?|\d+|[().+\-·]|[xX]")
CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z][a-z]?|\d+|[().+\-·]|[xX])+(?![A-Za-z0-9])")

NORMALIZATION_RULES = {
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


def normalize_text(text: str) -> tuple[str, list[dict]]:
    changes = []
    result = text
    for raw, new in sorted(NORMALIZATION_RULES.items(), key=lambda item: len(item[0]), reverse=True):
        updated = re.sub(rf"(?<![A-Za-z]){re.escape(raw)}(?![A-Za-z0-9])", new, result)
        if updated != result:
            changes.append({"rule": raw, "before": result, "after": updated, "confidence": "high"})
            result = updated
    return result, changes


def chemistry_tokens(candidate: str) -> list[str] | None:
    tokens = TOKEN_RE.findall(candidate)
    if "".join(tokens) != candidate or not any(token in ELEMENTS for token in tokens):
        return None
    if not any(token.isdigit() for token in tokens) and not any(token in {"+", "-"} for token in tokens):
        return None
    return tokens


def charge_layout(tokens: list[str]) -> tuple[set[int], set[int]]:
    if not tokens or tokens[-1] not in {"+", "-"}:
        return set(), set()
    signs = {len(tokens) - 1}
    base = tokens[:-1]
    elements = [token for token in base if token in ELEMENTS]
    if len(elements) == 1 and base and base[-1].isdigit():
        return {len(base) - 1}, signs
    return set(), signs


def formula_specs(text: str) -> list[tuple[dict, int, int]]:
    specs = []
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
        charge_digits, charge_signs = charge_layout(tokens)
        for index, token_match in enumerate(TOKEN_RE.finditer(candidate)):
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


def audit(text: str, char_flags: list[tuple[bool, bool]]) -> tuple[list[dict], list[dict]]:
    errors, warnings = [], []
    specs = formula_specs(text)
    for spec, start, end in specs:
        if spec.get("subscript"):
            if any(index >= len(char_flags) or not char_flags[index][0] for index in range(start, end)):
                errors.append({"category": "chemistry-format", "message": f"Subscript missing near {text[start:end]!r}"})
        if spec.get("superscript"):
            if any(index >= len(char_flags) or not char_flags[index][1] for index in range(start, end)):
                errors.append({"category": "chemistry-format", "message": f"Superscript missing near {text[start:end]!r}"})
    for match in CANDIDATE_RE.finditer(text):
        if chemistry_tokens(match.group(0)) is not None and not any(start >= match.start() and end <= match.end() for _, start, end in specs):
            warnings.append({"category": "chemistry-review", "message": f"Unresolved chemistry candidate: {match.group(0)!r}"})
    return errors, warnings
