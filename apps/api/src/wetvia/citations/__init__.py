"""Pure checks on evidence selected from a bounded prompt."""


def verify_quote(passages: list[str], number: int, quote: str) -> bool:
    """IDs are one-based prompt positions. Do not repair or fuzzy-match quotes."""
    return (
        1 <= number <= len(passages) and len(quote.strip()) >= 20 and quote in passages[number - 1]
    )
