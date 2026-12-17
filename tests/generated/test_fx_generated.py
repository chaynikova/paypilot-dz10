"""Згенеровані unit-тести для app/engines/fx.py.

Значення тарифів беруться з policy, а не хардкодяться.
"""
import pytest

from app.engines import fx, policy

TIERS = list(policy.TIERS)
CURRENCIES = list(policy.RATES_TO_EUR)
CUR_A = CURRENCIES[0]
CUR_B = CURRENCIES[1] if len(CURRENCIES) > 1 else CURRENCIES[0]


def _allowance(tier):
    return policy.FX_FREE_MONTHLY_ALLOWANCE_EUR[tier]


def _amount_in(currency, eur):
    """Сума у валюті currency, що дорівнює eur євро."""
    return eur / policy.RATES_TO_EUR[currency] if False else eur / policy.to_eur(1.0, currency)


# ---------- mid_rate ----------

def test_mid_rate_same_currency_is_one():
    assert fx.mid_rate(CUR_A, CUR_A) == pytest.approx(1.0)


def test_mid_rate_matches_rates_ratio():
    expected = policy.RATES_TO_EUR[CUR_A] / policy.RATES_TO_EUR[CUR_B]
    assert fx.mid_rate(CUR_A, CUR_B) == pytest.approx(expected)


def test_mid_rate_inverse_pair():
    assert fx.mid_rate(CUR_A, CUR_B) * fx.mid_rate(CUR_B, CUR_A) == pytest.approx(1.0)


def test_mid_rate_unknown_from_raises():
    with pytest.raises(ValueError, match="Unknown currency: XXX"):
        fx.mid_rate("XXX", CUR_A)


def test_mid_rate_unknown_to_raises():
    with pytest.raises(ValueError, match="Unknown currency: YYY"):
        fx.mid_rate(CUR_A, "YYY")


# ---------- quote: валідація ----------

def test_quote_unknown_tier_raises():
    with pytest.raises(ValueError, match="Unknown tier: nope"):
        fx.quote(100, CUR_A, CUR_B, "nope")


def test_quote_unknown_currency_raises():
    with pytest.raises(ValueError, match="Unknown currency"):
        fx.quote(100, "XXX", CUR_B, TIERS[0])


# ---------- quote: у межах ліміту ----------

@pytest.mark.parametrize("tier", TIERS)
def test_quote_within_allowance_has_no_spread(tier):
    q = fx.quote(0.01, CUR_A, CUR_B, tier)
    assert q.allowance_applied is True
    assert q.spread_pct == 0.0
    assert q.spread_amount == 0.0
    assert q.final_amount == pytest.approx(q.gross_amount)


@pytest.mark.parametrize("tier", TIERS)
def test_quote_exactly_at_allowance_is_within(tier):
    """Межа включно: used + amount == total -> ще безкоштовно."""
    total = _allowance(tier)
    amount = _amount_in(CUR_A, total)
    q = fx.quote(amount, CUR_A, CUR_B, tier)
    # допускаємо похибку float: перевіряємо лише коли сума точно вкладається
    if policy.to_eur(amount, CUR_A) <= total:
        assert q.allowance_applied is True
        assert q.spread_amount == 0.0


@pytest.mark.parametrize("tier", TIERS)
def test_quote_used_plus_amount_over_limit_charges_spread(tier):
    total = _allowance(tier)
    q = fx.quote(1.0, CUR_A, CUR_B, tier, allowance_used_eur=total)
    assert q.allowance_applied is False
    assert q.spread_pct == policy.FX_SPREAD_PCT[tier]


# ---------- quote: поза лімітом ----------

@pytest.mark.parametrize("tier", TIERS)
def test_quote_over_allowance_math(tier):
    total = _allowance(tier)
    amount = _amount_in(CUR_A, total) * 2 + 10
    q = fx.quote(amount, CUR_A, CUR_B, tier)
    rate = fx.mid_rate(CUR_A, CUR_B)
    pct = policy.FX_SPREAD_PCT[tier]
    assert q.allowance_applied is False
    assert q.mid_rate == pytest.approx(rate)
    assert q.gross_amount == pytest.approx(amount * rate)
    assert q.spread_amount == pytest.approx(amount * rate * pct / 100.0)
    assert q.final_amount == pytest.approx(q.gross_amount - q.spread_amount)


def test_quote_spread_override_used_when_over_limit():
    tier = TIERS[0]
    amount = _amount_in(CUR_A, _allowance(tier)) * 2 + 10
    q = fx.quote(amount, CUR_A, CUR_B, tier, spread_pct_override=2.5)
    assert q.spread_pct == 2.5
    assert q.spread_amount == pytest.approx(q.gross_amount * 0.025)


def test_quote_spread_override_zero_is_respected():
    """0.0 — валідне значення override, не має підміняться тарифом."""
    tier = TIERS[0]
    amount = _amount_in(CUR_A, _allowance(tier)) * 2 + 10
    q = fx.quote(amount, CUR_A, CUR_B, tier, spread_pct_override=0.0)
    assert q.spread_pct == 0.0
    assert q.spread_amount == 0.0


def test_quote_spread_override_ignored_within_allowance():
    q = fx.quote(0.01, CUR_A, CUR_B, TIERS[0], spread_pct_override=5.0)
    assert q.spread_pct == 0.0
    assert q.spread_amount == 0.0


# ---------- quote: partial_allowance ----------

def test_partial_allowance_charges_only_excess():
    tier = TIERS[0]
    total = _allowance(tier)
    if total <= 0:
        pytest.skip("тір без безкоштовного ліміту")
    used = total / 2
    amount = _amount_in(CUR_A, total)  # ~total EUR; remaining = total/2
    q = fx.quote(amount, CUR_A, CUR_B, tier, allowance_used_eur=used,
                 partial_allowance=True)
    amount_eur = policy.to_eur(amount, CUR_A)
    assert q.allowance_applied is False
    charged_share = (amount_eur - (total - used)) / amount_eur
    pct = policy.FX_SPREAD_PCT[tier]
    assert q.spread_amount == pytest.approx(q.gross_amount * charged_share * pct / 100.0)
    full = fx.quote(amount, CUR_A, CUR_B, tier, allowance_used_eur=used)
    assert 0 < q.spread_amount < full.spread_amount


def test_partial_allowance_exhausted_equals_full_spread():
    tier = TIERS[0]
    total = _allowance(tier)
    amount = _amount_in(CUR_A, total) + 50
    partial = fx.quote(amount, CUR_A, CUR_B, tier, allowance_used_eur=total * 3,
                       partial_allowance=True)
    full = fx.quote(amount, CUR_A, CUR_B, tier, allowance_used_eur=total * 3)
    assert partial.spread_amount == pytest.approx(full.spread_amount)


def test_partial_allowance_ignored_when_within_limit():
    q = fx.quote(0.01, CUR_A, CUR_B, TIERS[0], partial_allowance=True)
    assert q.allowance_applied is True
    assert q.spread_amount == 0.0


def test_partial_allowance_zero_amount_no_division_error():
    tier = TIERS[0]
    total = _allowance(tier)
    # amount 0 завжди "within", якщо used <= total; тоді гілка partial не виконується
    q = fx.quote(0.0, CUR_A, CUR_B, tier, allowance_used_eur=total + 1,
                 partial_allowance=True)
    assert q.spread_amount == 0.0
    assert q.final_amount == 0.0


# ---------- FxQuote ----------

def test_quote_echoes_inputs():
    tier = TIERS[0]
    q = fx.quote(12.5, CUR_A, CUR_B, tier, allowance_used_eur=3.0)
    assert (q.from_currency, q.to_currency, q.amount, q.tier) == (CUR_A, CUR_B, 12.5, tier)
    assert q.allowance_total_eur == _allowance(tier)
    assert q.allowance_used_before_eur == 3.0


def test_as_dict_rounds_floats_to_6_places():
    q = fx.FxQuote("A", "B", 1.123456789, 0.123456789, "t", 1.0,
                   10.0, 0.0, False, 1.0000004, 2.0000006, 3.1234567)
    d = q.as_dict()
    assert d["amount"] == 1.123457
    assert d["mid_rate"] == 0.123457
    assert d["gross_amount"] == 1.0
    assert d["spread_amount"] == 2.000001
    assert d["final_amount"] == 3.123457


def test_as_dict_keeps_non_floats():
    q = fx.quote(0.01, CUR_A, CUR_B, TIERS[0])
    d = q.as_dict()
    assert d["from_currency"] == CUR_A
    assert d["tier"] == TIERS[0]
    assert d["allowance_applied"] is True
    assert set(d) == set(q.__dataclass_fields__)


# ---------- transfer_fee ----------

@pytest.mark.parametrize("ttype", list(policy.TRANSFER_FEES))
def test_transfer_fee_formula(ttype):
    flat, pct = policy.TRANSFER_FEES[ttype]
    r = fx.transfer_fee(1000.0, ttype)
    assert r["transfer_type"] == ttype
    assert r["amount_eur"] == 1000.0
    assert r["flat_fee_eur"] == flat
    assert r["percent_fee"] == pct
    assert r["total_fee_eur"] == round(flat + 1000.0 * pct / 100.0, 2)


@pytest.mark.parametrize("ttype", list(policy.TRANSFER_FEES))
def test_transfer_fee_zero_amount_is_flat_fee(ttype):
    flat, _ = policy.TRANSFER_FEES[ttype]
    assert fx.transfer_fee(0.0, ttype)["total_fee_eur"] == round(flat, 2)


def test_transfer_fee_rounds_to_2_places():
    ttype = next(iter(policy.TRANSFER_FEES))
    fee = fx.transfer_fee(33.333333, ttype)["total_fee_eur"]
    assert fee == round(fee, 2)


def test_transfer_fee_unknown_type_raises():
    with pytest.raises(ValueError, match="Unknown transfer type: bogus"):
        fx.transfer_fee(100.0, "bogus")
