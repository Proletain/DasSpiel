"""Money formatting helpers.

Money is stored internally as copper.  Presentation uses the largest useful
gold/silver/copper units while preserving the exact value.
"""


def format_money(copper: int) -> str:
    """Format a copper amount as descending gold, silver and copper units."""
    sign = "-" if copper < 0 else ""
    remaining = abs(int(copper))
    gold, remaining = divmod(remaining, 10_000)
    silver, copper_part = divmod(remaining, 100)

    parts = []
    if gold:
        parts.append(f"{gold}金")
    if silver:
        parts.append(f"{silver}银")
    if copper_part or not parts:
        parts.append(f"{copper_part}铜")
    return sign + " ".join(parts)
