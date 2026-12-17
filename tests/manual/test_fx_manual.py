"""Ручний baseline L11 (крок 1). Пишіть тести тут, асистента не відкривайте.

Модуль під тестом: app/engines/fx.py — функція fx.quote(...).
Очікувані значення беріть із таблиці тарифів app/engines/policy.py,
а не з виводу самої функції.

    fx.quote(amount, from_currency, to_currency, tier, allowance_used_eur=0.0)
    tier: "tier1" | "tier2" | "tier3"
    повертає FxQuote: spread_pct, allowance_applied, gross_amount,
                      spread_amount, final_amount, ...
"""
import pytest

from app.engines import fx

def test_tier3_within_allowance_no_spread():
    q = fx.quote(3200, "EUR", "USD", "tier3")
    assert q.allowance_applied == True
    assert q.spread_pct == 0

def test_tier3_above_allowance_spread_0_5():
    q = fx.quote(5200, "EUR", "USD", "tier3")
    assert q.allowance_applied == False
    assert q.spread_pct == 0.5

def test_tier2_exactly_at_allowance_no_spread():
    q = fx.quote(1000, "EUR", "USD", "tier2")
    assert q.allowance_applied == True
    assert q.spread_pct == 0

def test_tier2_above_allowance_spread_0_9():
    q = fx.quote(1400, "EUR", "USD", "tier2")
    assert q.allowance_applied == False
    assert q.spread_pct == 0.9

def test_tier2_above_allowance_final_amount():
    q = fx.quote(1400, "EUR", "USD", "tier2")
    assert q.gross_amount == pytest.approx(1400 / 0.92)
    assert q.final_amount == pytest.approx(1400 / 0.92 * (1 - 0.009))

def test_tier1_above_allowance_spread_1_5():
    q = fx.quote(800, "USD", "EUR", "tier1")
    assert q.allowance_applied == False
    assert q.spread_pct == 1.5

def test_tier2_usd_within_allowance_in_eur_no_spread():
    q = fx.quote(1050, "USD", "EUR", "tier2")
    assert q.allowance_applied == True
    assert q.spread_pct == 0
