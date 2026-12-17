"""AI Squad Mediator: PLACEHOLDER. The real version is Phase 6.7 (one LLM call, kept small).

Phase 6.7 plan:
    Input:  each member's budget, veg/non-veg preference and cravings (free text),
            the group deadline, and the candidate restaurants + menus that pass the
            time filter (services/time_filter.py).
    Output: 2-3 suggested carts: restaurant, items per member, per-person cost, and
            why it fits. The host taps "Use this" to fill the group cart; members can
            still edit it afterwards.
    Config: LLM provider/model/key come from .env. No key set -> the button stays disabled.

Hard rule: the AI only SUGGESTS. It never places orders and never touches payments.
"""


def suggest_group_cart(members, constraints):
    """Return suggested group carts. Not built yet, so it returns NotImplemented."""
    return NotImplemented
