"""What the creatures and peoples are called.

The world is an eastern one: spirit veins, sects, demons and yaoguai, on top of the wildlife and the peoples of
Dwarf Fortress. The keys in ``fauna`` and ``races`` are older than that and never change, because saved games,
pictures and the tables of behaviour go by them; whatever a player reads goes through ``called``.

    called("orc")        # "horned yaoguai"
    about("orc")         # "a squat brute with one horn and an iron club"
    folk("dane")         # "fox yao", for one member of a people

The monsters are those of Chinese myth and of xianxia, none of them purely Japanese. The names come from old folklore only: none from living novels or games, no real people as a monster, and nobody
who is worshipped today as a foe.
"""
from __future__ import annotations

# species -> (name, what it is; empty where the name says it)
CREATURES: dict[str, tuple[str, str]] = {
    "bubbly_slime": ("marsh slime", ""),
    "bushwacker": ("greenwood bandit", ""),
    "orc": ("horned yaoguai", "a squat brute with one horn and an iron club"),
    "creeping_crud": ("grave mould", ""),
    "creeping_coin": ("coin spirits", "old coins that woke up"),
    "gas_cloud": ("miasma", ""),
    "vorpal_bunny": ("moon hare", ""),
    "wererat": ("rat yaoguai", "a beast that learned to take human shape"),
    "shade": ("wandering ghost", ""),
    "medusalizard": ("feiyi", "a winged snake, omen of drought"),
    "grave_mist": ("yin mist", "the cold breath of old graves"),
    "gaze_hound": ("tiangou", "a heavenly dog that bites the moon"),
    "spirit": ("hungry ghost", ""),
    "murphys_ghost": ("lost-way ghost", "it leads travellers in circles until they drop"),
    "dragon_puppy": ("young jiao", "a hornless water dragon, not yet grown"),
    "were_bear": ("bear yaoguai", "a beast that learned to take human shape"),
    "gargoyle": ("chiwen", "a roof-ridge beast that has left its roof"),
    "nightstalker": ("painted skin", "a ghost wearing a human face"),
    "weretiger": ("tiger yaoguai", "a beast that learned to take human shape"),
    "wyvern": ("teng snake", "a wingless snake that flies on mist"),
    "bleeb": ("shuihu", "a water tiger with the scales of a fish"),
    "ogre_lord": ("mountain demon king", "every bandit peak and every cave bows to one"),
    "gorgon": ("fei", "a plague ox with one eye and the tail of a snake"),
    "chimera": ("taotie", "all mouth and hunger, one of the Four Perils"),
    "lifestealer": ("wuchang", "one of the black and white soul takers"),
    "vampire": ("flying jiangshi", "an old hopping corpse that drains qi"),
    "gas_dragon": ("miasma jiao", "a swamp dragon with poisonous breath"),
    "will_o_wisp": ("ghost fire", "a flame without warmth, seen over graves"),
    "fire_giant": ("kuafu giant", "of the giants who chased the sun"),
    "frost_giant": ("frost rakshasa", "a man-eating demon of the ice"),
    "lesser_demon": ("rakshasa", "a man-eating demon with tusks"),
    "earth_giant": ("longbo giant", "of the giants who fished up the turtles that carried islands"),
    "poison_giant": ("plague rakshasa", "a man-eating demon of the swamps"),
    "dragon_zombie": ("bone dragon", ""),
    "fire_dragon": ("red dragon", "long, whiskered and wingless"),
    "vampire_lord": ("hanba", "a drought demon in the form of a corpse"),
    "flack": ("hundun", "chaos itself: no face, six legs, four wings"),
    "greater_demon": ("heavenly demon", "a demon that tempts cultivators"),
    "maelific": ("ghost king", ""),
    "noxious_slime": ("shirou", "a lump of flesh with eyes that grows back when cut"),
    "picus": ("zhen", "a bird with poisonous feathers"),
    "seeker": ("yellow weasel", "an old weasel that has learned to bewitch"),
    "hogar": ("boar yaoguai", "a beast that learned to take human shape"),
    "depth_dweller": ("shrimp soldier", "a foot soldier of the Dragon King"),
    "apus": ("yayu", "a swift man-eating beast"),
    "rynjin": ("crab general", "an officer of the Dragon King"),
    "swallower": ("bashe", "a snake that swallows elephants"),
    "defender": ("bronze guardian", ""),
    "savant_guard": ("puppet guard", "a puppet moved by an array"),
    "psi_shark": ("spirit shark", ""),
    "dark_crusader": ("ghost soldier", ""),
    "fire_elemental": ("fire spirit", ""),
    "golem": ("terracotta warrior", "a clay soldier from the tomb of an emperor"),
    "savant_trooper": ("puppet soldier", "a puppet moved by an array"),
    "savant_henchman": ("puppet captain", "a puppet that leads others"),
    "lesser_devil": ("horse-face", "a horse-headed warden of hell"),
    "juggernaut": ("siege puppet", ""),
    "lava_lord": ("lava king", ""),
    "death_lord": ("judge of the dead", "an official of the underworld with brush and ledger"),
    "pixie": ("flower sprite", ""),
    "satyr": ("xingxing", "an ape that knows your name and loves wine"),
    "unicorn": ("qilin", "a gentle, scaled deer with the head of a dragon"),
    "harpy": ("guhuo bird", "a night bird that steals children"),
    "ogre": ("blue-faced demon", "a blue face, long fangs and a taste for travellers"),
    "troll": ("shanxiao", "a mountain demon with a painted face"),
    "sasquatch": ("yeren", "a wild man of the forests"),
    "griffon": ("qiongqi", "a winged tiger, one of the Four Perils"),
    "werewolf": ("wolf yaoguai", "a beast that learned to take human shape"),
    "minotaur": ("ox-head", "an ox-headed warden of hell"),
    "giant": ("fangfeng giant", "of the giants who came late to the emperor of the flood"),
    "cyclops": ("xingtian", "a giant without a head, his face on his chest"),
    "ettin": ("asura", "three faces and six arms"),
    "roc": ("peng", "a bird the size of a cloud"),
    "hydra": ("xiangliu", "a nine-headed serpent that poisons rivers"),
    "dragon": ("true dragon", "long, antlered, with a pearl under its chin"),
    "merperson": ("jiaoren", "sea folk whose tears are pearls"),
    "sea_serpent": ("sea jiao", ""),
    "sea_monster": ("kun", "a fish so large that nobody knows its length"),
    "cave_dragon": ("earth dragon", "a blind, long-bodied dragon"),
    "zombie": ("jiangshi", "a stiff, hopping corpse with a talisman on its brow"),
    "ghoul": ("wangliang", "a grave robber that eats the dead"),
    "phase_spider": ("flying centipede", "a centipede as long as a street"),
    "dread_widow": ("spider demoness", "a spider that takes a human shape and weaves silk halls"),
    "hive_tyrant": ("gu queen", "the last survivor of a jar of venomous things"),
    "tomb_mummy": ("armoured jiangshi", "a hopping corpse in burial armour"),
    "crypt_wraith": ("vengeful ghost", "a ghost bound by a grudge"),
    "ancient_lich": ("corpse immortal", "a cultivator who refused to die"),
    "bugbear": ("lesser yaoguai", "the foot soldier of every demon king"),
    "cave_troll": ("cave shanxiao", ""),
    "war_troll": ("war shanxiao", ""),
    "stone_troll": ("stone shanxiao", ""),
    "troll_berserker": ("raging shanxiao", ""),
    "troll_king": ("shanxiao king", ""),
    "drake_hatchling": ("jiao hatchling", "a newly hatched water dragon"),
    "draconian": ("dragon-blood guard", ""),
    "draconian_champion": ("dragon-blood champion", ""),
    "draconian_overlord": ("dragon-blood overlord", ""),
    "elder_wyrm": ("dragon king", "the ruler of a sea or a great river"),
    "fire_salamander": ("fire rat", "a rat whose fur does not burn"),
    "magma_basilisk": ("suanni", "a lion-like child of dragons that loves smoke"),
    "hell_hound": ("huodou", "a black dog that spits fire"),
    "magma_elemental": ("magma spirit", ""),
    "phoenix": ("bifang", "a one-legged crane that brings fires"),
    "ice_basilisk": ("ice toad", "a toad whose breath freezes"),
    "frost_elemental": ("frost spirit", ""),
    "ice_golem": ("ice warrior", ""),
    "frost_wraith": ("snow ghost", "a traveller who froze and still walks"),
    "frost_wyrm": ("frost dragon", "a white, long-bodied dragon"),
    "stone_basilisk": ("bixi", "a dragon tortoise that carries stone tablets"),
    "earth_elemental": ("earth spirit", ""),
    "crystal_golem": ("jade warrior", ""),
    "storm_harpy": ("thunder hawk", "a hawk that nests in thunderclouds"),
    "lightning_lizard": ("thunder beast", "a beast that rides the lightning"),
    "wind_elemental": ("wind spirit", ""),
    "thunder_basilisk": ("kui", "a one-legged ox with a voice like thunder"),
    "storm_elemental": ("storm spirit", ""),
    "storm_giant": ("thunder general", ""),
    "storm_dragon": ("yinglong", "a winged dragon that brings rain"),
    "ash_fiend": ("hell imp", ""),
    "horned_fiend": ("hell guard", ""),
    "pit_fiend": ("rakshasa lord", "a commander of rakshasas"),
    "demon_prince": ("demon sovereign", ""),
    "blackguard": ("rogue cultivator", ""),
    "fallen_knight": ("fallen sword hero", ""),
    "bandit_lord": ("demonic sect elder", ""),
}

# people -> (name of one member, what they are)
PEOPLES: dict[str, tuple[str, str]] = {
    "dwarf": ("dwarf", "Miners and smiths who live under the mountains, hard as stone and at home in the dark."),
    "elf": ("elf", "Long-lived people of the old forests, hard to harm by magic, who see by moonlight."),
    "human": ("human", "No bonus and no weakness. They choose how to train their body, learn more and may follow every Dao."),
    "yao": ("yao", "Beasts that took human shape. Their bloodline is awake and strong, but closes one Dao to them."),
    "half_dwarf": ("half-dwarf", "Human and dwarf. They see in the dark, learn like humans and wake the stone in them later."),
    "half_elf": ("half-elf", "Human and elf. They see by moonlight, learn like humans and wake the forest in them later."),
    "half_yao": ("half-yao", "Human and Yao. They learn like humans and wake their bloodline later."),
    "goblin": ("goblin", "Raiders of the cold and dry lands."),
    "kobold": ("kobold", "Small thieves from the caves."),
    "gnome": ("dokkaebi", "Goblins born from discarded tools, fond of tricks, wrestling and machines."),
    "hobbit": ("tanuki", "Raccoon dogs in human shape: farmers and traders who enjoy a full table."),
    "faerie": ("flower spirit", "Tiny winged spirits of old blossoms, frail and strong in magic."),
    "lizardman": ("kappa", "River folk with a shell and a dish of water on the head; no one wrestles better."),
    "dracon": ("dragon yao", "The court of the dragons, descendants of the Dragon Kings."),
    "felpurr": ("tiger yao", "The court of the tigers, quick, proud and awake at night."),
    "rawulf": ("wolf yao", "The court of the wolves, who hunt and live as one pack."),
    "mook": ("bai ze", "Great shaggy beasts who know every spirit by its name."),
    "trang": ("tsuchigumo", "Earth spiders under a queen, with four arms and a head for trade."),
    "umpani": ("niumo", "Ox demons in drilled regiments, who trust in armour and powder."),
    "rattkin": ("nezumi", "Rat people of the back alleys; whatever is missing, they can get it."),
    "munk": ("tengu", "Winged ascetics of the high temples."),
    "gorn": ("yaksha", "Fierce guardians of the forests, sworn to a king."),
    "dane": ("fox yao", "The court of the foxes, with up to nine tails, keepers of secrets and strong magic."),
    "helazoid": ("peng yao", "The court of the great birds on the high peaks, who fight with sky lances."),
    "trynnie": ("kodama", "Small tree spirits of the deep forest, shy and quick."),
    "rapax": ("oni", "Horned lords of fire and iron, at war with everyone."),
}


# what characters of saved games from before the bloodlines call themselves
OLDER_FOLK = {"dracon": "longren", "felpurr": "nekomata", "rawulf": "okami", "dane": "huli", "helazoid": "yumin"}


def called(species: str, aspect: str = "") -> str:
    """The name of a species within a sentence: "horned yaoguai", "wolf"; with an aspect "flame horned yaoguai"."""
    found = CREATURES.get(species)
    name = found[0] if found else species.replace("_", " ")
    return f"{aspect} {name}" if aspect else name


def about(species: str) -> str:
    """What a creature of legend is, in a few words; empty for those that need none."""
    return CREATURES.get(species, ("", ""))[1]


def folk(race: str) -> str:
    """One member of a people within a sentence: "dwarf", "flower spirit"."""
    found = PEOPLES.get(race)
    return found[0] if found else race.replace("_", " ")
