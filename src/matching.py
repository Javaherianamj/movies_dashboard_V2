from difflib import SequenceMatcher

CONFIDENCE_THRESHOLD = 0.72
POPULARITY_TIEBREAK_MARGIN = 0.03


def normalize_title(title):
    return title.strip().lower()


def title_similarity(a, b):
    return SequenceMatcher(None, normalize_title(a), normalize_title(b)).ratio()


def _candidate_score(query_title, candidate):
    title_score = title_similarity(query_title, candidate.get("title", ""))
    original_title_score = title_similarity(query_title, candidate.get("original_title", ""))
    return max(title_score, original_title_score)


def pick_best_candidate(query_title, candidates):
    if not candidates:
        return None, 0.0

    scored = [(_candidate_score(query_title, c), c) for c in candidates]
    best_score = max(score for score, _ in scored)

    # Among candidates within POPULARITY_TIEBREAK_MARGIN of the best score,
    # prefer the more popular/well-known title (TMDB search often returns
    # obscure same-titled entries ahead of the well-known one).
    contenders = [(score, c) for score, c in scored if best_score - score <= POPULARITY_TIEBREAK_MARGIN]
    contenders.sort(key=lambda pair: pair[1].get("popularity", pair[1].get("vote_count", 0)), reverse=True)

    winning_score, winner = contenders[0]
    return winner, best_score
