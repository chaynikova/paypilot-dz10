"""Тести, переписані вручну з відхилених згенерованих (журнал рев'ю, розділ 5).
Очікувані числа взято з вимог (ліміти 500 / 1 000 / 5 000 EUR, спред 1.5 / 0.9 / 0.5 %), не з policy.
"""
import pytest

from app.engines import fx


# R-01 — переписано з G-10 (було: очікуваний спред із policy.FX_SPREAD_PCT)
@pytest.mark.parametrize("tier, limit, spread", [
    ("tier1", 500, 1.5),
    ("tier2", 1000, 0.9),
    ("tier3", 5000, 0.5),
])
def test_allowance_used_up_plus_one_eur_charges_tier_spread(tier, limit, spread):
    q = fx.quote(1, "EUR", "USD", tier, allowance_used_eur=limit)
    assert q.allowance_applied == False
    assert q.spread_pct == spread


# R-02 — переписано з G-09 (було: ліміт із policy і перевірки під if)
@pytest.mark.parametrize("tier, limit", [
    ("tier1", 500),
    ("tier2", 1000),
    ("tier3", 5000),
])
def test_exactly_at_tier_allowance_no_spread(tier, limit):
    q = fx.quote(limit, "EUR", "USD", tier)
    assert q.allowance_applied == True
    assert q.spread_pct == 0
    assert q.spread_amount == 0