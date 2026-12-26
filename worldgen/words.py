"""Small words for the texts of the game: articles, plurals and counts."""
from __future__ import annotations


def a(noun: str) -> str:
    """ "an orc", "a wolf". """
    return f"{'an' if noun[:1].lower() in tuple('aeiou') else 'a'} {noun}"


# names from the east, and others, that are the same for one and for many
_SAME = frozenset("""taotie shirou xingxing kun shuihu oni nuppeppo jiangshi kamaitachi satori zhen amanojaku enenra feiyi wangliang noppera-bo qilin tiangou yayu bashe
    shanxiao tengu suanni jiao chiwen qiongqi raiju bixi suiko fei nue wuchang kui rakshasa omukade xingtian daidarabotchi umibozu
    yuki-onna hanba hundun bifang jorogumo yinglong horse-face jiaoren miasma yaoguai yeren huodou onibi onryo peng xiangliu
    dokkaebi tanuki kappa longren nekomata okami ze tsuchigumo niumo nezumi yaksha huli yumin kodama""".split())


def plural(name: str) -> str:
    """More than one of a creature or thing: "wolves", "harpies", "snowmen"."""
    if name.rsplit(" ", 1)[-1].lower() in _SAME:
        return name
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


def listing(names: list[str]) -> str:
    """"Mei", "Mei and Bo", "Mei, Bo and Lan"."""
    return " and ".join(([", ".join(names[:-1])] if names[1:] else []) + names[-1:])
