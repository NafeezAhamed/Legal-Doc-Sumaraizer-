import csv
import os
import re
from django.conf import settings

_CACHE = None

def _load_acts():
    global _CACHE
    if _CACHE is None:
        path = os.path.join(settings.BASE_DIR, 'dataset', 'Bangladesh Legal Acts Dataset.csv')
        with open(path, encoding='utf-8') as f:
            _CACHE = list(csv.DictReader(f))
    return _CACHE

def find_related_laws(text: str):
    acts = _load_acts()

    # 1. Find act name hints (e.g., "Penal Code 1860", "Companies Act")
    hints = re.findall(r'([A-Z][a-z]+ (?:Act|Code|Ordinance|Law|Order)\s*\d{0,4})', text)

    results = []

    # 2. Match hints against act_title
    for hint in hints:
        hint_lower = hint.lower()
        for row in acts:
            if hint_lower in row.get('act_title', '').lower():
                results.append(row)

    # 3. Fallback: keyword overlap if no hints found
    if not results:
        words = set(text.lower().split())
        for row in acts:
            title_words = set(row.get('act_title', '').lower().split())
            if len(words & title_words) >= 2:
                results.append(row)

    # 4. Remove duplicates, keep at most 5
    seen = set()
    unique = []
    for r in results:
        key = r.get('act_title', '') + r.get('section', '')[:30]
        if key not in seen:
            seen.add(key)
            unique.append(r)
        if len(unique) >= 5:
            break
    return unique