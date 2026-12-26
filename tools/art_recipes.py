"""Which picture stands for what: creatures, items, plants, dungeon furniture and the figures of the party.

A recipe is a list of layers joined by " + ". A layer is the name of a tile in the Dungeon Crawl set (the end of its
path is enough, a leading "2010/" asks for the older release) or "draw/<name>" for an animal of ``art_beasts``,
followed by changes: ``tint=rrggbb`` recolours, ``gray`` takes the colour out, ``light=1.3`` and ``dark=0.7`` change
the brightness, ``alpha=0.6`` makes it thin, ``x=`` and ``y=`` move it, ``big=1.2`` enlarges it, ``flip`` mirrors it.
"""
from __future__ import annotations


def _table(text: str) -> dict[str, str]:
    out = {}
    for line in text.strip().splitlines():
        if line.strip() and not line.startswith("#"):
            key, recipe = line.split(None, 1)
            assert key not in out, key
            out[key] = recipe.strip()
    return out


CREATURES = _table("""
# --- animals the tile set has; the others are drawn, see art_beasts.BEASTS
wolf              animals/wolf
black_bear        animals/black_bear
grizzly_bear      animals/polar_bear:tint=8a5a34
polar_bear        animals/polar_bear
elephant          animals/elephant
desert_tortoise   2010/animals/alligator_snapping_turtle:tint=b09058
rattlesnake       animals/adder:tint=b08c58
gila_monster      2010/animals/gila_monster
python            animals/ball_python
snapping_turtle   animals/snapping_turtle
giant_toad        2010/animals/giant_toad
alligator         UNUSED/monsters/alligator_baby:dark=0.9
saltwater_crocodile  UNUSED/monsters/alligator_baby:tint=8a8c50
yak               animals/yak:tint=6a4c34
raven             UNUSED/monsters/raven
sea_turtle        animals/snapping_turtle:tint=4a9080
bull_shark        aquatic/shark:tint=8c8c90
great_white_shark aquatic/shark
cap_hopper        fungi_plants/wandering_mushroom:tint=8a5aa0
giant_rat         draw/large_rat:dark=0.8:big=1.2
giant_olm         animals/giant_newt:tint=e8c0b8
cave_crocodile    UNUSED/monsters/alligator_baby:tint=d8d4cc
blind_cave_bear   animals/polar_bear:tint=c8bcb0
attack_dog        UNUSED/monsters/war_dog
killer_wolf       animals/wolf:tint=5a3c3c
thunder_bat       animals/bat:tint=5c8cd8:light=1.3
# --- giant beasts
giant_hare        draw/hare:big=1.35
giant_badger      draw/badger:big=1.25
giant_wild_boar   draw/wild_boar:big=1.2
giant_wolf        animals/wolf:tint=6a6a78:big=1.1
giant_moose       draw/moose:dark=0.75
giant_rattlesnake animals/anaconda:tint=b08c58
giant_desert_scorpion  animals/scorpion:tint=d0a048
giant_python      animals/anaconda
giant_jaguar      draw/jaguar:big=1.15
giant_alligator   UNUSED/monsters/alligator_baby:big=1.25:dark=0.85
giant_grizzly_bear  animals/polar_bear:tint=6a4024
giant_lion        draw/lion:big=1.15
giant_tiger       draw/tiger:big=1.1
giant_polar_bear  animals/polar_bear:light=1.15
giant_elephant    animals/elephant_dire
giant_eagle       draw/eagle:big=1.25
giant_vulture     draw/vulture:big=1.2
giant_bat         mon/vault/gigabat
# --- animal people
python_man        mon/guardian_serpent:tint=a88040
alligator_man     draco/draco-base-green + player/hand1/spear_two
tiger_man         demons/rakshasa
scorpion_man      mon/formicid:tint=c08838
eagle_man         mon/tengu_reaver:tint=d8d0c0
# --- humanoids
kobold            mon/kobold
merperson         mon/merfolk_water
plump_helmet_man  fungi_plants/wandering_mushroom:tint=9c4ca8
troglodyte        mon/hobgoblin:tint=8a8060
gorlak            vault/deformed_orc:tint=a09060
amphibian_man     unique/prince_ribbit
serpent_man       mon/naga_warrior:tint=5c9c58
orc               mon/orc
rynjin            mon/merfolk_impaler_water
goblin            mon/goblin
hobgoblin         mon/hobgoblin
goblin_wolf_rider spriggan/spriggan_rider:tint=7c9c4c
bugbear           mon/gnoll:tint=8a5a30
hobgoblin_captain mon/hobgoblin:light=1.25:big=1.2
goblin_warlord    mon/orc_knight:tint=8c9c50
kobold_trapper    mon/big_kobold
kobold_dragonguard  mon/kobold:tint=c04c3c:big=1.15
draconian         draco/draco-base-brown + draco/draco-job-monk
draconian_champion  draco/draco-base-red + draco/draco-job-knight
draconian_overlord  draco/draco-base-black + draco/draco-job-zealot
# --- monsters
pixie             panlord/demon_wings_butterfly_small:tint=b8a8f8 + player/base/elf_f + player/body/dress_green + player/hair/fem_yellow
satyr             mon/satyr
harpy             mon/harpy
ice_wolf          animals/wolf:tint=a0d0f0:light=1.2
foul_blendec      abyss/ancient_zyme
strangler         fungi_plants/vine_stalker
grimeling         undead/bog_body
blizzard_man      demons/ice_devil
nightwing         vault/megabat:tint=4c4468
ogre              mon/ogre
troll             mon/deep_troll:tint=5c8c48
yeti              mon/iron_troll:tint=e0e8f0
sasquatch         mon/iron_troll:tint=7a5030
griffon           mon/griffon
werewolf          demons/hell_beast:tint=6c625c
minotaur          player/base/minotaur_brown1_m + player/body/leather_heavy + player/hand1/battleaxe
giant             mon/hill_giant
cyclops           mon/cyclops
ettin             mon/ettin
roc               draw/eagle:big=1.4:tint=8a5a30
hydra             dragons/hydra4
sea_serpent       animals/sea_snake:big=1.15
sea_monster       aquatic/kraken_head
crundle           animals/iguana:tint=a08060
hungry_head       undead/flying_skull:tint=d0a888
reacher           mon/mutant_beast
pond_grabber      aquatic/swamp_worm
cave_floater      UNUSED/monsters/jellyfish:tint=c0a0d0
molemarian        draw/rodent_man:tint=5c5460
manera            animals/catoblepas
draltha           animals/death_yak:tint=9c7c50
green_devourer    demons/green_death
jabberer          demonspawn/monstrous
rutherer          mon/ettin:tint=8c7868
voracious_cave_crawler  UNUSED/monsters/spiny_worm
creeping_eye      eyes/giant_eyeball
flesh_ball        undead/macabre_mass
blood_man         demons/abomination_small1
fire_imp          demons/crimson_imp
magma_crab        animals/fire_crab
giant_cave_spider animals/spider:big=1.15
blind_cave_ogre   mon/ogre:tint=b8b0a8
forgotten_beast   demons/abomination_large6
creeping_coin     draw/coins
gas_cloud         nonliving/insubstantial_wisp:tint=9cc850:light=1.4
vorpal_bunny      draw/hare:tint=f8f4f4
huge_spider       animals/wolf_spider
wererat           draw/rodent_man:dark=0.65
boring_beetle     UNUSED/monsters/boring_beetle
dragon_fly        UNUSED/monsters/giant_firefly
giant_spider      animals/redback
medusalizard      animals/basilisk:tint=70a060
gaze_hound        animals/hell_hound:tint=70688c
were_bear         demons/hell_beast:tint=6a4024
gargoyle          player/base/gargoyle_m:light=1.35
weretiger         demons/orange_demon
bleeb             demons/ufetubus
ogre_lord         mon/ogre_mage
gorgon            mon/naga_mage:tint=6c9c70
chimera           mon/manticore
fire_giant        mon/fire_giant
frost_giant       mon/frost_giant
earth_giant       mon/stone_giant:tint=8c6c48
poison_giant      mon/hill_giant:tint=78a048
flack             eyes/great_orb_of_eyes
giant_roach       animals/giant_cockroach
picus             mon/hippogriff
seeker            mon/formicid
hogar             animals/elephant_slug
depth_dweller     abyss/tentacled_starspawn
apus              animals/caustic_shrike
swallower         animals/giant_leech
psi_shark         aquatic/shark:tint=a468c8
cave_troll        mon/moon_or_deep_troll:tint=8c8478
war_troll         mon/deep_troll_shaman:tint=8c5c48
stone_troll       mon/iron_troll:tint=8c8c8c
troll_berserker   UNUSED/monsters/deep_troll_berserker:tint=b04c3c
troll_king        mon/deep_troll_earth_mage:tint=6c8c3c
magma_lizard      animals/giant_newt:tint=f06020
fire_salamander   mon/salamander
magma_basilisk    animals/basilisk:tint=e05820
hell_hound        animals/hell_hound
ice_lizard        animals/giant_newt:tint=80c8f0
ice_basilisk      animals/basilisk:tint=80c0e8
stone_lizard      animals/iguana:gray
stone_basilisk    animals/basilisk:gray:light=1.2
storm_hawk        draw/peregrine_falcon:tint=70a8e8:big=1.2
storm_harpy       mon/harpy:tint=6088d8
lightning_lizard  animals/iguana:tint=e8d850
thunder_basilisk  animals/basilisk:tint=5c70d8
storm_giant       mon/titan
hell_leech        animals/giant_leech:tint=c02c20
# --- dragons
dragon            dragons/swamp_dragon
cave_dragon       dragons/shadow_dragon:tint=8c7868
dragon_puppy      UNUSED/monsters/forest_drake:big=0.8
wyvern            UNUSED/monsters/forest_drake:tint=8c6c48
gas_dragon        dragons/swamp_dragon:tint=a0b040
fire_dragon       player/transform/dragon_form_red
drake_hatchling   UNUSED/monsters/forest_drake:tint=d05838:big=0.8
elder_wyrm        dragons/golden_dragon
frost_wyrm        dragons/ice_dragon
storm_dragon      dragons/storm_dragon
# --- made things
bronze_colossus   nonliving/iron_golem:tint=c08840
gabbro_man        nonliving/iron_elemental:tint=5c6468
amethyst_man      nonliving/crystal_guardian:tint=a860d8
iron_man          nonliving/iron_elemental
defender          mon/vault_guard
savant_guard      mon/vault_sentinel
golem             2010/nonliving/stone_golem
savant_trooper    mon/ironbrand_convoker
savant_henchman   mon/vault_warden
juggernaut        mon/juggernaut
ice_golem         nonliving/crystal_guardian:tint=b0e0f8
clay_man          2010/nonliving/clay_golem
crystal_golem     nonliving/crystal_guardian
clockwork_beetle  animals/boulder_beetle:tint=c8a050
brass_hound       UNUSED/monsters/war_dog:tint=d0a040:light=1.2
brass_sentinel    nonliving/guardian_golem:tint=d8a848
war_engine        nonliving/spellforged_servitor:tint=b0683c
# --- elementals
fire_man          nonliving/fire_elemental
magma_man         demonspawn/infernal
will_o_wisp       undead/lost_soul:light=1.3
fire_elemental    nonliving/fire_vortex1
lava_lord         demons/balrug
magma_elemental   aquatic/lava_snake
phoenix           UNUSED/monsters/phoenix
magma_colossus    nonliving/iron_golem:tint=d84c20
frost_sprite      mon/water_nymph:tint=a8e0f8
frost_elemental   nonliving/air_elemental:tint=90d0f8
glacier_colossus  nonliving/iron_golem:tint=88c8f0:light=1.2
earth_elemental   nonliving/earth_elemental
stone_colossus    mon/stone_giant:light=1.15
spark_wisp        nonliving/ball_lightning
wind_elemental    nonliving/twister1
storm_elemental   nonliving/electric_golem
tempest_lord      demons/blizzard_demon
# --- the undead
zombie            undead/necrophage
skeleton          undead/skeletal_warrior
ghoul             undead/ghoul
bogeyman          undead/jiangshi
undead_kobold     mon/kobold:tint=98a088
rotting_corpse    UNUSED/monsters/rotting_hulk
shade             undead/shadow
grave_mist        UNUSED/monsters/vapour:tint=a8b8b0
spirit            undead/drowned_soul
murphys_ghost     undead/missing_ghost
nightstalker      undead/silent_spectre
lifestealer       undead/shadow_wraith
vampire           undead/vampire
dragon_zombie     undead/bone_dragon
vampire_lord      undead/vampire_knight
maelific          undead/eidolon
dark_crusader     mon/hell_knight
death_lord        mon/death_knight
bone_rat          draw/large_rat:tint=e8e4d4
tomb_mummy        player/base/mummy_m
crypt_wraith      undead/revenant
ancient_lich      undead/ancient_lich
frost_wraith      2010/undead/shadow_wraith:tint=80d0f8
# --- slimes
bubbly_slime      amorphous/azure_jelly:tint=60c868
creeping_crud     amorphous/ooze
noxious_slime     amorphous/jelly:tint=98b830
# --- outlaws
bushwacker        unique/ijyb_or_human + player/body/leather2 + player/head/hood_green + player/hand1/club
rogue             player/base/human_m + player/legs/pants_brown + player/boots/middle_brown + player/body/leather_heavy + player/head/bandana_ybrown + player/hand1/dagger
highwayman        player/base/human_m + player/cloak/black + player/legs/pants_black + player/boots/middle_brown + player/body/coat_black + player/head/hat_black + player/hand1/hand_crossbow
cutthroat         player/base/human_m + player/legs/pants_darkgreen + player/boots/middle_brown + player/body/leather_red + player/head/band_red + player/hand1/short_sword
renegade_soldier  player/base/human_m + player/legs/leg_armour01 + player/boots/middle_gray + player/body/half_plate + player/head/chain + player/hand1/long_sword_slant + player/hand2/shield_kite1
master_thief      player/base/elf_m + player/cloak/gray + player/legs/pants_black + player/boots/middle_brown + player/body/leather_stud + player/head/hood_gray + player/hand1/dagger
blackguard        player/base/human_m + player/cloak/black + player/legs/leg_armour02 + player/boots/middle_gray + player/body/plate_black + player/head/black_horn + player/hand1/black_sword
assassin_adept    player/base/human_f + player/legs/pants_black + player/boots/mesh_black + player/body/karate2:dark=0.5 + player/head/ninja_black + player/hand1/katana_slant
fallen_knight     mon/hell_knight:gray
outlaw_marshal    player/base/human_m + player/cloak/red + player/legs/leg_armour03 + player/boots/middle_gray + player/body/half_plate2 + player/head/hat_black + player/hand1/broadsword + player/hand2/shield_knight_gray
bandit_lord       player/base/human_m + player/cloak/magenta + player/legs/leg_armour04 + player/boots/middle_gold + player/body/armour_blue_gold + player/head/crown_gold1 + player/hand1/axe_executioner
# --- demons
lesser_demon      demons/red_devil
greater_demon     demons/brimstone_fiend
lesser_devil      demons/blue_devil
ash_fiend         demons/smoke_demon
horned_fiend      demons/rust_devil
pit_fiend         demons/hell_sentinel
demon_prince      UNUSED/monsters/asmodeus.small
# --- insects
hive_drone        animals/worker_ant
hive_soldier      animals/soldier_ant
acid_beetle       animals/boulder_beetle:tint=98b838
mantis_stalker    animals/jumping_spider:tint=78b840
hive_guardian     animals/killer_bee
phase_spider      animals/orb_spider
hive_champion     animals/red_wasp
emperor_scorpion  animals/emperor_scorpion
dread_widow       animals/tarantella
hive_tyrant       animals/queen_ant
ember_beetle      animals/boulder_beetle:tint=e06028
frost_mite        2010/animals/giant_mite:tint=a0d8f0
pebble_crawler    animals/boulder_beetle
""")
# names that stood for "whichever of the two is there"
_ALIAS = {"mon/moon_or_deep_troll": "mon/deep_troll",
          "unique/ijyb_or_human": "player/base/human_m"}
for _k, _v in CREATURES.items():
    for _a, _b in _ALIAS.items():
        CREATURES[_k] = _v = _v.replace(_a, _b)

# items by key without the ending _plus1 to _plus3
ITEMS = _table("""
dagger            weapon/dagger
dirk              UNUSED/weapons/dagger6
stiletto          UNUSED/weapons/dagger7
fang              weapon/dagger3
thieves_dagger    2010/weapon/knife
short_sword       weapon/short_sword1
long_sword        weapon/long_sword1
broadsword        UNUSED/weapons/claymore
cutlass           UNUSED/weapons/cutlass1
bastard_sword     weapon/greatsword1
katana            UNUSED/weapons/katana1
wakizashi         UNUSED/weapons/cutlass4
estoc_de_olivia   weapon/rapier3
the_avenger       weapon/long_sword3
muramasa_blade    UNUSED/weapons/katana2
bushido_blade     UNUSED/weapons/cutlass3
blade_of_frenzy   weapon/triple_sword3
hand_axe          weapon/hand_axe1
battle_axe        UNUSED/weapons/battle_axe4
great_axe         UNUSED/weapons/executioner_axe6
axe_of_the_north  UNUSED/weapons/broad_axe7
cudgel            weapon/club
mace              weapon/mace1
flail             weapon/flail1
war_hammer        UNUSED/weapons/hammer1
vulcan_hammer     UNUSED/weapons/hammer3
diamond_eyes      weapon/dire_flail3
quarterstaff      weapon/quarterstaff
bo                weapon/quarterstaff:tint=c09858
spear             weapon/spear1
halberd           UNUSED/weapons/halberd4
naginata          UNUSED/weapons/bardiche4
staff_of_doom     staff/staff03
maenads_lance     weapon/spear3
sling             2010/ranged/sling1
sling_of_david    2010/ranged/sling2
short_bow         2010/ranged/bow1
long_bow          2010/ranged/longbow
great_bow         2010/ranged/bow2
elven_bow         2010/ranged/longbow:tint=70b060
crossbow          2010/ranged/crossbow1
arbalest          2010/ranged/crossbow2
doubleshot_crossbow  2010/weapons/hand_crossbow2
musket            draw/musket
blunderbuss       draw/blunderbuss
throwing_knife    UNUSED/weapons/dagger7:light=1.2
shuriken          draw/shuriken
death_star        draw/shuriken:tint=c04038
poison_dart       draw/dart:tint=70b848
javelin           UNUSED/weapons/spear4
arrow             2010/weapons/silver_arrow:tint=b0a088
barbed_arrow      2010/weapons/orcish_arrow
elven_arrow       2010/weapons/elven_arrow
poison_arrow      2010/weapons/elven_arrow:tint=88c030
peacemaker        2010/weapons/silver_arrow
mystic_arrow      2010/weapons/silver_arrow:tint=a070e0
medusa_arrow      2010/weapons/silver_arrow:tint=58a878
quarrel           draw/dart
hunter_quarrel    draw/dart:tint=b07840
lightning_bolt    draw/dart:tint=70b8f8
stone             2010/ranged/stone
barbed_stone      2010/ranged/sling_bullet2
powder_shot       2010/ranged/sling_bullet1
thunder_shot      2010/ranged/sling_bullet1:tint=70a8f0
robes             armour/robe1
cloth_shirt       armour/robe2
ninja_garb        armour/robe1:dark=0.4
robe_of_enchantment  armour/robe_art2
leather_cuirass   armour/leather_armour1
elven_chain       armour/scale_mail2
chain_hauberk     armour/ring_mail1
armor_of_burden   armour/ring_mail2:dark=0.7
plate_mail        armour/plate1
ebony_plate       armour/shadow_dragon_scale_mail
cloth_pants       draw/trousers:tint=a08c70
leather_leggings  draw/trousers:tint=885030
chain_hosen       draw/trousers:tint=98a0a8
plate_leggings    draw/trousers:tint=707480:light=1.2
leather_helm      UNUSED/armour/cap1
helm_of_the_mind  UNUSED/armour/cap1:tint=70a0e0
steel_helm        UNUSED/armour/plumed_helmet
helm_of_dullness  UNUSED/armour/plumed_helmet:tint=706858
mage_hat          UNUSED/armour/cornuthaum
leather_gloves    armour/glove1
mail_gauntlets    armour/glove4
gauntlets_of_power  armour/glove5
mantis_gloves     armour/glove2:tint=70b050
sandals           armour/boots3_stripe
mantis_boots      armour/boots4_green
leather_boots     armour/boots1_brown
steel_sabatons    UNUSED/armour/boots_iron2
cloak             armour/cloak1_leather
cloak_of_many_colors  armour/cloak4
displacer_cloak   armour/cloak3
buckler           UNUSED/armour/dwarven_buckler1
heater_shield     UNUSED/armour/shield2
tower_shield      UNUSED/armour/shield2:big=1.2:tint=a08860
mirrored_shield   UNUSED/armour/dwarven_buckler1:light=1.7
heal_potion       potion/ruby
moderate_heal_potion  potion/ruby:light=1.2 + potion/i-heal-wounds
heavy_heal_potion potion/ruby:light=1.4 + potion/i-curing
mana_potion       potion/brilliant_blue
greater_mana_potion  potion/brilliant_blue + potion/i-magic
magic_nectar      potion/golden
stamina_potion    potion/orange
cure_poison_potion  potion/bubbly
cure_lesser_potion  potion/white
cure_paralysis_potion  potion/yellow
cure_disease_potion  potion/murky
cure_stone_potion potion/cloudy
sane_mind_potion  potion/effervescent
haste_potion      potion/cyan
resurrection_powder  misc/misc_phial
fire_bomb         draw/bomb:tint=e06028
stink_bomb        draw/bomb:tint=90a040
acid_bomb         draw/bomb:tint=60c050
ice_bomb          draw/bomb:tint=80c8f0
sneeze_powder     draw/pouch
holy_water        potion/sky_blue
scroll_fireball   scroll/scroll-red + scroll/i-immolation
scroll_sleep      scroll/scroll-purple
scroll_armor_shield  scroll/scroll-grey + scroll/i-enchant_armour
scroll_energy_blast  scroll/scroll-yellow
scroll_bless      scroll/scroll + scroll/i-holy_word
scroll_missile_shield  scroll/scroll-brown
scroll_web        scroll/scroll-grey
scroll_magic_screen  scroll/scroll-blue
scroll_healfull   scroll/scroll-green
scroll_nuclear_blast  scroll/scroll-red + scroll/i-torment
fire_stix         wand/gem_gold
icicle_stix       wand/gem_plastic
wand_of_charming  wand/gem_ivory
rod_of_sprites    rod/rod03
rod_of_fire       rod/rod01
staff_of_healing  staff/staff05
amulet_of_healing amulet/penta_green
lute              draw/lute
poets_lute        draw/lute:tint=d8b060
angels_tongue     misc/misc_horn
ring_of_protection  2010/rings/ring_plain_blue
ring_of_warding   2010/rings/ring_ivory
ring_of_regeneration  2010/rings/ring_plain_green
ring_of_stars     2010/rings/ring_gold_yellow
ring_of_leeches   2010/rings/ring_ruby
amulet_of_life    amulet/celtic_red
amulet_of_night   amulet/stone2_blue
fire_opal         amulet/crystal_red
sea_pearl         amulet/crystal_white
storm_feather     draw/feather:tint=80a8e0
earth_stone       misc/misc_stone
sages_circlet     draw/circlet
holy_talisman     amulet/celtic_yellow
lucky_charm       amulet/eye_green
jinx_stone        amulet/face2
# trophies by the part that was taken, then everything by its kind
part_tusks        draw/horns
part_horn         draw/horns:tint=e0d0a0
part_antlers      draw/antlers
part_venom_gland  draw/gland:tint=80c040
part_shell        animals/snapping_turtle_shell
part_carapace     animals/snapping_turtle_shell:tint=6c4028
part_skin         armour/animal_skin1:tint=80905c
part_pelt         armour/animal_skin1
part_feathers     draw/feather
part_wing         draw/horns:tint=6c5060
part_dust         draw/pouch:tint=d0a0e0
part_eye          eyes/golden_eye
part_lens         eyes/golden_eye:tint=a0c0e0
part_bulb         UNUSED/monsters/thorn_lotus
part_bladder      draw/gland:tint=d08880
part_scales       armour/swamp_dragon_hide
part_claw         draw/horns:tint=a89880
part_ink_sac      draw/gland:tint=4c4868
part_oil          potion/golden
part_fillet       food/meat_ration
part_residue      amorphous/jelly:tint=80b858:big=0.8
part_core         misc/misc_crystal
part_ember        misc/misc_orb:tint=f08030
part_shard        misc/misc_crystal:tint=90d8f0
part_heart        misc/misc_orb:tint=c08840
part_metal        gold/16
part_membrane     draw/horns:tint=6c5060
part_gall         draw/gland:tint=a0a030
kind_weapon       weapon/long_sword1
kind_armor        armour/leather_armour1
kind_shield       UNUSED/armour/shield2
kind_ammo         2010/ranged/stone
kind_accessory    2010/rings/ring_plain_blue
kind_potion       potion/white
kind_bomb         draw/bomb
kind_scroll       scroll/scroll
kind_wand         wand/gem_wood
kind_instrument   draw/lute
kind_trophy       armour/animal_skin1
supplies          food/bread_ration + food/apple:x=6:y=7
kind_supply       food/bread_ration
kind_bag          draw/pouch:tint=8a5cd0:big=1.15
bag_herb          draw/pouch:tint=5c9c44:big=1.15
bag_ore           draw/pouch:tint=7c8ca4:big=1.15 + draw/nuggets:tint=e09848:big=0.5
bag_part          draw/pouch:tint=b06438:big=1.15
copper_ore            misc/misc_stone_inert + draw/nuggets:tint=d07840
iron_ore              misc/misc_stone_inert + draw/nuggets:tint=a05848
tin_ore               misc/misc_stone_inert + draw/nuggets:tint=b8c0c8
lead_ore              misc/misc_stone_inert + draw/nuggets:tint=6c7488
white_ore             misc/misc_stone_inert + draw/nuggets:tint=f0f0e8
brimstone             misc/misc_stone_inert + draw/nuggets:tint=e8d840
saltpeter             misc/misc_stone_inert + draw/nuggets:tint=e8e0d0
silver_ore            misc/misc_stone_inert + draw/nuggets:tint=dce8f4
gold_ore              misc/misc_stone_inert + draw/nuggets:tint=f8d048
platinum_ore          misc/misc_stone_inert + draw/nuggets:tint=c8e8e8
star_iron_ore         misc/misc_stone_inert + draw/nuggets:tint=7c98f0
adamantine_ore        misc/misc_stone_inert + draw/nuggets:tint=50d8a0
coal                  misc/misc_stone_inert:tint=34343c:dark=0.8
sun_or_void           misc/misc_stone_inert + misc/runes/rune_elven:big=0.7
aether_crystal        misc/misc_crystal:tint=b880f8
hide                  armour/animal_skin1
thick_hide            armour/animal_skin2:tint=8a6848
drake_hide            armour/swamp_dragon_hide
wyrm_hide             armour/mottled_dragon_hide
titan_hide            armour/gold_dragon_hide
abyss_hide            armour/ice_dragon_hide:tint=6848a0
healing_herb          draw/herb + draw/flower:tint=f06868
mana_root             draw/horns:tint=6080e0
ghost_orchid          draw/flower:tint=c8e0f8
ember_moss            draw/moss:tint=f07030
sun_moss              draw/moss:tint=f8d850
blood_thorn           draw/herb:tint=b03030
aether_bloom          draw/flower:tint=c080f8
arcane_dust           draw/pouch + draw/nuggets:tint=b090f0:y=-8:big=0.8
bright_dust           draw/pouch + draw/nuggets:tint=f8e890:y=-8:big=0.8
astral_essence        misc/misc_orb:tint=88a8ff
runic_essence         misc/misc_orb:tint=ff9848
eternal_essence       misc/misc_orb:tint=f0f0ff
primal_essence        misc/misc_orb:tint=70e080
gemstone              amulet/stone2_green
precious_gem          amulet/stone2_red
wood                  draw/log
fibre                 draw/bundle
superior_heal_potion  potion/ruby:light=1.4 + draw/nuggets:tint=ffffff:big=0.4:y=2
supreme_heal_potion   potion/ruby + draw/nuggets:tint=f8d048:big=0.4:y=2
elixir_of_life        potion/golden:tint=ff6080:light=1.2
balm_of_the_company   potion/magenta
elixir_of_mana        potion/sky_blue:light=1.2
draught_of_giants     potion/brown
ironskin_draught      potion/puce:gray
draught_of_heroes     potion/golden
dragonfire_bomb       draw/bomb:tint=ff3818 + draw/nuggets:tint=f8d048:big=0.5
stormglass            draw/bomb:tint=70a8ff:light=1.2
star_bomb             draw/bomb:tint=e8d8ff + draw/nuggets:tint=fff0a0:big=0.5
silver_ring           2010/rings/ring_ivory:gray:light=1.2
gold_amulet           amulet/face1_gold
kind_misc         misc/misc_box
kind_plant        draw/herb
kind_material     misc/misc_stone
node_ore          misc/misc_stone:tint=d08840:big=1.2
node_crystal      misc/misc_crystal
node_fungus       draw/mushrooms
gold              gold/19
""")

THINGS = _table("""
door              doors/closed_door
door_locked       doors/runed_door
door_open         doors/open_door
chest             2010/other/chest2_closed
chest_open        2010/other/chest2_open
fountain          dngn/blue_fountain
fountain_dry      dngn/dry_fountain
stair_down        2010/features/rock_stairs_down:gray
stair_up          2010/features/rock_stairs_up:gray
portal            gateways/portal
trap              traps/spear
statue            statues/statue_sword
tree_conifer      draw/tree_conifer:bare
tree_broad        draw/tree_broad:bare
tree_broad2       draw/tree_broad2:bare
tree_palm         draw/tree_palm:bare
tree_dead         draw/tree_dead:bare
tree_gold         draw/tree_broad:bare:tint=c89838
tree_pale         draw/tree_broad2:bare:tint=a8c0b8
tree_wet          dngn/trees/mangrove1:bare
tree_cactus       draw/cactus:bare
tree_fungus       fungi_plants/deathcap:bare:gray
shrub             fungi_plants/bush2
shrub2            fungi_plants/bush3
herb              draw/herb
flower            draw/flower
reed              draw/reed
moss              draw/moss
fungus            draw/mushrooms
""")

# The figures of the party are put together while the game runs: skin and head by race, clothes and arms by
# profession. Painted in this order: skin, clothes, hair, then hat and hands.
SKIN = _table("""
human             player/base/human_{s}
elf               player/base/elf_{s}
dwarf             player/base/dwarf_{s}
gnome             player/base/gnome_{s}
hobbit            player/base/halfling_{s}
faerie            panlord/demon_wings_butterfly_small:tint=b0a0f0 + player/base/elf_{s}:light=1.1
lizardman         player/base/draconian_green_{s}
dracon            player/base/draconian_red_{s}
felpurr           player/base/human_{s}:tint=d8a860
rawulf            player/base/human_{s}:tint=9a8a78
rattkin           player/base/human_{s}:tint=7c6450
mook              player/base/human_{s}:tint=c89c6c
goblin            player/base/human_{s}:tint=7c9c4c
kobold            player/base/kobold2_{s}
trang             player/base/formicid
umpani            player/base/human_{s}:tint=8c8c90
munk              player/base/human_{s}:tint=b88858
gorn              player/base/human_{s}:tint=a0683c
dane              player/base/deep_elf_{s}
helazoid          player/base/human_{s}:tint=78a8d8
trynnie           player/base/human_{s}:tint=a8683c
rapax             player/base/demonspawn_red_{s}
""")
HAIR = _table("""
human_m           player/hair/brown1
human_f           player/hair/fem_red
elf_m             player/hair/legolas
elf_f             player/hair/fem_yellow
dwarf_m           player/hair/knot_red + player/beard/pj
dwarf_f           player/hair/pigtail_red
gnome_m           player/hair/brown2
gnome_f           player/hair/pigtails_brown
hobbit_m          player/hair/frodo
hobbit_f          player/hair/pigtails_yellow
faerie_m          player/hair/elf_black
faerie_f          player/hair/fem_white
goblin_m          player/hair/tengu_comb
goblin_f          player/hair/fem_black
munk_m            player/hair/arwen
munk_f            player/hair/fem_black
dane_m            player/hair/boromir
dane_f            player/hair/fem_white
helazoid_m        player/hair/elf_black
helazoid_f        player/hair/fem_black
felpurr           draw/head_felpurr
rawulf            draw/head_rawulf
rattkin           draw/head_rattkin
mook              draw/head_mook
gorn              draw/head_gorn
trynnie           draw/head_trynnie
umpani            draw/head_umpani
""")
BARE_HEADED = ("felpurr", "rawulf", "rattkin", "gorn", "trynnie", "umpani", "trang", "rapax")      # no hat fits
CLOTHES = _table("""
fighter           player/legs/leg_armour01 + player/boots/middle_gray + player/body/half_plate
mage              player/body/robe_blue
priest            player/body/robe_white_red
thief             player/legs/pants_black + player/boots/middle_brown + player/body/leather_heavy
ranger            player/legs/pants_darkgreen + player/boots/middle_brown + player/body/legolas
alchemist         player/body/robe_green
bard              player/legs/pants_red + player/boots/middle_ybrown + player/body/robe_jester
psionic           player/body/robe_purple
valkyrie          player/legs/leg_armour03 + player/boots/middle_gold + player/body/half_plate2
bishop            player/body/robe_red_gold
lord              player/legs/leg_armour04 + player/boots/middle_gold + player/body/armour_blue_gold
samurai           player/legs/pants_red + player/boots/middle_brown + player/body/kryias
monk              player/body/monk_black
ninja             player/legs/pants_black + player/boots/mesh_black + player/body/karate2:dark=0.5
""")
HAT = _table("""
mage              player/head/wizard_blue
bard              player/head/feather_red
valkyrie          player/head/yellow_wing
bishop            player/head/crown_gold2
samurai           player/head/horned
ninja             player/head/ninja_black
""")
HANDS = _table("""
fighter           player/hand1/long_sword_slant + player/hand2/shield_kite1
mage              player/hand1/staff_mage
priest            player/hand1/mace + player/hand2/shield_kite4
thief             player/hand1/dagger
ranger            player/hand1/bow
alchemist         player/hand1/rod_emerald
bard              player/hand1/rapier
psionic           player/hand1/rod_magenta
valkyrie          player/hand1/spear
bishop            player/hand1/staff_fancy
lord              player/hand1/broadsword + player/hand2/shield_knight_blue
samurai           player/hand1/katana_slant
monk              player/hand1/quarterstaff
ninja             player/hand1/short_sword
""")


def sprites() -> dict[str, str]:
    """Every picture of the sheet: "creature/wolf", "item/mace", "thing/door", "skin/elf_f", "clothes/mage" ..."""
    from art_beasts import BEASTS

    out = {}
    for group, table in (("creature", CREATURES), ("item", ITEMS), ("thing", THINGS), ("hair", HAIR), ("clothes", CLOTHES),
                         ("hat", HAT), ("hands", HANDS)):
        out |= {f"{group}/{k}": v for k, v in table.items()}
    out |= {f"creature/{k}": f"draw/{k}" for k in BEASTS if k not in CREATURES}
    for race, recipe in SKIN.items():
        out |= {f"skin/{race}_{s}": recipe.format(s=s) for s in "mf"}
    return out
