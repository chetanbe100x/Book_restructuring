"""Registry for opt-in subject-specific rules."""
from __future__ import annotations

from importlib import import_module


SUBJECT_MODULES = {
    "chemistry": "subject_rules.chemistry",
}


def normalize_subject_names(subjects) -> list[str]:
    if subjects is None:
        return []
    if isinstance(subjects, str):
        subjects = [subjects]
    names = []
    for subject in subjects:
        name = str(subject).strip().lower().replace(" ", "_")
        if name and name not in names:
            names.append(name)
    return names


def get_subject_rules(subjects=None) -> dict[str, object]:
    rules = {}
    for name in normalize_subject_names(subjects):
        module_name = SUBJECT_MODULES.get(name)
        if module_name is None:
            raise ValueError(f"Unknown subject rule {name!r}; add subject_rules/{name}.py and register it in SUBJECT_MODULES.")
        rules[name] = import_module(module_name)
    return rules
