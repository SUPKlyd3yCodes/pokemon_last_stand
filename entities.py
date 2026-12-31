# entities.py -- the things that live on the map.
#
#   Tower      a Pokémon the player placed
#   Enemy      a Team Rocket Pokémon walking the map's checkpoints
#   Projectile an attack that follows its target until it hits
#   Impact     the burst drawn where a projectile hit
#   Trainer    the player's trainer, walked with WASD
#
# The three core algorithms from the TP0 proposal are here:
#   Algorithm 1 (targeting)       -> Tower.findTarget
#   Algorithm 2 (path following)  -> Enemy.walkForward
#   Algorithm 3 (attacking)       -> Projectile.move / hit and
#                                    Enemy.slideBack (knockback)
# Two of the TP2 algorithms are here too (Algorithm 1, the road
# network, is in game_map.py):
#   TP2 Algorithm 2 (choosing a road)  -> Enemy.chooseRoad
#   TP2 Algorithm 3 (move effects)     -> Enemy.tryStatus /
#                                         updateStatus, Impact

import math
import random
from PIL import Image                 # opens the sprite sheets
from cmu_graphics import CMUImage     # a PIL image cmu_graphics can draw
from data import *
from game_map import distance

tan67Point5 = 2.414   # tan(67.5 degrees): splits directions into 8 slices

def directionName(dx, dy):
    """(dx, dy) on screen (y goes down) -> one of the 8 sprite
    directions: 'up', 'upright', 'right', ... We compare |dx| and |dy|
    instead of using angles."""
    if abs(dx) > tan67Point5 * abs(dy):          # mostly sideways
        return 'right' if dx > 0 else 'left'
    if abs(dy) > tan67Point5 * abs(dx):          # mostly up/down
        return 'down' if dy > 0 else 'up'
    vertical = 'down' if dy > 0 else 'up'     # diagonal
    horizontal = 'right' if dx > 0 else 'left'
    return vertical + horizontal

def fileDirection(name, direction):
    """-> the direction word used in the image file names. Most sprite
    folders have 'left' and 'right' swapped, so we swap them back."""
    if name in correctlyFacing:
        return direction
    if 'left' in direction:
        return direction.replace('left', 'right')
    return direction.replace('right', 'left')

# Each animation of a Pokémon is ONE image (a sprite sheet), e.g.
# assets/pokemon/fire/charmander/walk.png: 8 rows (the directions, in
# spriteDirections order) x 4 columns (the frames), each 96 x 96 px.
# One file instead of 32 keeps the project small (103,524 files ->
# 3,200). spriteFrames[(name, state, fileDirection, frame)] = that
# frame as a CMUImage, cut out of its sheet once.
spriteFrames = {}

def loadSpriteSheet(name, state):
    """Cuts this Pokémon's sheet for this state into its 32 frames."""
    sheet = Image.open(f'{spriteFolder(name)}/{state}.png').convert('RGBA')
    for row in range(len(spriteDirections)):
        for frame in range(framesPerAnimation):
            left = frame * spriteFileSize
            top = row * spriteFileSize
            box = (left, top, left + spriteFileSize, top + spriteFileSize)
            key = (name, state, spriteDirections[row], frame)
            spriteFrames[key] = CMUImage(sheet.crop(box))

def spriteFile(name, state, direction, timer):
    """-> the animation frame to draw (a CMUImage; drawImage takes it
    like a file path). Cuts the sheet the first time it is needed."""
    frame = (timer // stepsPerFrame) % framesPerAnimation
    key = (name, state, fileDirection(name, direction), frame)
    if key not in spriteFrames:
        loadSpriteSheet(name, state)
    return spriteFrames[key]

# ===================================================================
# Tower
# ===================================================================

class Tower:
    """A placed Pokémon. It levels up from XP or Poképoints, learns
    moves, and fires its strongest ready move at its target."""

    def __init__(self, name, x, y, level=startingLevel):
        """Places a Pokémon of evolution line `name` at (x, y)."""
        self.line = lineOf(name)
        self.level = level
        self.name = stageAtLevel(self.line, level)
        self.x = x
        self.y = y
        self.archetype = evolutionLines[self.line]['archetype']
        self.moves = movesUpToLevel(self.name, level)
        self.pendingMoves = []     # learned while already knowing 4 moves
        self.moveRanks = {}        # move name -> ranks bought (0 if missing)
        self.moveCooldowns = {}    # move name -> steps until ready
        self.xp = 0
        self.pointsSpent = placementCost(name)   # for the sell refund
        self.updateStats()
        # animation
        self.animState = 'idle'    # 'idle' or 'attack'
        self.animTimer = 0
        self.direction = 'down'

    def updateStats(self):
        """Stats, types and range come from the current name and level
        (so the range grows when it evolves)."""
        self.types = pokemonData[self.name]['types']
        self.stats = statsAtLevel(self.name, self.level)
        self.range = towerRange(self.name)

    def canUpgrade(self):
        """-> True while a new move is waiting to be learned (the
        orange outline / 'forget a move' screen)."""
        return self.pendingMoves != []

    # ---------------- moves ----------------

    def moveRank(self, moveName):
        """-> how many ranks were bought for this move (0..3)."""
        return self.moveRanks.get(moveName, 0)

    def movePower(self, moveName):
        """-> the move's power including bought ranks (+3 each)."""
        basePower = moveData[moveName][2]
        return basePower + moveRankPower * self.moveRank(moveName)

    def cooldownSteps(self, moveName):
        """-> how long this move waits after being used."""
        return moveCooldownSteps(moveData[moveName][2], self.stats[speedIndex])

    def cooldownFraction(self, moveName):
        """-> 0 when the move is ready .. 1 right after it was used
        (drawn as a bar in the sidebar)."""
        left = self.moveCooldowns.get(moveName, 0)
        return min(1, left / max(1, self.cooldownSteps(moveName)))

    def tickCooldowns(self):
        """Every move's timer counts down at the same time."""
        for moveName in self.moves:
            left = self.moveCooldowns.get(moveName, 0)
            self.moveCooldowns[moveName] = max(0, left - 1)

    def readyMove(self):
        """-> the strongest move whose cooldown is over, or None.
        Ties go to the move higher in the list."""
        best = None
        # strict '>' keeps the earlier move when powers are equal
        for moveName in self.moves:
            if self.moveCooldowns.get(moveName, 0) == 0:
                if best == None or (self.movePower(moveName) >
                                    self.movePower(best)):
                    best = moveName
        return best

    def rankCost(self, moveIndex):
        """-> Poképoints to raise moves[moveIndex] one rank, or None
        if it is already at the max rank."""
        return moveRankCost(self.moveRank(self.moves[moveIndex]))

    def upgradeMove(self, moveIndex):
        """Raises moves[moveIndex] one rank (the caller pays)."""
        moveName = self.moves[moveIndex]
        self.pointsSpent += self.rankCost(moveIndex)
        self.moveRanks[moveName] = self.moveRank(moveName) + 1

    def forgetMove(self, index):
        """Learn the first pending move by forgetting moves[index].
        index == len(self.moves) means: forget the NEW move instead."""
        newMove = self.pendingMoves.pop(0)
        if index < len(self.moves):
            oldMove = self.moves[index]
            self.moveRanks.pop(oldMove, None)     # ranks go with the move
            self.moveCooldowns.pop(oldMove, None)
            self.moves[index] = newMove

    # ---------------- targeting and attacking ----------------

    def findTarget(self, enemies):
        """Algorithm 1: -> the in-range enemy closest to the exit
        ("First"), or None. Enemies can be on routes of different
        lengths, so we compare the distance they have LEFT, not the
        distance walked. Ties go to the lower enemy id."""
        target = None
        for enemy in enemies:
            # Step 1: range check. Comparing squared distances skips a
            # square root per enemy.
            dSquared = (enemy.x - self.x) ** 2 + (enemy.y - self.y) ** 2
            if dSquared <= self.range ** 2:       # boundary counts as in
                # Step 2: keep the in-range enemy with the least distance
                # left to walk
                left = enemy.distanceLeft()
                if (target == None or left < target.distanceLeft() or
                    (left == target.distanceLeft() and
                     enemy.enemyId < target.enemyId)):
                    target = enemy
        return target

    def step(self, enemies, projectiles):
        """One frame: animate, count down cooldowns, face the target
        (every frame, so the sprite tracks it), and fire the strongest
        ready move. With no target the sprite keeps its last facing."""
        self.updateAnimation()
        self.tickCooldowns()
        target = self.findTarget(enemies)
        if target == None:
            return
        self.direction = directionName(target.x - self.x,
                                       target.y - self.y)
        moveName = self.readyMove()
        if moveName != None:
            projectiles.append(Projectile(self, target, moveName))
            self.moveCooldowns[moveName] = self.cooldownSteps(moveName)
            self.animState = 'attack'
            self.animTimer = 0

    def spritePath(self):
        """-> the image to draw this frame."""
        return spriteFile(self.name, self.animState, self.direction,
                          self.animTimer)

    def updateAnimation(self):
        """Advances the animation; the attack plays once, then idle."""
        self.animTimer += 1
        if self.animState == 'attack' and self.animTimer >= attackAnimSteps:
            self.animState = 'idle'
            self.animTimer = 0

    # ---------------- leveling, buying, selling ----------------

    def levelUp(self):
        """Goes up exactly one level: raises stats, may evolve, and may
        teach new moves (a 5th move waits in pendingMoves)."""
        self.level += 1
        # evolve? (from its CURRENT form, so a random branch picked
        # earlier, e.g. Kirlia -> Gallade, is never picked again)
        self.name = evolveOnce(self.name, self.level)
        for move in newMovesAtLevel(self.name, self.level):
            if move in self.moves or move in self.pendingMoves:
                continue
            if len(self.moves) < maxMoves:
                self.moves.append(move)
            else:
                self.pendingMoves.append(move)  # player chooses later
        self.updateStats()

    def gainXP(self, amount):
        """Adds XP and levels up as many times as it pays for."""
        self.xp += amount
        while (self.level < maxPokemonLevel and
               self.xp >= xpToNextLevel(self.level)):
            self.xp -= xpToNextLevel(self.level)
            self.levelUp()

    def levelCost(self):
        """-> Poképoints to buy the next level, or None at the max."""
        if self.level >= maxPokemonLevel:
            return None
        return levelUpCost(self.level)

    def buyLevel(self):
        """Buys one level with Poképoints (the caller pays). XP already
        earned toward the next level is kept."""
        self.pointsSpent += self.levelCost()
        self.levelUp()

    def sellValue(self):
        """-> Poképoints returned when sold: half of all spending."""
        return roundHalfUp(self.pointsSpent * sellFraction)


# ===================================================================
# Enemy
# ===================================================================

class Enemy:
    """Walks straight from checkpoint to checkpoint along a road
    (Algorithm 2) and picks its next road at every junction (TP2
    Algorithm 2). A hit makes it slide back toward the previous
    checkpoint, and may give it a status (TP2 Algorithm 3)."""
    nextId = 0   # shared counter so every enemy gets a unique id

    def __init__(self, name, gameMap, isBoss, level, hpMultiplier):
        """Creates an enemy at the map's START junction. hpMultiplier
        grows in later waves (enemyHpMultiplierAt in data.py)."""
        self.enemyId = Enemy.nextId
        Enemy.nextId += 1
        self.name = name
        self.isBoss = isBoss
        self.level = level
        self.types = pokemonData[name]['types']
        self.stats = statsAtLevel(name, level)
        self.maxHP = self.stats[0] * hpMultiplier
        self.hp = self.maxHP
        # px per frame = BASE speed / enemySpeedDivisor (minimum 1)
        baseSpeed = pokemonData[name]['stats'][speedIndex]
        self.speed = max(baseSpeed, 1) / enemySpeedDivisor
        # road network: start at START with no "came from" junction
        self.gameMap = gameMap
        self.cameFrom = None       # junction the current road started at
        self.visited = 0           # junctions reached so far
        self.x, self.y = gameMap.junctions[gameMap.startTile]
        self.startRoad(self.chooseRoad(gameMap.startTile))
        self.knockbackLeft = 0     # px still to slide back after a hit
        self.finished = False      # True once it reached the end
        # status effect (only one at a time)
        self.status = None         # 'burn', 'poison', 'paralysis', 'freeze'
        self.statusTimer = 0       # steps until the status wears off
        self.tickTimer = 0         # steps until the next burn/poison tick
        self.statusTower = None    # the Tower that caused the status
        self.speedFactor = 1       # 0.5 paralyzed, 0 frozen
        # animation
        self.animState = 'walk'    # 'walk' normally, 'hurt' after a hit
        self.animTimer = 0
        self.hurtLeft = 0
        self.direction = 'down'
        self.faintTimer = 0        # counts up while fainting (spin-out)

    def move(self):
        """One frame: update the status, then slide back if knocked
        back, otherwise walk."""
        self.updateAnimation()
        self.updateStatus()
        if self.knockbackLeft > 0:
            self.slideBack()           # knockback ignores speedFactor
        else:
            self.walkForward()

    def startRoad(self, road):
        """Starts walking `road` from its first checkpoint."""
        self.road = road
        self.checkpoints = road.checkpoints
        self.targetIndex = 1       # the checkpoint we walk TOWARD
        self.progress = 0          # px walked along this road (targeting)

    def walkForward(self):
        """Algorithm 2: step `speed * speedFactor` px toward the next
        checkpoint. If it is closer than one step, snap onto it and aim
        at the next one. At the end of a road it is at a junction."""
        step = self.speed * self.speedFactor
        goalX, goalY = self.checkpoints[self.targetIndex]
        dx = goalX - self.x
        dy = goalY - self.y
        d = distance(self.x, self.y, goalX, goalY)
        if d <= step:
            self.x, self.y = goalX, goalY
            self.progress += d
            self.targetIndex += 1
            if self.targetIndex == len(self.checkpoints):
                self.reachJunction(self.road.end)
        elif step > 0:
            # unit vector (dx/d, dy/d) times the step
            self.x += dx / d * step
            self.y += dy / d * step
            self.progress += step
            self.direction = directionName(dx, dy)

    def reachJunction(self, here):
        """At the END it walks off the map; anywhere else it picks the
        next road and remembers where it came from."""
        if here == self.gameMap.endTile:
            self.finished = True            # walked off the exit
        else:
            road = self.chooseRoad(here)
            self.startRoad(road)

    def chooseRoad(self, here):
        """TP2 Algorithm 2: -> the road to take out of junction `here`,
        picked at random with weights: 6 if it leads closer to the exit
        (fewer hops), 0.05 if it goes straight back to cameFrom (only if
        there is another choice), else 0.5."""
        hops = self.gameMap.hops
        roads = self.gameMap.roads[here]
        self.visited += 1
        # safety net: after wandering a long time, only go closer
        if self.visited >= wanderLimitFactor * hops[self.gameMap.startTile]:
            for road in roads:
                if hops[road.end] < hops[here]:
                    self.cameFrom = here
                    return road
        weights = []
        for road in roads:
            if hops[road.end] < hops[here]:
                weights.append(closerRoadWeight)
            elif road.end == self.cameFrom and len(roads) > 1:
                weights.append(backRoadWeight)
            else:
                weights.append(otherRoadWeight)
        # roulette wheel: spin, then subtract weights until spin <= 0
        total = sum(weights)
        spin = random.random() * total
        chosen = roads[-1]      # if rounding leaves spin a bit above 0
        for i in range(len(roads)):
            spin -= weights[i]
            if spin <= 0:
                chosen = roads[i]
                break
        self.cameFrom = here
        return chosen

    def distanceLeft(self):
        """-> px left to walk to the exit (used by targeting): what is
        left of this road plus distToEnd of the road's end junction."""
        return (self.road.length - self.progress +
                self.gameMap.distToEnd[self.road.end])

    # ---------------- status effects (TP2 Algorithm 3) ----------------

    def tryStatus(self, moveType, tower):
        """After a hit: fire / poison / electric / ice moves may give a
        status, if the enemy has none yet. Bosses can't be frozen."""
        if moveType not in statusTable or self.status != None:
            return
        status, chance, duration = statusTable[moveType]
        if status == 'freeze' and self.isBoss:
            return
        if random.random() < chance:
            self.status = status
            self.statusTimer = duration
            self.tickTimer = statusTickSteps
            self.statusTower = tower

    def updateStatus(self):
        """Every step, before walking: counts the status down. Burn and
        poison take HP every statusTickSteps; paralysis halves the
        walking speed; freeze stops walking."""
        self.speedFactor = 1
        if self.status == None:
            return
        self.statusTimer -= 1
        if self.status == 'burn' or self.status == 'poison':
            self.tickTimer -= 1
            if self.tickTimer == 0:
                if self.status == 'burn':
                    divisor = burnDivisor
                else:
                    divisor = poisonDivisor
                self.hp -= max(1, int(self.maxHP // divisor))
                self.tickTimer = statusTickSteps
        elif self.status == 'paralysis':
            self.speedFactor = paralysisSpeedFactor
        else:                                   # freeze
            self.speedFactor = 0
        if self.statusTimer == 0:
            self.status = None

    def knockBack(self, amount):
        """A hit: slide `amount` px back over the next few frames."""
        self.knockbackLeft += amount

    def slideBack(self):
        """Moves up to knockbackSlideSpeed px toward the PREVIOUS
        checkpoint (progress goes down too). It stops at that checkpoint
        even if some knockback is left over."""
        backX, backY = self.checkpoints[self.targetIndex - 1]
        d = distance(self.x, self.y, backX, backY)
        step = min(self.knockbackLeft, knockbackSlideSpeed)
        if d <= step:
            self.x, self.y = backX, backY
            self.progress -= d
            self.knockbackLeft = 0
        else:
            self.x += (backX - self.x) / d * step
            self.y += (backY - self.y) / d * step
            self.progress -= step
            self.knockbackLeft -= step

    def updateAnimation(self):
        """Advances the animation; 'hurt' lasts a moment, then 'walk'."""
        self.animTimer += 1
        if self.hurtLeft > 0:
            self.hurtLeft -= 1
            if self.hurtLeft == 0:
                self.animState = 'walk'

    def spritePath(self):
        """-> the image to draw this frame."""
        return spriteFile(self.name, self.animState, self.direction,
                          self.animTimer)

    def reachedEnd(self):
        """-> True once the enemy walked off the exit."""
        return self.finished

    def livesCost(self):
        """-> lives lost when this enemy escapes (a boss costs all)."""
        if self.isBoss:
            return startingLives
        return 1

    def takeDamage(self, amount):
        """Loses HP and plays the hurt animation."""
        self.hp -= amount
        self.animState = 'hurt'
        self.animTimer = 0
        self.hurtLeft = hurtAnimSteps

    def isFainted(self):
        """-> True when HP is gone."""
        return self.hp <= 0

# ===================================================================
# Projectile
# ===================================================================

class Projectile:
    """Algorithm 3: an attack that flies toward its target's CURRENT
    position every frame, so it never misses."""

    def __init__(self, tower, target, moveName):
        """Fires moveName from tower at target."""
        self.tower = tower
        self.target = target
        self.x, self.y = tower.x, tower.y
        self.moveName = moveName
        self.moveType, self.category = moveData[moveName][0:2]
        self.power = tower.movePower(moveName)
        # flight direction, for drawing the shape pointing the right way
        self.ux, self.uy = 0, -1   # unit vector (starts pointing up)
        self.angle = 0             # degrees: 0 = up, clockwise

    def move(self):
        """Flies one step toward the target. -> True once it reached
        the target (closer than one step), else False."""
        dx = self.target.x - self.x
        dy = self.target.y - self.y
        d = distance(self.x, self.y, self.target.x, self.target.y)
        if d <= projectileSpeed:
            return True
        self.ux, self.uy = dx / d, dy / d
        # atan2(dx, -dy) is 0 when flying up and grows clockwise, the
        # same way cmu_graphics' rotateAngle works
        self.angle = math.degrees(math.atan2(dx, -dy))
        self.x += self.ux * projectileSpeed
        self.y += self.uy * projectileSpeed
        return False

    def calculateDamage(self, defender):
        """-> damage against defender, with the games' formula:
        ((2*Level/5 + 2) * Power * A/D) / 75 + 2) * STAB * Type * random
        """
        attacker = self.tower
        if self.category == 'physical':
            attack = attacker.stats[1]     # Atk
            defense = defender.stats[2]    # Def
        else:
            attack = attacker.stats[3]     # SpA
            defense = defender.stats[4]    # SpD
        levelPart = 2 * attacker.level / 5 + 2
        base = (levelPart * self.power * attack / defense) / 75 + 2
        # STAB (Same-Type Attack Bonus): x1.5 if the move's type
        # matches one of the attacker's own types
        if self.moveType in attacker.types:
            stab = 1.5
        else:
            stab = 1
        typeMult = typeMultiplier(self.moveType, defender.types)
        randomMult = random.uniform(randomMin, randomMax)
        return math.floor(base * stab * typeMult * randomMult)

    def hit(self):
        """Damages the target, knocks it back toward its previous
        checkpoint, and may give it a status (TP2 Algorithm 3)."""
        enemy = self.target
        enemy.takeDamage(self.calculateDamage(enemy))
        enemy.knockBack(knockbackDistance(self.power, enemy.name,
                                          enemy.isBoss))
        enemy.tryStatus(self.moveType, self.tower)

# ===================================================================
# Impact (hit burst)
# ===================================================================

class Impact:
    """TP2 Algorithm 3: a ring in the move's color that grows and fades
    where a projectile hit. It lasts impactSteps steps."""

    def __init__(self, x, y, moveType):
        self.x = x
        self.y = y
        self.moveType = moveType
        self.age = 0

    def step(self):
        """One step older."""
        self.age += 1

    def isDone(self):
        """-> True once the burst has faded out."""
        return self.age >= impactSteps

    def radius(self):
        """-> grows evenly from impactStartRadius (6 px) to
        impactEndRadius (45 px) over the burst's life."""
        growth = (impactEndRadius - impactStartRadius) / impactSteps
        return impactStartRadius + growth * self.age

    def opacity(self):
        """-> 100 at first, down to 0 at the end."""
        return 100 * (1 - self.age / impactSteps)

# ===================================================================
# Trainer (upgrade: walked with WASD; catching comes later)
# ===================================================================

class Trainer:
    """The player's trainer (Red). (x, y) is where his body is."""

    def __init__(self):
        self.x = trainerStartX
        self.y = trainerStartY
        self.direction = 'down'    # one of the 8 sprite directions
        self.isWalking = False     # walk animation or idle animation

    def move(self, dx, dy):
        """Walks one step. dx and dy are -1, 0 or 1 (from the held
        keys). Going diagonally is divided by sqrt(2), so it is not
        faster than going straight. He stays on the map (not the
        sidebar)."""
        self.isWalking = (dx != 0 or dy != 0)
        if not self.isWalking:
            return
        self.direction = directionName(dx, dy)
        speed = trainerSpeed
        if dx != 0 and dy != 0:
            speed = trainerSpeed / math.sqrt(2)
        self.x = min(max(self.x + dx * speed, 0), mapWidth)
        self.y = min(max(self.y + dy * speed, 0), canvasHeight)

    def nearestEnemy(self, enemies):
        """-> the closest enemy inside the trainer's zone
        (trainerZoneRadius), or None if no enemy is in it."""
        best = None
        bestDistance = trainerZoneRadius
        for enemy in enemies:
            d = distance(self.x, self.y, enemy.x, enemy.y)
            if d <= bestDistance:
                best = enemy
                bestDistance = d
        return best

    def spritePath(self, timer):
        """-> path of the frame to draw. Red's files already face the
        right way, so no left/right swap (unlike fileDirection)."""
        state = 'walk' if self.isWalking else 'idle'
        frame = (timer // stepsPerFrame) % framesPerAnimation
        return f'{trainerFolder}/{state}/{self.direction}_{frame}.png'
