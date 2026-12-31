# catch_formula.py -- the catch formula (one roll per Poké Ball).
#
# Used by battle.py (Arena.updateBall). The catch value `a` comes from the
# Pokémon games' catch rate formula:
# https://bulbapedia.bulbagarden.net/wiki/Catch_rate
#
# Steps (only normal Poké Balls, so there is no ball bonus):
#   1. a = (3*maxHP - 2*HP) * catchRate / (3*maxHP) * statusBonus
#      (rounded down; lower HP and a status make a bigger)
#   2. chance = a / 255 (a >= 255 means a sure catch)
#   3. one random roll: caught if random(0..254) < a

import math
import random
from data import pokemonData

# official base catch rates (higher = easier), from Bulbapedia. Every
# Pokémon's rate is in assets/pokedex.json ('catchRate', taken from
# PokeAPI's species data, the same numbers), so this works for all of
# them, not only the 48 that used to be written out here.
catchRates = {}
for name in pokemonData:
    catchRates[name] = pokemonData[name]['catchRate']

# status -> status bonus (a status makes it easier to catch)
statusBonuses = {None: 1, 'burn': 1.5, 'poison': 1.5, 'paralysis': 1.5,
                 'freeze': 2}

maxCatchValue = 255      # a >= 255 means a sure catch
maxShakes = 3            # the ball wobbles up to 3 times (just for show)

def catchValue(name, hp, maxHP, status):
    """Step 1: -> a, rounded down. Lower HP and a status make a
    bigger, so the catch is easier."""
    hp = max(hp, 1)                       # a fainted Pokémon can't be caught
    catchRate = catchRates[name]
    a = (3 * maxHP - 2 * hp) * catchRate / (3 * maxHP)
    return math.floor(a * statusBonuses[status])

def catchChance(name, hp, maxHP, status):
    """Step 2: -> the chance (0 to 1) that one Poké Ball catches it."""
    a = catchValue(name, hp, maxHP, status)
    return min(a, maxCatchValue) / maxCatchValue

def throwBall(name, hp, maxHP, status):
    """Step 3: -> (caught, shakes). One random roll decides it. shakes
    only tells the animation how many times to wobble: 3 when caught,
    0 to 2 when it breaks free."""
    a = catchValue(name, hp, maxHP, status)
    caught = random.randint(0, maxCatchValue - 1) < a
    if caught:
        return (True, maxShakes)
    return (False, random.randint(0, maxShakes - 1))
