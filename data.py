# data.py -- all game numbers and Pokémon data in one place.
#
# Holds the screen layout, the game rules, the move and Pokémon tables,
# the evolution lines, the type chart, and small helper functions that
# turn this data into costs, stats and rewards. The Pokémon and move
# tables are loaded from assets/pokedex.json (see "Pokédex" below).
# Base stats, types and move power are the official values (same as
# PokeAPI / Bulbapedia). Every number from the TP0 proposal is a named
# constant here so it is easy to playtest and tweak.
#
# Units: distances are in pixels (px) and times are in steps
# (1 step = 1 / stepsPerSecond seconds) unless a comment says otherwise.

import json      # reads assets/pokedex.json
import random    # picks the branch when a Pokémon can evolve into several

# ---------------------------------------------------------------
# Layout (from the proposal: 1300 x 750 split into map + sidebar).
# All values are in pixels.
# ---------------------------------------------------------------
canvasWidth = 1300
canvasHeight = 750
mapWidth = 1000             # the map fills x = 0..1000
sidebarLeft = 1000          # the sidebar fills x = 1000..1300
sidebarMargin = 20          # inner padding of the sidebar

# ---------------------------------------------------------------
# Rules from Section 2, Part 4-10 of the proposal
# ---------------------------------------------------------------
# 30 steps per second (TP0's value; TP1 used 60). Every timer below is
# written as seconds * stepsPerSecond and every speed as px per second /
# stepsPerSecond, so changing this one number keeps the same game pace.
# Half as many frames means half as much drawing, so less lag.
stepsPerSecond = 30
startingPokepoints = 300    # was 200
startingLives = 3           # enemies that may get through before losing
startingLevel = 5           # level of the three starter Pokémon

firstWaveSize = 5           # wave 1 has 5 enemies
waveSizeIncrease = 2        # each wave adds 2 more
spawnEverySteps = stepsPerSecond    # wave 1: one enemy every second
# Harder later waves (exponential): after wave 5, every wave multiplies
# enemy HP by 1.12 and the wave size by 1.05. Spawns also get 4% closer
# together every wave (never faster than one every 0.35 s).
hardGrowthStartWave = 5
enemyHpGrowth = 1.12
waveSizeGrowth = 1.05
spawnGapShrink = 0.96
minSpawnSteps = int(0.35 * stepsPerSecond)
bossEvery = 5               # waves 5, 10, 15, 20 end with a boss
finalWave = 20              # beat wave 20 to win
bossExtraLevels = 5         # a boss is 5 levels above its wave
waveBonusBase = 25          # clearing wave n gives 25 + 5n Poképoints
waveBonusPerWave = 5
offerCount = 3              # pick 1 of 3 new Pokémon after a boss wave

cooldownNumerator = 20      # cooldown = 20 / Speed stat seconds
                            # (Speed now grows with level, so towers
                            # attack faster as they level up)
enemySpeedDivisor = stepsPerSecond / 1.35    # enemy px/frame = BASE
                            # speed / 22.2 at 30 steps per second,
                            # i.e. 1.35 * BASE speed px per second
                            # (10% slower than TP0's 1.5, for balance)
introSteps = int(1.5 * stepsPerSecond)  # path stays lit 1.5 s (wave 1)
introFlashSteps = stepsPerSecond // 7   # START/END flash every ~0.13 s
projectileSpeed = 480 / stepsPerSecond  # 480 px per second (16 px/frame)
enemyHpMultiplier = 2       # enemies have 2x their HP stat
randomMin = 0.85            # random factor in the damage formula
randomMax = 1.0
rewardDivisor = 8           # faint reward = BST / 8 (was BST / 7, and
                            # BST / 10 before that; lowered for balance)
xpRewardDivisor = 7         # XP still uses BST / 7, so lowering the
                            # Poképoints didn't slow down levelling
xpLevelDivisor = 5          # XP = round(BST / 7) * enemy level / 5
maxMoves = 4                # a Pokémon knows at most 4 moves at once
maxPokemonLevel = 100

# ---------------------------------------------------------------
# Move cooldowns: every move has its own timer. A tower fires its
# strongest READY move. cooldown = (20 / Speed seconds) * (0.4 +
# power / 100), so weak moves fire often and strong moves rarely.
# ---------------------------------------------------------------
moveCooldownBase = 0.4          # the 0.4 in (0.4 + power / 100)
moveCooldownPerPower = 0.01     # the 1 / 100 in (0.4 + power / 100)

# ---------------------------------------------------------------
# Spending Poképoints on a placed Pokémon (sidebar buttons)
# ---------------------------------------------------------------
levelCostBase = 10          # buying a level costs 10 + 3 * level
levelCostPerLevel = 3
moveRankPower = 3           # each move rank adds +3 power
maxMoveRank = 3             # ranks go 0, 1, 2, 3
moveRankCostStep = 20       # rank r -> r+1 costs 20 * (r + 1)
sellFraction = 0.5          # selling gives back half of all spending

# ---------------------------------------------------------------
# Knockback: a hit slides the enemy back toward its previous
# checkpoint (it never goes past it). The proposal used power / 10 px;
# now heavier (higher base Def) enemies slide less and bosses half.
# ---------------------------------------------------------------
knockbackPxPerPower = 0.33      # Tackle (40) ~13 px, Solar Beam ~40 px
knockbackReferenceDef = 60      # base Def that gets the normal push
knockbackMinWeight = 0.5        # weight factor limits (heavy..light)
knockbackMaxWeight = 1.5
bossKnockbackFactor = 0.5       # bosses slide half as far
knockbackSlideSpeed = 180 / stepsPerSecond   # 180 px per second

# Sprite sheets: in every sprite folder except these, the 'left' and
# 'right' images were saved swapped (a Bulbasaur 'right' frame looks
# left). Rattata was fixed by hand, so only it is drawn as-is.
correctlyFacing = {'Rattata'}

# Sprite animation (every animation has 4 frames per direction)
framesPerAnimation = 4
# The 8 directions, in the order of the rows of a Pokémon's sprite
# sheet (entities.loadSpriteSheet) and of the trainer's file names.
spriteDirections = ['down', 'downleft', 'left', 'upleft', 'up', 'upright',
                    'right', 'downright']
stepsPerFrame = stepsPerSecond // 10      # each sprite frame: 0.1 s
attackAnimSteps = framesPerAnimation * stepsPerFrame   # plays once
hurtAnimSteps = stepsPerSecond // 5       # "hurt" shows 0.2 s after a hit
faintSteps = stepsPerSecond // 3          # fainting spins and fades 1/3 s
faintSpinDegrees = 2160 / stepsPerSecond  # 2160 degrees per second

# ---------------------------------------------------------------
# TP2 Algorithm 2: choosing a road at a junction (weighted random)
# ---------------------------------------------------------------
closerRoadWeight = 6        # road to a junction with fewer hops (was 3)
backRoadWeight = 0.05       # road straight back to where it came from
                            # (was 0.2)
otherRoadWeight = 0.5       # any other road (was 1)
wanderLimitFactor = 2       # after 2 * hops(START) junctions, only
                            # closer roads are allowed (safety net; was 3)
# With these, at a junction an enemy turns back ~3% of the time (was
# ~12%), and routes are on average 1.04x the shortest (was 1.23x).

# ---------------------------------------------------------------
# TP2 Algorithm 3: status effects and hit bursts
# statusTable[moveType] = (status, chance per hit, duration in steps)
# ---------------------------------------------------------------
statusTable = {
    'fire':     ('burn', 0.3, 3 * stepsPerSecond),       # 3 s (3 ticks)
    'poison':   ('poison', 0.3, 3 * stepsPerSecond),     # 3 s (3 ticks)
    'electric': ('paralysis', 0.3, 2 * stepsPerSecond),  # 2 s
    'ice':      ('freeze', 0.1, 1 * stepsPerSecond),     # 1 s
}
statusTickSteps = stepsPerSecond    # burn / poison hurt once a second
burnDivisor = 16            # burn tick = max(1, maxHP // 16)
poisonDivisor = 8           # poison tick = max(1, maxHP // 8)
paralysisSpeedFactor = 0.5  # paralyzed enemies walk at half speed
# tag drawn above the HP bar: status -> (text, color)
statusTags = {'burn': ('BRN', 'orange'), 'poison': ('PSN', 'purple'),
              'paralysis': ('PAR', 'yellow'), 'freeze': ('FRZ', 'lightBlue')}
statusGlowOpacity = 45      # colored glow under an enemy with a status
impactSteps = int(0.27 * stepsPerSecond)   # a hit burst lasts ~0.27 s
impactStartRadius = 6       # burst ring grows from 6 px ...
impactEndRadius = 45        # ... to 45 px
projectileScale = 1.5       # projectile shapes are drawn 1.5x (~20 px)

# ---------------------------------------------------------------
# Sounds (Settings page). Paths are relative to main.py.
# ---------------------------------------------------------------
# Map music plays as a queue: music1, then music2, then music1, ...
# cmu_graphics can't tell when a sound has finished, so the game counts
# how long the current track has played and starts the next one at its
# length (measured once by counting the MP3 frames).
mapMusicPaths = ['assets/sounds/music1.mp3', 'assets/sounds/music2.mp3']
mapMusicSeconds = [219.8, 215.6]         # lengths of music1 and music2
battleMusicPath = 'assets/sounds/battlemusic.mp3'   # loops in battles
introMusicPath = 'assets/sounds/intro.mp3'          # loops on the menus
startingMusicVolume = 0.3                # 30%, changed with the slider

spriteFileSize = 96         # every sprite image is 96 x 96 px
preloadAheadCount = 3       # enemy sprites are loaded while they are
                            # among the next 3 to spawn (game_screen.py)

towerRadius = 22            # size of a placed Pokémon (for overlap checks
                            # and its circle); was 25
pathHalfWidth = 20          # the path is drawn 40 px wide

# The trainer (Red), walked around the map with WASD (upgrade).
trainerFolder = 'assets/trainer/red'
trainerSpeed = 150 / stepsPerSecond   # 150 px per second
trainerStartX = mapWidth / 2          # map center (start and restart)
trainerStartY = canvasHeight / 2
trainerBodyOffset = 14      # Red's body is 14 px below the 96 px file's
                            # center (like spriteBodyOffsets)
trainerZoneRadius = 40      # an enemy inside this circle around him can
                            # be highlighted and battled (E)
catchCooldownSteps = 30 * stepsPerSecond   # 30 s (game time) between
                                           # battles

# Attack range (towerRange below) = the archetype's base range
# + 25 px for each evolution + up to +-60 px from the Pokémon's own
# stats, kept between 80 and 280 px. Each evolution line has one
# archetype.
archetypeRanges = {
    'Melee': 80,     # a Pokémon must sit 44 px (road half-width 22 +
                     # towerRadius 22) from the road's center, so less
                     # than ~80 px barely reaches the road
    'Ranged': 140,
    'Sniper': 200,
}
rangePerEvolution = 25      # each evolution reaches 25 px farther
rangeStatLean = 60          # Sp. Atk vs. Attack moves it up to +-60 px
minRange = 80               # never shorter (it must reach the road)
maxRange = 280              # never longer (no hitting across the map)

# ---------------------------------------------------------------
# Pokédex: every Pokémon (800: all 1025 except legendary, mythical
# and Paradox Pokémon, and 54 evolution lines whose sprites were
# missing directions, a hurt sprite or animations) and every damaging
# move they learn, read
# from assets/pokedex.json when the game starts. The file was made
# once from PokeAPI's data (the same numbers as Bulbapedia); the 18
# lines the game started with keep their hand-picked moves and levels.
#
#   moveData[move] = (type, category, power). Category is 'physical'
#     (Atk vs. Def) or 'special' (SpA vs. SpD). Only moves with a fixed
#     power are in it (status moves can't hit a tower defense enemy).
#   pokemonData[name] = {
#     'types':  its 1 or 2 types,
#     'stats':  base stats (HP, Atk, Def, SpA, SpD, Spe),
#     'catchRate': official base catch rate, 3..255 (higher = easier;
#                 used by catch_formula.py),
#     'folder', 'sprite': its sprites are in
#                 assets/pokemon/<folder>/<sprite>/...,
#     'line':   first Pokémon of its evolution line (a key of
#                 evolutionLines), 'stage': 0, 1 or 2 in that line,
#     'evolveAt': level it evolves at (None = never; stone, trade and
#                 friendship evolutions use Lv 36),
#     'evolvesTo': what it can evolve into (more than one = a random
#                 one is picked when it evolves, e.g. Eevee),
#     'moves':  its level-up moves [level, move] (moves it learns "on
#                 evolution" are learned at the level it evolves),
#     'bodyOffset': px its body is below the 96 px image's center }
#   evolutionLines[first Pokémon] = {'archetype': 'Melee' / 'Ranged' /
#     'Sniper', 'species': every Pokémon in the line}. New lines got
#     their archetype from the final stage's lean (SpA - Atk) /
#     (SpA + Atk): above 0.15 Sniper, below -0.15 Melee, else Ranged.
# ---------------------------------------------------------------
pokedexPath = 'assets/pokedex.json'

def loadPokedex(path):
    """-> the whole Pokédex file as a dictionary."""
    with open(path, encoding='utf-8') as f:
        return json.load(f)

pokedex = loadPokedex(pokedexPath)
moveData = {}
for moveName in pokedex['moves']:
    moveData[moveName] = tuple(pokedex['moves'][moveName])
pokemonData = pokedex['pokemon']
evolutionLines = pokedex['lines']

# In every 96 x 96 sprite the Pokémon stands below the image's center
# (the sprite sheets line up the feet). This is how many px below the
# center each Pokémon's body is (measured once from its idle/down_0
# image: middle of the non-transparent rows - 48), so towers and
# enemies can be drawn with the body exactly on their (x, y).
spriteBodyOffsets = {}
for name in pokemonData:
    spriteBodyOffsets[name] = pokemonData[name]['bodyOffset']

# Short names of the 6 stats, plus the list index of stats used by name.
statNames = ['HP', 'Atk', 'Def', 'SpA', 'SpD', 'Spe']
defIndex = 2
speedIndex = 5

# The player's 6 party slots at the start (None = an empty slot).
startingRoster = ['Bulbasaur', 'Charmander', 'Squirtle', None, None, None]

# Enemy types unlock as the waves go on: wave -> types added that wave.
# A line can appear as an enemy once its first Pokémon's type is open.
typeUnlocks = {
    1: ['normal'],
    5: ['bug', 'poison'],
    7: ['ground', 'fighting'],
    9: ['rock', 'electric'],
    11: ['water', 'fire', 'grass'],
    13: ['psychic', 'ghost'],
    15: ['ice', 'steel', 'fairy'],
    17: ['dark', 'dragon'],
}

# ---------------------------------------------------------------
# Type colors: type -> cmu_graphics color name (projectiles, labels)
# ---------------------------------------------------------------
typeColors = {
    'normal': 'darkGray', 'fire': 'orangeRed', 'water': 'dodgerBlue',
    'grass': 'limeGreen', 'electric': 'gold', 'ice': 'paleTurquoise',
    'fighting': 'fireBrick', 'poison': 'mediumOrchid', 'ground': 'peru',
    'flying': 'lightSteelBlue', 'psychic': 'hotPink', 'bug': 'yellowGreen',
    'rock': 'darkKhaki', 'ghost': 'slateBlue', 'dragon': 'blueViolet',
    'dark': 'saddleBrown', 'steel': 'silver', 'fairy': 'pink',
}

# ---------------------------------------------------------------
# Full 18-type chart: typeChart[attacker][defender] = multiplier.
# 2 = super effective, 0.5 = not very effective, 0 = no effect.
# Only the non-1 entries are listed; anything missing is 1.
# ---------------------------------------------------------------
typeChart = {
    'normal':   {'rock': 0.5, 'ghost': 0, 'steel': 0.5},
    'fire':     {'fire': 0.5, 'water': 0.5, 'grass': 2, 'ice': 2, 'bug': 2,
                 'rock': 0.5, 'dragon': 0.5, 'steel': 2},
    'water':    {'fire': 2, 'water': 0.5, 'grass': 0.5, 'ground': 2,
                 'rock': 2, 'dragon': 0.5},
    'grass':    {'fire': 0.5, 'water': 2, 'grass': 0.5, 'poison': 0.5,
                 'ground': 2, 'flying': 0.5, 'bug': 0.5, 'rock': 2,
                 'dragon': 0.5, 'steel': 0.5},
    'electric': {'water': 2, 'grass': 0.5, 'electric': 0.5, 'ground': 0,
                 'flying': 2, 'dragon': 0.5},
    'ice':      {'fire': 0.5, 'water': 0.5, 'grass': 2, 'ice': 0.5,
                 'ground': 2, 'flying': 2, 'dragon': 2, 'steel': 0.5},
    'fighting': {'normal': 2, 'ice': 2, 'poison': 0.5, 'flying': 0.5,
                 'psychic': 0.5, 'bug': 0.5, 'rock': 2, 'ghost': 0,
                 'dark': 2, 'steel': 2, 'fairy': 0.5},
    'poison':   {'grass': 2, 'poison': 0.5, 'ground': 0.5, 'rock': 0.5,
                 'ghost': 0.5, 'steel': 0, 'fairy': 2},
    'ground':   {'fire': 2, 'grass': 0.5, 'electric': 2, 'poison': 2,
                 'flying': 0, 'bug': 0.5, 'rock': 2, 'steel': 2},
    'flying':   {'grass': 2, 'electric': 0.5, 'fighting': 2, 'bug': 2,
                 'rock': 0.5, 'steel': 0.5},
    'psychic':  {'fighting': 2, 'poison': 2, 'psychic': 0.5, 'dark': 0,
                 'steel': 0.5},
    'bug':      {'fire': 0.5, 'grass': 2, 'fighting': 0.5, 'poison': 0.5,
                 'flying': 0.5, 'psychic': 2, 'ghost': 0.5, 'dark': 2,
                 'steel': 0.5, 'fairy': 0.5},
    'rock':     {'fire': 2, 'ice': 2, 'fighting': 0.5, 'ground': 0.5,
                 'flying': 2, 'bug': 2, 'steel': 0.5},
    'ghost':    {'normal': 0, 'psychic': 2, 'ghost': 2, 'dark': 0.5},
    'dragon':   {'dragon': 2, 'steel': 0.5, 'fairy': 0},
    'dark':     {'fighting': 0.5, 'psychic': 2, 'ghost': 2, 'dark': 0.5,
                 'fairy': 0.5},
    'steel':    {'fire': 0.5, 'water': 0.5, 'electric': 0.5, 'ice': 2,
                 'rock': 2, 'steel': 0.5, 'fairy': 2},
    'fairy':    {'fire': 0.5, 'fighting': 2, 'poison': 0.5, 'dragon': 2,
                 'dark': 2, 'steel': 0.5},
}

# ---------------------------------------------------------------
# Small helper functions about the data
# ---------------------------------------------------------------

def roundHalfUp(x):
    """Rounds like school math: 24.5 -> 25. (Python's round() rounds
    24.5 to 24, "banker's rounding", which the proposal's costs don't
    expect.)"""
    return int(x + 0.5)

def baseStatTotal(name):
    """-> the sum of a Pokémon's 6 base stats (its BST)."""
    return sum(pokemonData[name]['stats'])

def moveCooldownSteps(basePower, speedStat):
    """-> steps a move waits after being used. Faster Pokémon wait
    less; stronger moves wait more (uses the move's BASE power, so
    buying move ranks never makes a move slower)."""
    seconds = cooldownNumerator / speedStat
    powerFactor = moveCooldownBase + moveCooldownPerPower * basePower
    return int(seconds * powerFactor * stepsPerSecond)

def levelUpCost(level):
    """-> Poképoints to buy one level at this level (10 + 3 * level)."""
    return levelCostBase + levelCostPerLevel * level

def moveRankCost(rank):
    """-> Poképoints to raise a move from this rank, or None if the
    move is already at the max rank."""
    if rank >= maxMoveRank:
        return None
    return moveRankCostStep * (rank + 1)

def knockbackDistance(power, name, isBoss):
    """-> how many px a hit slides an enemy. Heavier (higher base Def)
    enemies slide less; bosses slide half as far."""
    # weight > 1 for low-Def (light) enemies, < 1 for high-Def (heavy)
    weight = knockbackReferenceDef / pokemonData[name]['stats'][defIndex]
    weight = min(max(weight, knockbackMinWeight), knockbackMaxWeight)
    distance = power * knockbackPxPerPower * weight
    if isBoss:
        distance *= bossKnockbackFactor
    return distance

def placementCost(name):
    """-> Poképoints to place a Pokémon: round(BST / 5)."""
    return roundHalfUp(baseStatTotal(name) / 5)

def faintReward(name):
    """-> Poképoints for defeating an enemy: round(BST / 8)."""
    return roundHalfUp(baseStatTotal(name) / rewardDivisor)

def faintXP(name, enemyLevel):
    """-> XP for defeating an enemy. It grows with the enemy's level,
    so later waves level your Pokémon faster. Uses BST / 7 (the old
    reward), not faintReward, so XP stayed the same."""
    xpBase = roundHalfUp(baseStatTotal(name) / xpRewardDivisor)
    return roundHalfUp(xpBase * enemyLevel / xpLevelDivisor)

def waveBonus(wave):
    """-> Poképoints for clearing a wave: 25 + 5 * wave."""
    return waveBonusBase + waveBonusPerWave * wave

def typeMultiplier(moveType, defenderTypes):
    """-> the type-chart value for each of the defender's types
    multiplied together, e.g. grass vs. Pidgey (normal/flying) =
    1 * 0.5 = 0.5."""
    multiplier = 1
    for defType in defenderTypes:
        multiplier *= typeChart[moveType].get(defType, 1)
    return multiplier

def xpToNextLevel(level):
    """-> XP needed to go from this level to the next (20 * level)."""
    return 20 * level

def statsAtLevel(name, level):
    """-> list of the 6 stats at this level, using the games' formula
    (no IVs/EVs): HP = 2*Base*Lv/100 + Lv + 10, others 2*Base*Lv/100 + 5."""
    base = pokemonData[name]['stats']
    stats = [2 * base[0] * level / 100 + level + 10]
    for i in range(1, 6):
        stats.append(2 * base[i] * level / 100 + 5)
    return stats

def towerRange(name):
    """-> attack range in px for this Pokémon (its current stage):
    archetype base + 25 per evolution + 60 * lean, clamped to 80..280.
    lean = (SpAtk - Atk) / (SpAtk + Atk) goes from -1 (only physical)
    to +1 (only special), so special attackers reach farther and
    physical ones stay closer. E.g. Abra (Sniper, stage 0, SpAtk 105,
    Atk 20): lean = 85/125 = 0.68 -> 200 + 0 + 40.8 = 240 px."""
    line = evolutionLines[lineOf(name)]
    stage = pokemonData[name]['stage']       # 0, 1 or 2
    stats = pokemonData[name]['stats']
    spAtk, attack = stats[3], stats[1]
    lean = (spAtk - attack) / (spAtk + attack)
    reach = (archetypeRanges[line['archetype']] +
             rangePerEvolution * stage + rangeStatLean * lean)
    return int(min(maxRange, max(minRange, reach)))

def lineOf(name):
    """-> the name of the evolution line this Pokémon belongs to."""
    return pokemonData[name]['line']

def evolveOnce(name, level):
    """-> what this Pokémon becomes at this level: itself if it can't
    evolve yet, else what it evolves into. If it can evolve into more
    than one (Eevee, Kirlia, ...) a random one is picked, so every
    branch has the same chance."""
    evolveAt = pokemonData[name]['evolveAt']
    if evolveAt == None or level < evolveAt:
        return name
    return random.choice(pokemonData[name]['evolvesTo'])

def stageAtLevel(lineName, level):
    """-> which Pokémon of the line one of this level is: start at the
    line's first Pokémon and keep evolving while the level allows it
    (random branches, so two calls may give different answers)."""
    name = lineName
    nextName = evolveOnce(name, level)
    while nextName != name:
        name = nextName
        nextName = evolveOnce(name, level)
    return name

def finalStage(lineName):
    """-> a random fully evolved Pokémon of this line (for bosses)."""
    return stageAtLevel(lineName, maxPokemonLevel)

def movesUpToLevel(name, level):
    """-> the (up to 4) newest moves this Pokémon learned by this level."""
    learned = [move for (moveLevel, move) in pokemonData[name]['moves']
               if moveLevel <= level]
    return learned[-maxMoves:]

def newMovesAtLevel(name, level):
    """-> moves this Pokémon learns exactly at this level."""
    return [move for (moveLevel, move) in pokemonData[name]['moves']
            if moveLevel == level]

def spriteFolder(name):
    """'Bulbasaur' -> 'assets/pokemon/grass/bulbasaur',
    'Mr. Mime' -> 'assets/pokemon/psychic/mr-mime'"""
    return ('assets/pokemon/' + pokemonData[name]['folder'] + '/' +
            pokemonData[name]['sprite'])

def isBossWave(wave):
    """-> True for waves that end with a boss (5, 10, 15, 20)."""
    return wave % bossEvery == 0

def wavesPastGrowthStart(wave):
    """-> how many waves past wave 5 this is (0 for waves 1-5)."""
    return max(0, wave - hardGrowthStartWave)

def enemyHpMultiplierAt(wave):
    """-> how many times its HP stat an enemy has in this wave:
    2 until wave 5, then x1.12 every wave (exponential growth):
    wave 10 = 2 * 1.12^5 = 3.5x, wave 20 = 2 * 1.12^15 = 10.9x."""
    return enemyHpMultiplier * enemyHpGrowth ** wavesPastGrowthStart(wave)

def waveSize(wave):
    """-> enemies in this wave (not counting the boss): 5 + 2 per wave,
    then x1.05 for every wave past 5: wave 10 = 23 * 1.05^5 = 29,
    wave 20 = 43 * 1.05^15 = 89."""
    linear = firstWaveSize + waveSizeIncrease * (wave - 1)
    return roundHalfUp(linear * waveSizeGrowth ** wavesPastGrowthStart(wave))

def spawnGapSteps(wave):
    """-> steps between two spawns: 1 s in wave 1, 4% less every wave
    (wave 10 = 0.67 s, wave 20 = 0.43 s), but at least 0.35 s."""
    return max(minSpawnSteps,
               int(spawnEverySteps * spawnGapShrink ** (wave - 1)))

def enemyLevel(wave, isBoss):
    """-> an enemy's level. Gentle growth: 4 + 1.5 * wave (wave 1 =
    Lv 5, wave 20 = Lv 34); bosses are 5 levels higher."""
    level = int(4 + 1.5 * wave)
    if isBoss:
        level += bossExtraLevels
    return level

def unlockedTypes(wave):
    """-> every enemy type unlocked by this wave."""
    types = []
    for unlockWave in typeUnlocks:
        if unlockWave <= wave:
            types += typeUnlocks[unlockWave]
    return types

def unlockedLines(wave):
    """-> evolution lines whose first Pokémon's first type is unlocked."""
    types = unlockedTypes(wave)
    result = []
    for lineName in evolutionLines:
        if pokemonData[lineName]['types'][0] in types:
            result.append(lineName)
    return result

# ---------------------------------------------------------------
# TP3: hand gestures in the battle arena (OpenCV + MediaPipe + 1D CNN)
# ---------------------------------------------------------------
gestureCsvPath = 'game_gestures.csv'          # rows I record (42 numbers + label)
gestureModelPath = 'game_gestures.keras'      # the trained 1D CNN
gestureClassesPath = 'gesture_classes.json'   # class names, in model order
# key in record_gestures.py -> the class it records
gestureKeys = {'1': 'one', '2': 'two', '3': 'three', '4': 'four',
               'f': 'fist', 'o': 'open', 'n': 'none'}
noHandLabel = 'nohand'      # what the tracker says when it sees no hand
moveGestures = ['one', 'two', 'three', 'four']   # move 1, 2, 3, 4
cameraIndex = 0             # the first webcam
cameraWidth = 640           # a small frame is faster for MediaPipe
cameraHeight = 480
stableFrames = 5            # same label 5 camera frames in a row...
minConfidence = 0.8         # ...each at least 80% sure
flickFrames = 8             # the flick speed uses the last 8 wrist spots
flickSpeed = 3              # hand-widths per second to count as a throw
flickMaxGap = 0.25          # s; a longer gap (hand lost) restarts the history
leadFactor = 0.75           # 0 = aim at it now, 1 = aim fully ahead
# Hand pointer on the map (hand_pointer.py), turned on with the 'Hand'
# button at the top of the map. Starting values to playtest.
pointerTip = 8              # MediaPipe point 8 = the index fingertip
pointerMargin = 0.15        # the outer 15% of the camera frame isn't used,
                            # so the screen's edges are easy to reach
filterMinCutoff = 0.5       # One Euro filter (hand_pointer.py): how much
                            # a still or slow hand is smoothed (lower =
                            # smoother, but slower to settle), in Hz
filterBeta = 0.005          # how fast the smoothing drops when the hand
                            # moves fast (higher = less lag when moving)
filterSpeedCutoff = 1.0     # smoothing of the speed itself, in Hz
pinchCloseRatio = 0.35      # pinched when thumb tip - index tip is under
pinchOpenRatio = 0.55       # 35% of the palm size, released over 55%
                            # (two numbers so it doesn't flicker; was
                            # 0.25 / 0.40, made wider 2026-11-28)
releaseStartMargin = 0.10   # while pinched, the fingers opening this much
                            # past the tightest point of the pinch starts
                            # the release: the drag freezes until it's open
pinchPickUpSeconds = 0.3    # already pinching: stay this long on a roster
                            # Pokémon to pick it up (passing over doesn't)
dwellSeconds = 0.5          # hover this long on something = a click
dwellRadius = 30            # px the pointer may wobble during a hover
pointerRadius = 8           # the small circle drawn at the fingertip
handButtonX, handButtonY = 840, 18     # 'Hand: ON/OFF', left of How to Play
handButtonW, handButtonH = 92, 22
# The 21 MediaPipe hand points joined by lines (for the hand preview).
# Same pairs as mp.solutions.hands.HAND_CONNECTIONS, written out so the
# game can draw them without importing MediaPipe.
handConnections = [(0, 1), (1, 2), (2, 3), (3, 4),          # thumb
                   (0, 5), (5, 6), (6, 7), (7, 8),          # index
                   (5, 9), (9, 10), (10, 11), (11, 12),     # middle
                   (9, 13), (13, 14), (14, 15), (15, 16),   # ring
                   (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)]  # pinky
