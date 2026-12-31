# battle.py -- the catching arena's model: fighters, straight-line
# projectiles, the thrown ball and the wild Pokémon's AI.
#
# Opened from the tower defense: the trainer stands next to an enemy
# (blue ring) and presses E (battle_screen.py). Design:
#   - That enemy is the wild Pokémon, at its own level. I pick one
#     roster Pokémon (same level) to control in an open field.
#   - Both Pokémon use their own moves. Every move is a projectile that
#     flies in a STRAIGHT line and disappears after its range.
#   - The trainer can throw a Poké Ball at any time; lower HP and a
#     status make it more likely to work (catch_formula.py).
#   - Both Pokémon slowly heal (3% of max HP per second).
#   - Caught -> it joins the roster (replace a slot if full).
#     My Pokémon faints -> lose a life.
#   - Always 1 vs 1: my Pokémon's moves can only hit the wild one and
#     the wild one's moves can only hit mine.
#
# TP3: hand gestures (gesture_controller.py) can also fire moves, aimed
# with leadAim(), and throw the ball in a flick's direction.
#
# Reuses the main game's data (stats, moves, type chart, statuses) and
# sprite helpers without changing them.

import math
import random
from data import *
from entities import directionName, spriteFile, Impact
from game_map import distance
from catch_formula import throwBall, catchChance

# ---------------------------------------------------------------
# Arena numbers (px and steps)
# ---------------------------------------------------------------
fieldLeft = 40              # the open field the Pokémon move in
fieldTop = 90
fieldRight = 1260
fieldBottom = 600
fighterRadius = 24          # hit circle of a Pokémon
projectileRadius = 8        # hit circle of a move
arenaProjectileSpeed = 360 / stepsPerSecond     # 12 px per step
physicalRange = 180         # physical moves are short range
specialRange = 320          # special moves reach further
fighterSpeedBase = 90       # move speed = (90 + base Speed) px per second
retreatHpFraction = 0.25    # the wild Pokémon runs below 25% HP
retreatSpeedFactor = 0.6    # ...but only at 60% of its speed
wallAvoidDistance = 120     # walls closer than this push it back inward
wallPushWeight = 2          # how strongly walls push (fleeing = 1)
retreatSidestep = 0.5       # a little sideways drift while fleeing
chaseEnterFraction = 0.9    # starts chasing when farther than 90% of
attackEnterFraction = 0.7   # its longest range; attacks once inside 70%
turnRate = 0.15             # how fast its direction turns (0..1 per step)
minFacingStep = 0.5         # only turn the sprite if it moved this many px
strafeChangeSteps = stepsPerSecond      # it changes strafe side every 1 s
randomMoveChance = 0.2      # 20% of the time it picks a random move
healPerStep = 0.03 / stepsPerSecond     # heal 3% of max HP per second
startingBalls = 5          # Poké Balls per battle (factory could add more)
ballSpeed = 900 / stepsPerSecond        # 30 px per step (less than the
                                        # 66 px hit width, so it can't skip)
ballRadius = 9
shakeSteps = stepsPerSecond * 2 // 3    # each wobble takes ~0.67 s
trainerX = 90               # where the trainer stands (bottom left)
trainerY = 670
throwAnimSteps = framesPerAnimation * stepsPerFrame   # his throw: 12 steps

def moveRange(moveName):
    """-> how far this move's projectile flies before it disappears."""
    category = moveData[moveName][1]
    if category == 'physical':
        return physicalRange
    return specialRange

def damageFormula(attacker, defender, moveName):
    """-> damage with the same formula as the towers
    (Projectile.calculateDamage in entities.py):
    ((2*Level/5 + 2) * Power * A/D) / 75 + 2) * STAB * Type * random"""
    moveType, category, power = moveData[moveName]
    if category == 'physical':
        attack, defense = attacker.stats[1], defender.stats[2]
    else:
        attack, defense = attacker.stats[3], defender.stats[4]
    levelPart = 2 * attacker.level / 5 + 2
    base = (levelPart * power * attack / defense) / 75 + 2
    stab = 1.5 if moveType in attacker.types else 1
    typeMult = typeMultiplier(moveType, defender.types)
    return math.floor(base * stab * typeMult *
                      random.uniform(randomMin, randomMax))

def expectedDamage(attacker, defender, moveName):
    """-> the AI's guess of a move's damage (no random part):
    power * STAB * type multiplier * A/D."""
    moveType, category, power = moveData[moveName]
    if category == 'physical':
        ratio = attacker.stats[1] / defender.stats[2]
    else:
        ratio = attacker.stats[3] / defender.stats[4]
    stab = 1.5 if moveType in attacker.types else 1
    return power * stab * typeMultiplier(moveType, defender.types) * ratio

def clamp(value, low, high):
    """-> value kept between low and high."""
    return max(low, min(high, value))

def keepInField(x, y):
    """-> (x, y) moved inside the field (a Pokémon's whole circle)."""
    return (clamp(x, fieldLeft + fighterRadius, fieldRight - fighterRadius),
            clamp(y, fieldTop + fighterRadius, fieldBottom - fighterRadius))

def unitVector(dx, dy):
    """-> (dx, dy) scaled to length 1 (or (0, 0) if it has no length)."""
    d = math.sqrt(dx ** 2 + dy ** 2)
    if d == 0:
        return (0, 0)
    return (dx / d, dy / d)

def wallPush(x, y):
    """-> a vector pointing away from every wall closer than
    wallAvoidDistance. Each wall pushes 0 at that distance and up to 1
    right against it, so a fleeing Pokémon curves away before it hits
    the wall instead of sliding along it."""
    pushX = pushY = 0
    if x - fieldLeft < wallAvoidDistance:
        pushX += 1 - (x - fieldLeft) / wallAvoidDistance
    if fieldRight - x < wallAvoidDistance:
        pushX -= 1 - (fieldRight - x) / wallAvoidDistance
    if y - fieldTop < wallAvoidDistance:
        pushY += 1 - (y - fieldTop) / wallAvoidDistance
    if fieldBottom - y < wallAvoidDistance:
        pushY -= 1 - (fieldBottom - y) / wallAvoidDistance
    return (pushX, pushY)

# ===================================================================
# Fighter: one Pokémon in the arena (mine or the wild one)
# ===================================================================

class Fighter:
    """A Pokémon in the arena with HP, moves on cooldowns and a status."""

    def __init__(self, name, level, x, y):
        self.name = name
        self.level = level
        self.types = pokemonData[name]['types']
        self.stats = statsAtLevel(name, level)
        self.maxHP = self.stats[0]
        self.hp = self.maxHP
        self.moves = movesUpToLevel(name, level)
        self.cooldowns = [0] * len(self.moves)   # steps until ready
        baseSpeed = pokemonData[name]['stats'][speedIndex]
        self.speed = (fighterSpeedBase + baseSpeed) / stepsPerSecond
        self.x, self.y = x, y
        # status (same table as the tower defense)
        self.status = None
        self.statusTimer = 0
        self.tickTimer = 0
        self.speedFactor = 1
        # animation
        self.direction = 'down'
        self.animState = 'idle'
        self.animTimer = 0
        self.actionLeft = 0      # steps left of 'attack' or 'hurt'
        self.movedThisStep = False

    # ---------------- moving ----------------

    def moveBy(self, dx, dy, scale=1):
        """Walks in direction (dx, dy) at its speed times scale (slower
        if paralyzed, not at all if frozen), staying inside the field."""
        d = math.sqrt(dx ** 2 + dy ** 2)
        step = self.speed * self.speedFactor * scale
        if d == 0 or step == 0:
            return
        oldX, oldY = self.x, self.y
        self.x = clamp(self.x + dx / d * step, fieldLeft + fighterRadius,
                       fieldRight - fighterRadius)
        self.y = clamp(self.y + dy / d * step, fieldTop + fighterRadius,
                       fieldBottom - fighterRadius)
        # use the REAL movement (after the walls) for the sprite, so a
        # Pokémon pushing into a wall doesn't flip directions or "walk"
        movedX, movedY = self.x - oldX, self.y - oldY
        if movedX ** 2 + movedY ** 2 >= minFacingStep ** 2:
            self.direction = directionName(movedX, movedY)
            self.movedThisStep = True

    def face(self, x, y):
        """Turns toward the point (x, y)."""
        if (x, y) != (self.x, self.y):
            self.direction = directionName(x - self.x, y - self.y)

    # ---------------- moves ----------------

    def isReady(self, i):
        """-> True if move i exists and its cooldown is over."""
        return i < len(self.moves) and self.cooldowns[i] == 0

    def cooldownFraction(self, i):
        """-> 0 when ready, up to 1 right after using move i."""
        total = moveCooldownSteps(moveData[self.moves[i]][2],
                                  self.stats[speedIndex])
        return self.cooldowns[i] / max(total, 1)

    def useMove(self, i, aimX, aimY):
        """Fires move i in a straight line toward (aimX, aimY).
        -> the new ArenaProjectile, or None if it isn't ready."""
        if not self.isReady(i):
            return None
        moveName = self.moves[i]
        self.cooldowns[i] = moveCooldownSteps(moveData[moveName][2],
                                              self.stats[speedIndex])
        self.face(aimX, aimY)
        self.animState = 'attack'
        self.animTimer = 0
        self.actionLeft = attackAnimSteps
        return ArenaProjectile(self, moveName, aimX, aimY)

    # ---------------- every step ----------------

    def step(self):
        """Counts down cooldowns, heals a little, updates the status
        and the animation."""
        for i in range(len(self.cooldowns)):
            self.cooldowns[i] = max(0, self.cooldowns[i] - 1)
        # slow healing: 3% of max HP per second, never above max HP
        self.hp = min(self.maxHP, self.hp + healPerStep * self.maxHP)
        self.updateStatus()
        self.animTimer += 1
        if self.actionLeft > 0:
            self.actionLeft -= 1
        else:
            self.animState = 'walk' if self.movedThisStep else 'idle'
        self.movedThisStep = False

    def tryStatus(self, moveType):
        """Same rule as Enemy.tryStatus: fire / poison / electric / ice
        moves may give a status if it has none yet."""
        if moveType not in statusTable or self.status != None:
            return
        status, chance, duration = statusTable[moveType]
        if random.random() < chance:
            self.status = status
            self.statusTimer = duration
            self.tickTimer = statusTickSteps

    def updateStatus(self):
        """Same as Enemy.updateStatus: burn / poison hurt every second,
        paralysis halves speed, freeze stops moving."""
        self.speedFactor = 1
        if self.status == None:
            return
        self.statusTimer -= 1
        if self.status in ('burn', 'poison'):
            self.tickTimer -= 1
            if self.tickTimer == 0:
                divisor = burnDivisor if self.status == 'burn' else poisonDivisor
                self.hp -= max(1, int(self.maxHP // divisor))
                self.tickTimer = statusTickSteps
        elif self.status == 'paralysis':
            self.speedFactor = paralysisSpeedFactor
        else:
            self.speedFactor = 0                     # freeze
        if self.statusTimer <= 0:
            self.status = None

    def takeHit(self, damage):
        """Loses HP and plays the hurt animation."""
        self.hp -= damage
        self.animState = 'hurt'
        self.animTimer = 0
        self.actionLeft = hurtAnimSteps

    def isFainted(self):
        return self.hp <= 0

    def hpFraction(self):
        return max(self.hp, 0) / self.maxHP

    def spritePath(self):
        return spriteFile(self.name, self.animState, self.direction,
                          self.animTimer)

# ===================================================================
# ArenaProjectile: a move that flies in a straight line
# ===================================================================

class ArenaProjectile:
    """Unlike the tower defense (which homes in), this flies straight
    toward where it was aimed, so it can be DODGED. It disappears after
    its move's range or at the edge of the field. It only needs to know
    its owner: in a 1 vs 1 the target is always the other Pokémon."""

    def __init__(self, owner, moveName, aimX, aimY):
        self.owner = owner
        self.moveName = moveName
        self.moveType, self.category, self.power = moveData[moveName]
        self.x, self.y = owner.x, owner.y
        dx, dy = aimX - owner.x, aimY - owner.y
        d = math.sqrt(dx ** 2 + dy ** 2)
        if d == 0:
            dx, dy, d = 0, -1, 1                  # aimed at itself: go up
        self.ux, self.uy = dx / d, dy / d         # unit direction (fixed)
        self.angle = math.degrees(math.atan2(dx, -dy))
        self.range = moveRange(moveName)
        self.travelled = 0

    def move(self):
        """One straight step. -> True when it is used up (out of range
        or out of the field)."""
        self.x += self.ux * arenaProjectileSpeed
        self.y += self.uy * arenaProjectileSpeed
        self.travelled += arenaProjectileSpeed
        return (self.travelled >= self.range or
                not (fieldLeft <= self.x <= fieldRight and
                     fieldTop <= self.y <= fieldBottom))

    def hits(self, fighter):
        """Circle-circle test: d^2 <= (r1 + r2)^2 (no square root)."""
        dx = self.x - fighter.x
        dy = self.y - fighter.y
        return dx ** 2 + dy ** 2 <= (projectileRadius + fighterRadius) ** 2

# ===================================================================
# ThrownBall: the trainer's Poké Ball
# ===================================================================

class ThrownBall:
    """Thrown in a straight line from the trainer toward where the wild
    Pokémon was, so a moving target can make it miss.
    TP3: with a direction (ux, uy) from a hand flick, it flies that way
    instead, until it hits the wild Pokémon or leaves the field."""

    def __init__(self, target, ux=None, uy=None):
        self.target = target
        self.x, self.y = trainerX, trainerY
        if ux == None:                            # B key: aim at it
            dx, dy = target.x - trainerX, target.y - trainerY
            d = max(math.sqrt(dx ** 2 + dy ** 2), 1)
            self.ux, self.uy = dx / d, dy / d
            self.maxDistance = d + 2 * fighterRadius  # flies a bit past it
        else:                                     # flick: its direction
            self.ux, self.uy = ux, uy
            self.maxDistance = None               # until it leaves the field
        self.travelled = 0
        self.spin = 0

    def move(self):
        """-> True when it flew past without hitting (a miss)."""
        self.x += self.ux * ballSpeed
        self.y += self.uy * ballSpeed
        self.travelled += ballSpeed
        self.spin += 30
        if self.maxDistance == None:
            # it starts below the field (at the trainer), so the bottom
            # edge is the window's bottom instead of the field's
            return not (fieldLeft <= self.x <= fieldRight and
                        fieldTop <= self.y <= canvasHeight)
        return self.travelled >= self.maxDistance

    def hitsTarget(self):
        dx = self.x - self.target.x
        dy = self.y - self.target.y
        return dx ** 2 + dy ** 2 <= (ballRadius + fighterRadius) ** 2

# ===================================================================
# Arena: one whole battle
# ===================================================================

class Arena:
    """phase: 'fight' -> 'shaking' (ball wobbling) -> back to 'fight'
    if it breaks free, or 'caught'. Also ends in 'fainted' (the wild
    one fainted, so it can't be caught) or 'lost' (mine fainted)."""

    def __init__(self, myName, myLevel, wildName, wildLevel):
        midY = (fieldTop + fieldBottom) / 2
        self.me = Fighter(myName, myLevel, fieldLeft + 200, midY)
        self.wild = Fighter(wildName, wildLevel, fieldRight - 200, midY)
        self.me.face(self.wild.x, self.wild.y)
        self.wild.face(self.me.x, self.me.y)
        self.projectiles = []
        self.impacts = []
        self.ball = None
        self.ballsLeft = startingBalls
        self.phase = 'fight'
        self.shakesToShow = 0      # wobbles before the result shows
        self.shakeTimer = 0
        self.ballCaught = False
        self.throwTimer = 0        # steps left of the trainer's throw
        self.message = 'Press B to throw a Poké Ball (weaker = easier)!'
        # the wild one's longest move range never changes, so work it
        # out once here instead of every frame in updateWildAI
        self.wildReach = max(moveRange(move) for move in self.wild.moves)
        # wild AI (finite state machine)
        self.aiState = 'chase'     # 'chase', 'attack' or 'retreat'
        self.strafeSide = 1        # +1 or -1: which way it sidesteps
        self.strafeTimer = 0
        self.wildVX, self.wildVY = 0, 0    # its smoothed movement direction
        # where the wild one was at the start of the last step (TP3:
        # its velocity for the auto-aim with lead)
        self.wildLastX, self.wildLastY = self.wild.x, self.wild.y

    # ---------------- player input ----------------

    def movePlayer(self, dx, dy):
        if self.phase == 'fight':
            self.me.moveBy(dx, dy)

    def playerUseMove(self, i, aimX, aimY):
        """Keys 1-4: fire move i toward the mouse. (TP3: a finger
        gesture fires it toward leadAim() instead.)"""
        if self.phase != 'fight' or self.me.speedFactor == 0:   # frozen
            return
        projectile = self.me.useMove(i, aimX, aimY)
        if projectile != None:
            self.projectiles.append(projectile)

    def canThrow(self):
        """-> True if the trainer may throw a ball right now (any HP)."""
        return (self.phase == 'fight' and self.ball == None and
                self.ballsLeft > 0)

    def throwBall(self, ux=None, uy=None):
        """B: the trainer throws a Poké Ball (and plays his throw).
        TP3: a hand flick passes its direction (ux, uy)."""
        if self.canThrow():
            self.ball = ThrownBall(self.wild, ux, uy)
            self.ballsLeft -= 1
            self.throwTimer = throwAnimSteps

    def leadAim(self):
        """TP3 Algorithm 3: auto-aim with lead (for hand gestures).
        -> the point (ax, ay) to fire my move at, a bit ahead of where
        the wild Pokémon is going:
          velocity v = where it is now - where it was last step
          t = distance(me, wild) / projectile speed  (steps to get there)
          guess = wild + v * t, then once more with distance(me, guess)
          aim = wild + (guess - wild) * leadFactor
        kept inside the field."""
        aimX, aimY = self.leadPoint(self.me.x, self.me.y,
                                    arenaProjectileSpeed)
        return (clamp(aimX, fieldLeft, fieldRight),
                clamp(aimY, fieldTop, fieldBottom))

    def leadPoint(self, fromX, fromY, speed):
        """-> the lead point for something fired from (fromX, fromY) at
        this speed (px per step): the Algorithm 3 steps above."""
        w = self.wild
        vx, vy = w.x - self.wildLastX, w.y - self.wildLastY
        t = distance(fromX, fromY, w.x, w.y) / speed
        guessX, guessY = w.x + vx * t, w.y + vy * t
        # once more, with the distance to the guess (a better t)
        t = distance(fromX, fromY, guessX, guessY) / speed
        guessX, guessY = w.x + vx * t, w.y + vy * t
        return (w.x + (guessX - w.x) * leadFactor,
                w.y + (guessY - w.y) * leadFactor)

    def ballAim(self):
        """TP3: a hand flick only says WHEN to throw. -> the direction
        (ux, uy) from the trainer to the lead point for the ball (same
        lead as leadAim, but from the trainer and at the ball's speed)."""
        aimX, aimY = self.leadPoint(trainerX, trainerY, ballSpeed)
        dx, dy = aimX - trainerX, aimY - trainerY
        d = max(math.sqrt(dx ** 2 + dy ** 2), 1)
        return (dx / d, dy / d)

    def catchPercent(self):
        """-> the chance one ball catches it now, as a whole %."""
        w = self.wild
        return round(100 * catchChance(w.name, w.hp, w.maxHP, w.status))

    def opponentOf(self, fighter):
        """-> the other Pokémon (1 vs 1)."""
        if fighter == self.me:
            return self.wild
        return self.me

    # ---------------- every step ----------------

    def step(self):
        if self.throwTimer > 0:
            self.throwTimer -= 1
        if self.phase == 'shaking':
            self.updateShaking()
        elif self.phase == 'fight':
            self.wildLastX, self.wildLastY = self.wild.x, self.wild.y
            self.me.step()
            self.wild.step()
            self.updateWildAI()
            self.separateFighters()
            self.updateProjectiles()
            self.updateBall()
            self.checkFainted()
        self.impacts = [impact for impact in self.impacts
                        if not impact.isDone()]
        for impact in self.impacts:
            impact.step()

    def updateProjectiles(self):
        """Moves every projectile. A hit deals damage and may give a
        status; a projectile past its range just disappears."""
        stillFlying = []
        for p in self.projectiles:
            usedUp = p.move()
            target = self.opponentOf(p.owner)
            if p.hits(target):
                target.takeHit(damageFormula(p.owner, target, p.moveName))
                target.tryStatus(p.moveType)
                self.impacts.append(Impact(p.x, p.y, p.moveType))
            elif not usedUp:
                stillFlying.append(p)
        self.projectiles = stillFlying

    def updateBall(self):
        """Moves the ball. If it hits, roll the catch formula now and
        start the wobble animation; the result shows after it."""
        if self.ball == None:
            return
        missed = self.ball.move()
        if self.ball.hitsTarget():
            w = self.wild
            caught, shakes = throwBall(w.name, w.hp, w.maxHP, w.status)
            self.ballCaught = caught
            self.shakesToShow = shakes
            self.shakeTimer = 0
            self.ball.x, self.ball.y = w.x, w.y + fighterRadius / 2
            self.projectiles = []
            self.phase = 'shaking'
            self.message = '...'
        elif missed:
            self.ball = None
            self.message = 'Missed! It moved out of the way.'

    def updateShaking(self):
        """Wobbles shakesToShow times (3 if caught, 0-2 if not), then
        shows the result that throwBall already decided."""
        self.shakeTimer += 1
        if self.shakeTimer < (self.shakesToShow + 1) * shakeSteps:
            return
        if self.ballCaught:
            self.phase = 'caught'
            self.message = f'Gotcha! {self.wild.name} was caught!'
        else:
            self.phase = 'fight'
            self.ball = None
            # failed throws wobble 0 to 2 times
            breakFreeMessages = ['Oh no! It broke free!',
                                 'Aww! It appeared to be caught!',
                                 'Aargh! Almost had it!']
            self.message = breakFreeMessages[self.shakesToShow]

    def checkFainted(self):
        if self.me.isFainted():
            self.phase = 'lost'
            self.message = f'{self.me.name} fainted... you lose a life.'
        elif self.wild.isFainted():
            self.phase = 'fainted'
            self.message = f'The wild {self.wild.name} fainted. It got away.'

    # ---------------- wild AI: a finite state machine ----------------

    def updateWildAI(self):
        """Picks the state, moves for that state, then fires the best
        ready move that can reach me:
          chase   -> too far away: walk toward me
          attack  -> in range: sidestep (strafe) so it is harder to hit
          retreat -> HP below 25%: run away (but still shoot back)"""
        w, me = self.wild, self.me
        d = distance(w.x, w.y, me.x, me.y)
        longest = self.wildReach
        # Hysteresis: two different distances to switch, so standing
        # right at one distance can't flip the state every frame.
        if w.hpFraction() < retreatHpFraction:
            self.aiState = 'retreat'
        elif d > longest * chaseEnterFraction:
            self.aiState = 'chase'
        elif d < longest * attackEnterFraction or self.aiState == 'retreat':
            self.aiState = 'attack'
        # (otherwise in between: keep the current state)
        self.steerWild()
        self.strafeTimer += 1
        if self.strafeTimer >= strafeChangeSteps:
            self.strafeTimer = 0
            if random.random() < 0.5:
                self.strafeSide *= -1
        if self.aiState != 'retreat':
            w.face(me.x, me.y)
        if w.speedFactor > 0:          # a frozen Pokémon can't attack
            self.wildFire(d)

    def separateFighters(self):
        """Body collision: the two Pokémon can't overlap. If their
        circles overlap (d < 2r), each one is pushed half the overlap
        apart along the line between them, then kept inside the field.
        Without this, standing on top of the wild Pokémon made "away
        from me" point a different way every frame (the shaking)."""
        me, w = self.me, self.wild
        dx, dy = w.x - me.x, w.y - me.y
        d = math.sqrt(dx ** 2 + dy ** 2)
        minD = 2 * fighterRadius
        if d >= minD:
            return
        if d == 0:                     # exactly on top: pick any side
            dx, dy, d = 1, 0, 1
        half = (minD - d) / 2
        ux, uy = dx / d, dy / d
        me.x, me.y = keepInField(me.x - ux * half, me.y - uy * half)
        w.x, w.y = keepInField(w.x + ux * half, w.y + uy * half)

    def steerWild(self):
        """Steering: adds up what the wild Pokémon WANTS (the wanted
        direction for its state + a push away from nearby walls), then
        turns its velocity only part of the way toward that each frame.
        Turning smoothly is what stops the shaking near walls, where
        "away from me" and "away from the wall" almost cancel out."""
        w, me = self.wild, self.me
        dx, dy = me.x - w.x, me.y - w.y
        toMeX, toMeY = unitVector(dx, dy)
        sideX, sideY = unitVector(-dy, dx)      # 90 degrees from me
        sideX, sideY = self.strafeSide * sideX, self.strafeSide * sideY
        scale = 1
        if self.aiState == 'chase':
            wantX, wantY = toMeX, toMeY
        elif self.aiState == 'attack':
            wantX, wantY = sideX, sideY
        else:                                   # retreat
            wantX = -toMeX + retreatSidestep * sideX
            wantY = -toMeY + retreatSidestep * sideY
            scale = retreatSpeedFactor
        pushX, pushY = wallPush(w.x, w.y)
        wantX, wantY = unitVector(wantX + wallPushWeight * pushX,
                                  wantY + wallPushWeight * pushY)
        # turn part of the way: v = v + (want - v) * turnRate
        self.wildVX += (wantX - self.wildVX) * turnRate
        self.wildVY += (wantY - self.wildVY) * turnRate
        # |v| is below 1 while turning around, so it slows down to turn
        speed = math.sqrt(self.wildVX ** 2 + self.wildVY ** 2)
        w.moveBy(self.wildVX, self.wildVY, scale * min(speed, 1))

    def wildFire(self, d):
        """Greedy choice: of the READY moves that can reach me, use the
        one with the highest expected damage (20% of the time a random
        one instead). It aims straight at where I am now, so moving
        sideways dodges it."""
        w = self.wild
        usable = [i for i in range(len(w.moves))
                  if w.isReady(i) and moveRange(w.moves[i]) >= d]
        if usable == []:
            return
        if random.random() < randomMoveChance:
            best = random.choice(usable)
        else:
            # argmax: keep the best score so far (each move scored once)
            best = None
            bestScore = -1
            for i in usable:
                score = expectedDamage(w, self.me, w.moves[i])
                if score > bestScore:
                    best = i
                    bestScore = score
        projectile = w.useMove(best, self.me.x, self.me.y)
        self.projectiles.append(projectile)
