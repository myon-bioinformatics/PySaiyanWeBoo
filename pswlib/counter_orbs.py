"""Counter orbs: the attack and heal orbs a counter shows, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.counter_orbs``.
"""

from __future__ import annotations

from typing import Any

# --- Counter orb readout (kept for myon-bioinformatics.github.io/scripts/world.py) ------------------
COUNTER_ATTACK_ORBS = ("🔥", "💧", "🌳", "💡", "🔮")

COUNTER_HEAL_ORBS = ("❤️", "💚", "✨")

COUNTER_MAX_ORBS = 6

def _counter_int(value: Any, name: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    return value

def counter_effect(counter: int) -> dict[str, Any]:
    """The Puzzle & Dragons-style readout: positive counts deal damage, negative ones heal by their absolute value; at most six orbs are shown."""
    counter = _counter_int(counter, "counter")
    if counter == 0:
        return {"counter": 0, "amount": 0, "heal": False, "idle": True, "orbs": []}
    heal, amount = counter < 0, abs(counter)
    palette = COUNTER_HEAL_ORBS if heal else COUNTER_ATTACK_ORBS
    return {"counter": counter, "amount": amount, "heal": heal, "idle": False,
            "orbs": [palette[i % len(palette)] for i in range(min(max(amount, 1), COUNTER_MAX_ORBS))]}

def counter_label(counter: int) -> str:
    """The line under the orbs: ``💥 Damage 3``, ``💚 Heal 2`` or ``Orbs ready…`` at zero."""
    effect = counter_effect(counter)
    return "Orbs ready…" if effect["idle"] else (f"💚 Heal {effect['amount']}" if effect["heal"] else f"💥 Damage {effect['amount']}")
