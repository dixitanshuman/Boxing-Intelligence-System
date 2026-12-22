"""Rules of the cleaning step, on small made-up examples. Run: python -m pytest -q"""
import datetime as dt

import pytest

from cleaning import placings, sheets
from cleaning.bouts import bout_number, category, clean_name, event_date, explain_judges
from cleaning.common import name_key
from cleaning.identity import birth_years, dob_conflict, weight_strain
from cleaning.names import name_confidence


def bout(i, red, blue, winner, **extra):
    return dict(dict(bout_id=str(i), bout_no=str(i), bout_date="2026-01-01", competition_id="1", red_athlete_id=red, blue_athlete_id=blue,
                     winner=winner, method="WP", round=""), **extra)


@pytest.mark.parametrize("a, b", [("HOODA Minakshi", "Minakshi Hooda"), ("SACHIN Sachin", "Sachin"), ("POOJA RANI Pooja Rani", "Pooja Rani")])
def test_same_name_in_another_layout(a, b):
    assert name_key(a) == name_key(b)


@pytest.mark.parametrize("a, b, same", [
    ("PREETI", "PRITI", True), ("SIMRANJIT KAUR", "SIMRANJEET KAUR", True), ("GORISH", "GORISH PUJANI", True), ("SAROJBALA", "SAROJ BALA", True),
    ("ANJALI", "ANJANI", False), ("AMIT KUMAR", "SUMIT KUMAR", False), ("SAKSHI CHAUDHARY", "SAKSHI WAGHIRE", False)])
def test_fifty_percent_rule(a, b, same):
    assert (name_confidence(name_key(a), name_key(b)) > 0.5) == same


def test_birth_evidence():
    assert birth_years("Elite", "Nationals", 2022) == (1981, 2003)
    assert birth_years("Youth U19", "India: National School Games U19 Female", 2023) == (2004, 2010)
    assert dob_conflict("2002-05-19", "2005-08-13") and not dob_conflict("2002-05-19", "2012-05-19")


@pytest.mark.parametrize("label, number", [("1    102 Minimum (46-48kg)", "102"), ("74 Prelims - Round of 16", "74"), ("", "")])
def test_bout_number(label, number):
    assert bout_number(label) == number


def test_category():
    comp = dict(age_level="Elite", gender="Men and Women")
    assert category("7 106 Middleweight (W70kg)", comp)[:2] == ("F", "70kg")
    assert category("Men's (+92kg) SAT 30 NOV", comp)[:2] == ("M", "92+kg")


def test_misprinted_year():
    assert event_date(dt.date(2015, 5, 12), "2025-05") == dt.date(2025, 5, 12)


def test_clean_name_drops_seed():
    assert clean_name("KUMAR  Naveen 2") == "KUMAR Naveen"


def test_judges_cards():
    cards = {f"j{i}_{s}": v for i in range(1, 6) for s, v in (("red", "28"), ("blue", "29"))}
    row = dict(cards, method="WP", winner="B", score_red="0", score_blue="5")
    assert explain_judges(row) == ""
    assert explain_judges(dict(row, winner="R", score_red="5", score_blue="0")) == "unexplained"


def test_bracket_without_official_places():
    group = [bout(1, "a", "b", "R"), bout(2, "c", "d", "B"), bout(3, "a", "d", "B")]
    rounds, kind = placings.bracket(group, {})
    assert (rounds, kind) == ({"1": "SF", "2": "SF", "3": "F"}, "knockout")
    for b in group:
        b["round"] = rounds[b["bout_id"]]
    assert placings.places_from_rounds(group) == {"d": 1, "a": 2, "b": 3, "c": 3}


def test_missing_rounds_do_not_promote_a_beaten_boxer():
    # gold, silver and both bronzes are known, and x is none of them: losing to the champion was not a semifinal
    rounds, kind = placings.bracket([bout(1, "gold", "x", "R")], {"gold": 1, "silver": 2, "b1": 3, "b2": 3}, [1, 2, 3, 3])
    assert (rounds, kind) == ({"1": "QF"}, "incomplete")


def test_bout_without_result_keeps_its_bracket():
    rounds, _ = placings.bracket([bout(1, "a", "b", ""), bout(2, "a", "c", "B")], {})
    assert rounds == {"1": "SF", "2": "F"}


def test_loser_who_boxes_on():
    assert [b["bout_id"] for b in placings.loser_went_on([bout(1, "a", "b", "R"), bout(2, "b", "c", "R")])] == ["1"]


FINALS = """
                 WED 15 JUL 2026
   8    107 Light Heavyweight (W75kg)     GOLD     ANAND Asha                  IND    BLUE     WP       5:0
                                          SILVER   ROSSI Carla                 ITA
   9    108 Super Heavyweight (90+kg)     GOLD     LEE Min                     KOR    RED      RSC      R1 1:38
                                          SILVER   SILVA Joao                  BRA
"""


def test_finals_table():
    first, second = sheets.read_finals(FINALS)
    assert (first["red"], first["blue"], first["winner"], first["score"], first["date"]) == ("ROSSI Carla", "ANAND Asha", "B", (5, 0), dt.date(2026, 7, 15))
    assert (second["method"], second["stop"], second["score"]) == ("RSC", (1, "1:38"), None)


@pytest.mark.parametrize("text", [
    "(54kg)      GOLD    AAA Bbb    IND\n    SILVER    CCC Ddd    UZB\n(57kg)     GOLD    EEE Fff    KAZ",
    "Men (54kg)\n    GOLD    AAA Bbb    IND\n    SILVER    CCC Ddd    UZB\nMen (57kg)\n    GOLD    EEE Fff    KAZ",
    "    GOLD    AAA Bbb    IND\n(54kg)    SILVER    CCC Ddd    UZB\n    GOLD    EEE Fff    KAZ\n(57kg)    SILVER    GGG Hhh    UZB"])
def test_medal_list_layouts(text):
    weight = {m["name"]: "54" if "54" in m["category"] else "57" for m in sheets.read_medals(text)}
    assert (weight["AAA Bbb"], weight["CCC Ddd"], weight["EEE Fff"]) == ("54", "54", "57")


def test_weight_changes():
    day = dt.date(2024, 1, 1)
    move = lambda age, w1, w2, years: weight_strain((day, w1, age, False), (day + dt.timedelta(days=int(365 * years)), w2, age, False))
    assert move("Elite", 54, 57, 1) < 1 < move("Elite", 54, 65, 1)  # an adult does not gain 11 kg in a year
    assert move("Sub-junior U15", 40, 48, 1) < 1 < move("Sub-junior U15", 40, 60, 1)
