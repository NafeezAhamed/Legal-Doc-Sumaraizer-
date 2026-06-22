import re

def calculate_trust(original: str, summary: str, translation: str, simplified: str):
    """
    Returns (score, label, color).
    score: int 0-5
    label: 'High', 'Medium', 'Low'
    color: 'green', 'yellow', 'red'
    """
    score = 0

    # 1. Summary is shorter than original (at least 40% shorter)
    original_words = original.split()
    summary_words = summary.split()
    if summary_words and len(summary_words) < len(original_words) * 0.6:
        score += 1

    # 2. Key legal terms from original appear in summary
    legal_terms = set(re.findall(r'\b(shall|liable|penalty|fine|section|act)\b', original.lower()))
    summary_lower = summary.lower()
    if any(term in summary_lower for term in legal_terms):
        score += 1

    # 3. Translation length is reasonable compared to summary (0.8x – 2.5x)
    trans_words = translation.split()
    summary_word_count = len(summary_words) or 1
    if 0.8 <= len(trans_words) / summary_word_count <= 2.5:
        score += 1

    # 4. Simplified is shorter than translation
    if simplified and len(simplified.split()) < len(trans_words):
        score += 1

    # 5. All three outputs exist
    if summary and translation and simplified:
        score += 1

    if score >= 4:
        return score, 'High', 'green'
    elif score >= 2:
        return score, 'Medium', 'yellow'
    else:
        return score, 'Low', 'red'