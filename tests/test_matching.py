from src.matching import CONFIDENCE_THRESHOLD, pick_best_candidate, title_similarity


def test_identical_titles_score_one():
    assert title_similarity("Inception", "Inception") == 1.0


def test_typo_scores_above_threshold():
    # real typo observed in data/sandbox.csv
    assert title_similarity("Incpetion", "Inception") > CONFIDENCE_THRESHOLD


def test_unrelated_titles_score_low():
    assert title_similarity("Inception", "The Notebook") < CONFIDENCE_THRESHOLD


def test_pick_best_candidate_selects_correct_match():
    candidates = [
        {"title": "The Notebook", "original_title": "The Notebook", "popularity": 20},
        {"title": "Inception", "original_title": "Inception", "popularity": 90},
        {"title": "Incepcion (Fan Edit)", "original_title": "Incepcion (Fan Edit)", "popularity": 1},
    ]
    best, score = pick_best_candidate("Inception", candidates)
    assert best["title"] == "Inception"
    assert score == 1.0


def test_pick_best_candidate_empty_list():
    best, score = pick_best_candidate("Inception", [])
    assert best is None
    assert score == 0.0


def test_pick_best_candidate_popularity_tiebreak():
    # two exact-title matches (e.g. original + remake) tie on similarity;
    # the more popular/well-known one should win
    candidates = [
        {"title": "Total Recall", "original_title": "Total Recall", "popularity": 5},
        {"title": "Total Recall", "original_title": "Total Recall", "popularity": 95},
    ]
    best, score = pick_best_candidate("Total Recall", candidates)
    assert best["popularity"] == 95
