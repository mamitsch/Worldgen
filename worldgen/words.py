"""Small words for the texts of the game: articles, plurals and counts."""
from __future__ import annotations


def a(noun: str) -> str:
    """ "an orc", "a wolf". """
    return f"{'an' if noun[:1].lower() in tuple('aeiou') else 'a'} {noun}"


def plural(name: str) -> str:
    """More than one of a creature or thing: "wolves", "harpies", "snowmen"."""
    if name.endswith(("man", "Man")):
        return name[:-2] + "en"
    if name.endswith("s"):
        return name
    if name.endswith(("x", "ch", "sh")):
        return name + "es"
    if name.endswith("y") and name[-2:-1] not in tuple("aeiou"):
        return name[:-1] + "ies"
    return name[:-1] + "ves" if name.endswith(("lf", "rf")) else name + "s"


def count(n: int, noun: str) -> str:
    """ "1 tile", "3 tiles". """
    return f"{n} {noun if n == 1 else plural(noun)}"
