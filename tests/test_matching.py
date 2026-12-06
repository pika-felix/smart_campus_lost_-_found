from lostfound import matching
from lostfound.baseline import BM25

LOST = {"category": "wallet", "description": "black wallet with student ID",
        "color": "black", "place": "library", "event_time": "2026-10-05T14:00"}


def found(**kw):
    base = {"category": "wallet", "description": "dark leather card holder",
            "color": "dark", "place": "Main library", "event_time": "2026-10-05T16:00"}
    base.update(kw)
    return base


def test_score_range_and_reasons():
    m = matching.score_pair(LOST, found())
    assert 0 <= m.score <= 100
    assert m.score >= 70
    assert any("same category" in r for r in m.reasons)
    assert any("Main library" in r for r in m.reasons)


def test_synonyms_bridge_different_words():
    # "wallet" and "card holder" share no keyword but are the same concept.
    s, reason = matching.check_description(LOST, found())
    assert s > 0.3 and "wallet" in reason


def test_missing_place_is_skipped_not_penalised():
    with_place = matching.score_pair(LOST, found())
    no_place = matching.score_pair(LOST, found(place=""))
    wrong_place = matching.score_pair(LOST, found(place="Gym"))
    assert no_place.parts["place"] is None
    assert any("not compared: place" in r for r in no_place.reasons)
    assert wrong_place.score < no_place.score <= with_place.score


def test_found_before_lost_scores_low():
    early = matching.score_pair(LOST, found(event_time="2026-10-01T09:00"))
    assert early.found_before_lost
    assert early.score <= matching.IMPOSSIBLE_TIME_CAP
    assert "found before it was reported lost" in early.reasons


def test_small_time_grace():
    # Lost time is a guess: found 1h "before" is still plausible.
    m = matching.score_pair(LOST, found(event_time="2026-10-05T13:00"))
    assert not m.found_before_lost and m.score > 50


def test_color_family():
    s, _ = matching.check_color({"color": "navy"}, {"color": "dark blue"})
    assert s == 0.7
    s, _ = matching.check_color({"color": "red"}, {"color": "white"})
    assert s == 0.0


def test_rank_orders_best_first():
    cands = [dict(found(category="keys", description="keys", color="red"), id=1),
             dict(found(), id=2)]
    ranked = matching.rank(LOST, cands)
    assert ranked[0][0]["id"] == 2


def test_no_information():
    m = matching.score_pair({"category": "other"}, {"category": "other"})
    assert m.score == 0


def test_bm25_baseline_runs():
    docs = [dict(found(), id="a"), {"id": "b", "description": "black wallet"}]
    assert BM25(docs).rank(LOST)[0][0]["id"] == "b"


# ---------------- Korean / mixed-language matching ----------------

def test_korean_words_split_and_particles_removed():
    assert matching.words("검은지갑을 도서관에서 잃어버렸습니다") == ["검은", "지갑", "도서관"]
    assert matching.words("폰을 찾아요") == ["폰"]


def test_korean_synonyms_map_to_same_concepts_as_english():
    assert "#wallet" in matching.concepts("카드지갑") and "#wallet" in matching.concepts("card holder")
    assert "#earbuds" in matching.concepts("에어팟") and "#earbuds" in matching.concepts("airpods")
    assert "#laptop" in matching.concepts("노트북")  # Korean 노트북 = laptop, not notebook


def test_korean_colors_and_places():
    assert matching.check_color({"color": "검정색"}, {"color": "black"})[0] == 1.0
    assert matching.check_color({"color": "남색"}, {"color": "blue"})[0] == 0.7
    assert matching.resolve_place("중앙도서관 2층") == "library"
    assert matching.resolve_place("학관 1층") == "student_union"


def test_korean_lost_report_matches_english_found_report():
    lost_ko = {"category": "wallet", "description": "검은 가죽 지갑, 학생증 들어있음",
               "color": "검정", "place": "중앙도서관", "event_time": "2026-10-05T14:00"}
    good = matching.score_pair(lost_ko, found())
    other = matching.score_pair(lost_ko, found(category="bottle", description="green water bottle",
                                               color="green", place="gym"))
    assert good.score >= 70 and good.score - other.score > 40
