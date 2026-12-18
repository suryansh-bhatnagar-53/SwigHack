"""Bill split tests (services/bill_split.py): pure maths, no server needed."""
import random
from fractions import Fraction

from app.services.bill_split import Dish, round_half_up, split_bill

RIYA, ARJUN, KABIR, MEERA = 1, 2, 3, 4  # user ids; Riya is the host


def bill(dishes, members=(RIYA, ARJUN, KABIR), host=RIYA, delivery=30, platform=6, gst=5):
    return split_bill(dishes, list(members), host, delivery, platform, gst)


def lines_in_paise(b) -> int:
    """Item total + delivery + platform + GST + Rounding, as the bill shows them."""
    return (b.item_total + b.delivery_fee + b.platform_fee) * 100 + b.gst_paise + b.rounding_paise


def test_the_worked_example_from_the_docstring():
    b = bill([Dish(109, RIYA, [RIYA, ARJUN, KABIR]), Dish(89, ARJUN)])
    assert b.item_total == 198
    assert b.gst_paise == 990  # 5% of ₹198 = ₹9.90, to the paisa
    assert b.rounding_paise == 10  # ₹243.90 -> ₹244
    assert b.total == 244
    assert b.shares[ARJUN].pays == 154
    assert b.shares[KABIR].pays == 44
    assert b.shares[RIYA].pays == 46  # the host covers the rounding
    assert b.shares[RIYA].exact == b.shares[KABIR].exact  # same food, same exact share


def test_personal_dishes_go_to_whoever_added_them():
    b = bill([Dish(200, ARJUN), Dish(100, KABIR)], members=(RIYA, ARJUN, KABIR))
    assert b.shares[ARJUN].food == 200
    assert b.shares[KABIR].food == 100
    assert b.shares[RIYA].food == 0


def test_a_shared_dish_is_split_equally_among_the_chosen_people_only():
    b = bill([Dish(100, RIYA, [RIYA, KABIR])])
    assert b.shares[RIYA].food == 50
    assert b.shares[KABIR].food == 50
    assert b.shares[ARJUN].food == 0  # not chosen, so not charged


def test_fees_and_gst_follow_each_persons_share_of_the_food():
    b = bill([Dish(300, ARJUN), Dish(100, KABIR)], members=(RIYA, ARJUN, KABIR))
    # Arjun ate 3/4 of the food, so he carries 3/4 of the fees + GST.
    assert b.shares[ARJUN].extras == 3 * b.shares[KABIR].extras
    assert b.shares[ARJUN].extras + b.shares[KABIR].extras == 36 + Fraction(20)  # fees ₹36 + GST ₹20


def test_a_member_who_added_nothing_pays_nothing():
    b = bill([Dish(150, RIYA), Dish(99, ARJUN)])
    assert b.shares[KABIR].pays == 0


def test_members_round_down_and_the_host_pays_the_rest():
    b = bill([Dish(100, ARJUN, [RIYA, ARJUN, KABIR])])  # ₹100 three ways: 33.33 each
    for member in (ARJUN, KABIR):
        assert b.shares[member].pays <= b.shares[member].exact < b.shares[member].pays + 1
    assert b.shares[RIYA].pays >= b.shares[RIYA].exact


def test_rounding_is_to_the_nearest_rupee_and_half_goes_up():
    assert round_half_up(Fraction(24349, 100)) == 243
    assert round_half_up(Fraction(24350, 100)) == 244
    # ₹190 of food: GST ₹9.50, exact total ₹235.50 -> ₹236, Rounding +₹0.50
    b = bill([Dish(190, RIYA)])
    assert (b.gst_paise, b.rounding_paise, b.total) == (950, 50, 236)


def test_the_host_alone_pays_everything_in_a_solo_cart():
    b = bill([Dish(249, RIYA)], members=(RIYA,))
    assert b.shares[RIYA].pays == b.total


def test_shares_and_lines_always_add_up_for_hundreds_of_random_carts():
    rng = random.Random(42)  # fixed seed: the same "random" carts on every laptop
    for _ in range(500):
        members = [RIYA, ARJUN, KABIR, MEERA][: rng.randint(1, 4)]
        dishes = []
        for _ in range(rng.randint(1, 8)):
            adder = rng.choice(members)
            shared = rng.sample(members, rng.randint(1, len(members))) if rng.random() < 0.4 else []
            if shared and adder not in shared:
                shared.append(adder)  # the adder is always in their own split
            dishes.append(Dish(rng.randint(29, 399) * rng.randint(1, 3), adder, shared))
        b = bill(dishes, members=members, gst=rng.choice([5, 12, 18]))

        assert sum(s.pays for s in b.shares.values()) == b.total  # shares add up to the total
        assert lines_in_paise(b) == b.total * 100  # the bill's lines add up to the total
        assert b.gst_paise * 100 == b.item_total * b.gst_percent * 100  # GST is exactly gst% of food
        assert -50 < b.rounding_paise <= 50  # rounding is less than a rupee either way
        assert sum(s.exact for s in b.shares.values()) == b.item_total + 36 + Fraction(b.gst_paise, 100)
        for user_id, share in b.shares.items():
            if user_id != RIYA:
                assert 0 <= share.pays <= share.exact  # members never pay more than their exact share
        # The host absorbs all the rounding: the total's (under 50 paise either way) plus each
        # member's rounding down (under ₹1 each).
        host_rounding = b.shares[RIYA].pays - b.shares[RIYA].exact
        assert Fraction(-1, 2) < host_rounding <= len(members) - 1 + Fraction(1, 2)
