"""The bill and who pays what (Phase 5). Pure maths: no database, no web. Owner: Person C.

The bill's lines (decided 18 Dec):
    Item total        sum of the dishes (whole rupees)
    Delivery fee      DELIVERY_FEE from .env
    Platform fee      PLATFORM_FEE from .env
    GST               GST_PERCENT of the FOOD only, to the paisa (5% of ₹198 = ₹9.90)
    Rounding          whatever makes the lines add up to a whole-rupee total (between −₹0.49 and +₹0.50)
    Total             the exact total rounded once, to the nearest rupee

Who pays what:
- Each person's food = their own dishes + an equal part of every dish shared with them.
- Fees + GST are shared in proportion to each person's food (eat more, pay more of the fees).
- All of that is exact maths with fractions (₹109 / 3 stays exactly 109/3).
- Rounded ONCE at the end: every member's share is rounded DOWN to whole rupees, and the host
  pays the rest of the total. So the shares always add up to the total, no member ever pays
  more than their exact share, and the host's share absorbs all the rounding (usually the host
  pays a rupee or two extra; if the total itself rounded down, up to 49 paise less).

Worked example (Riya hosts; Riya shares Chole Kulche ₹109 three ways; Arjun has Aloo Paratha ₹89):
    Item total ₹198 · Delivery ₹30 · Platform ₹6 · GST ₹9.90 · Rounding +₹0.10 · Total ₹244
    Food:   Riya 36.33 · Arjun 125.33 · Kabir 36.33          (fees + GST = ₹45.90, shared by food)
    Exact:  Riya 44.76 · Arjun 154.39 · Kabir 44.76          (adds up to ₹243.90)
    Pays:   Arjun ₹154 · Kabir ₹44 (rounded down) · Riya ₹244 − 198 = ₹46 (covers ₹1.24 of rounding)
"""
from dataclasses import dataclass, field
from fractions import Fraction
from math import floor


@dataclass
class Dish:
    """One cart line, as the bill needs it."""

    line_total: int  # price × quantity, whole rupees
    added_by: int  # user id
    shared_with: list[int] = field(default_factory=list)  # user ids splitting it; empty = only the adder


@dataclass
class Share:
    food: Fraction  # their dishes + their part of shared dishes (rupees, exact)
    extras: Fraction  # their part of the fees + GST (rupees, exact)
    pays: int  # what they actually pay, whole rupees

    @property
    def exact(self) -> Fraction:
        return self.food + self.extras


@dataclass
class BillMaths:
    item_total: int
    delivery_fee: int
    platform_fee: int
    gst_percent: int
    gst_paise: int  # always exactly gst_percent% of item_total, in paise
    rounding_paise: int  # the "Rounding" line, in paise (can be negative)
    total: int  # whole rupees: the lines above add up to exactly this
    shares: dict[int, Share]  # user id -> share


def round_half_up(amount: Fraction) -> int:
    """Nearest whole number; exactly half goes up (243.50 -> 244). Python's round() would go to even."""
    return floor(amount + Fraction(1, 2))


def to_paise(rupees: Fraction) -> int:
    """For showing an exact amount to the paisa (e.g. a share of ₹44.756... -> 4476 paise)."""
    return round_half_up(rupees * 100)


def split_bill(
    dishes: list[Dish],
    member_ids: list[int],
    host_id: int,
    delivery_fee: int,
    platform_fee: int,
    gst_percent: int,
) -> BillMaths:
    # 1. Each person's food, exactly.
    food = {user_id: Fraction(0) for user_id in member_ids}
    for dish in dishes:
        people = dish.shared_with or [dish.added_by]
        part = Fraction(dish.line_total, len(people))
        for user_id in people:
            food[user_id] = food.get(user_id, Fraction(0)) + part

    # 2. The bill's lines. GST on whole rupees is always a whole number of paise.
    item_total = sum(dish.line_total for dish in dishes)
    gst = Fraction(item_total * gst_percent, 100)
    fees = delivery_fee + platform_fee
    exact_total = item_total + fees + gst
    total = round_half_up(exact_total)  # rounded once
    gst_paise = int(gst * 100)
    rounding_paise = total * 100 - (item_total + fees) * 100 - gst_paise

    # 3. Fees + GST shared in proportion to food (all to the host if there's no food at all).
    extras_total = fees + gst
    shares = {}
    for user_id, their_food in food.items():
        if item_total:
            extras = extras_total * their_food / item_total
        else:
            extras = extras_total if user_id == host_id else Fraction(0)
        shares[user_id] = Share(food=their_food, extras=extras, pays=0)

    # 4. Round once: members round down, the host pays whatever is left of the total.
    for user_id, share in shares.items():
        if user_id != host_id:
            share.pays = floor(share.exact)
    shares[host_id].pays = total - sum(s.pays for uid, s in shares.items() if uid != host_id)

    return BillMaths(
        item_total=item_total,
        delivery_fee=delivery_fee,
        platform_fee=platform_fee,
        gst_percent=gst_percent,
        gst_paise=gst_paise,
        rounding_paise=rounding_paise,
        total=total,
        shares=shares,
    )
