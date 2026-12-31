# battle_screen.py -- the battle and catching screen ('battle').
#
# The trainer stands next to an enemy on the road (blue ring) and
# presses E (game_screen.openBattle). That enemy becomes the wild
# Pokémon, at its own level. The tower defense is frozen meanwhile,
# because game_onStep only runs while the 'game' screen is active.
#
# Views (app.battleView):
#   pick    choose one roster Pokémon to fight with (same level)
#   arena   the open-field battle (model in battle.py)
#   result  caught -> roster (replace a slot if full); fainted ->
#           Poképoints; lost -> -1 life. Then back to the game.
#
# Controls in the arena:
#   arrow keys / WASD  move your Pokémon
#   mouse              aim
#   1 2 3 4            use a move (straight line toward the mouse)
#   B                  the trainer throws a Poké Ball (any time)
#
# TP3 hand gestures (when Camera is ON in Settings):
#   1-4 fingers        use move 1-4, auto-aimed with lead (leadAim);
#                      holding the sign fires it again when it's ready
#   fist, then flick   the trainer throws a Poké Ball, auto-aimed with
#                      lead (ballAim); the flick only says when
#   open hand          cancels a ready ball
# The webcam runs as its own program (hand_tracker.py starts it) and
# gesture_controller.py turns its results into these actions. A small
# hand preview in the top right of the field shows what it sees.

from cmu_graphics import *
from data import *
from ui import (Button, updateHover, changeScreen, updateFps, drawFps,
                updateMusic)
from entities import spriteFile, directionName
from game_draw import spriteDrawY, preloadLine
from effects_draw import drawProjectile, drawImpact
from game_screen import faintEnemy, endGame, startCamera, updateCameraUse
from battle import *
from catch_formula import catchRates
from gesture_controller import GestureController
import math

arenaSpriteSize = 84
cardSpriteSize = 90
endDelaySteps = stepsPerSecond * 3 // 2   # result shows 1.5 s after the end
wildCardX, wildCardY = canvasWidth / 2, 230
# the hand preview box (4:3 like the camera), top right of the field
previewLeft, previewTop = fieldRight - 220, fieldTop + 10
previewWidth, previewHeight = 208, 156

# ===================================================================
# Starting and ending a battle
# ===================================================================

def startBattle(app, myName):
    """Opens the arena: the enemy at its level vs. my Pokémon at the
    same level (the roster doesn't store levels). Full HP for both."""
    enemy = app.battleEnemy
    app.arena = Arena(myName, enemy.level, enemy.name, enemy.level)
    app.battleEndTimer = 0
    # TP3: use the webcam (if Camera is ON in Settings). It is normally
    # already open since the game started, so nothing has to load; this
    # just turns on its processing (startCamera only opens it if not).
    app.gestures = GestureController()
    app.battleUsesCamera = app.cameraOn
    if app.cameraOn:
        startCamera(app)
    app.battleView = 'arena'
    app.hoveredLabel = None

def finishBattle(app):
    """Applies the result to the tower defense once:
    caught  -> the enemy leaves the road and joins the roster
    fainted -> the enemy leaves the road, the usual Poképoints
    lost    -> -1 life; the enemy stays on the road."""
    arena = app.arena
    enemy = app.battleEnemy
    stopCamera(app)
    app.battleResult = arena.phase
    app.battleReplacing = False
    if arena.phase == 'caught':
        if enemy in app.enemies:
            app.enemies.remove(enemy)
        preloadLine(lineOf(enemy.name))   # it can be placed and evolve
        if None in app.roster:
            slot = app.roster.index(None)
            app.roster[slot] = enemy.name
            app.battleText = (f'{enemy.name} joined your roster '
                              f'(slot {slot + 1})!')
        else:
            app.battleReplacing = True
            app.battleText = (f'Your roster is full. Click a Pokémon to '
                              f'replace with {enemy.name}, or release it.')
    elif arena.phase == 'fainted':
        if enemy in app.enemies:
            faintEnemy(app, enemy, None)   # Poképoints, no tower XP
        app.battleText = (f'The wild {enemy.name} fainted. '
                          f'+{faintReward(enemy.name)} Poképoints.')
    else:
        app.lives -= 1
        app.battleText = f'{arena.me.name} fainted. You lost a life.'
    app.catchCooldown = catchCooldownSteps   # 30 s until the next battle
    app.battleView = 'result'
    app.hoveredLabel = None

def leaveBattle(app):
    """Back to the tower defense (or the results screen at 0 lives)."""
    stopCamera(app)
    app.arena = None
    app.battleEnemy = None
    if app.lives <= 0:
        endGame(app, False)
    else:
        changeScreen(app, 'game')

def stopCamera(app):
    """The battle doesn't need the camera anymore: its processing stops
    (unless the Hand pointer uses it), but the webcam stays open."""
    app.battleUsesCamera = False
    updateCameraUse(app)

def cameraIsOn(app):
    """-> True if the camera program is running and sending results."""
    return (app.cameraOn and app.handTracker != None and
            app.handTracker.status == 'on')

def battleButtons(app):
    """-> the buttons showing in the current view."""
    if app.battleView == 'pick':
        return [battleCancelButton]
    elif app.battleView == 'result':
        if app.battleReplacing:
            return [battleReleaseButton]
        return [battleContinueButton]
    return []

# ===================================================================
# Controller
# ===================================================================

def battle_onStep(app):
    updateFps(app)
    updateMusic(app)             # (only counts while map music plays)
    app.battleTimer += 1
    if app.battleView == 'arena':
        arena = app.arena
        arena.step()
        updateGestures(app)
        if arena.phase in ('caught', 'fainted', 'lost'):
            app.battleEndTimer += 1
            if app.battleEndTimer >= endDelaySteps:
                finishBattle(app)

def updateGestures(app):
    """TP3: reads the newest hand result and does what the gesture
    controller says: a finger sign fires that move at the auto-aim
    point (again whenever it's ready, while the sign is held), a flick
    throws the ball, auto-aimed at the wild Pokémon with lead."""
    # (the webcam can also be running for the map's Hand pointer while
    # Camera is OFF: then battle gestures stay off)
    if app.handTracker == None or not app.cameraOn:
        return
    arena = app.arena
    if arena.phase != 'fight':
        app.gestures.cancelThrow()        # a ready ball ends with the fight
        return
    actions = app.gestures.update(app.handTracker.latest(),
                                  arena.canThrow())
    for action in actions:
        if action[0] == 'move':
            aimX, aimY = arena.leadAim()
            arena.playerUseMove(action[1], aimX, aimY)
        elif action[0] == 'throw':
            # the flick only says WHEN; the ball is auto-aimed with lead
            ux, uy = arena.ballAim()
            arena.throwBall(ux, uy)
        elif arena.ballsLeft == 0:        # 'noBall'
            arena.message = 'No Poké Balls left!'
        else:
            arena.message = 'Wait for the ball to land first!'

def battle_onKeyHold(app, keys):
    """Arrows or WASD move my Pokémon (only in the arena)."""
    if app.battleView != 'arena':
        return
    dx = dy = 0
    if 'left' in keys or 'a' in keys:
        dx -= 1
    if 'right' in keys or 'd' in keys:
        dx += 1
    if 'up' in keys or 'w' in keys:
        dy -= 1
    if 'down' in keys or 's' in keys:
        dy += 1
    app.arena.movePlayer(dx, dy)

def battle_onKeyPress(app, key):
    """1-4 use a move toward the mouse, B throws a Poké Ball."""
    if app.battleView != 'arena':
        return
    if key in ('1', '2', '3', '4'):
        app.arena.playerUseMove(int(key) - 1, app.mouseX, app.mouseY)
    elif key == 'b':
        app.arena.throwBall()

def battle_onMouseMove(app, mouseX, mouseY):
    app.mouseX, app.mouseY = mouseX, mouseY
    updateHover(app, mouseX, mouseY, battleButtons(app))

def battle_onMouseDrag(app, mouseX, mouseY):
    app.mouseX, app.mouseY = mouseX, mouseY

def battle_onMousePress(app, mouseX, mouseY):
    if app.battleView == 'pick':
        pressPick(app, mouseX, mouseY)
    elif app.battleView == 'result':
        pressResult(app, mouseX, mouseY)

def pressPick(app, mouseX, mouseY):
    """Cancel goes back to the game; a roster Pokémon starts the
    battle."""
    if battleCancelButton.contains(mouseX, mouseY):
        leaveBattle(app)
        return
    slot = battleSlotAt(mouseX, mouseY)
    if slot != None and app.roster[slot] != None:
        startBattle(app, app.roster[slot])

def pressResult(app, mouseX, mouseY):
    """Replacing: click a roster slot or Release. Otherwise Continue."""
    caughtName = app.battleEnemy.name
    if app.battleReplacing:
        slot = battleSlotAt(mouseX, mouseY)
        if slot != None:
            old = app.roster[slot]
            app.roster[slot] = caughtName
            app.battleReplacing = False
            app.battleText = f'{old} was swapped out for {caughtName}.'
        elif battleReleaseButton.contains(mouseX, mouseY):
            app.battleReplacing = False
            app.battleText = f'You released {caughtName}.'
        app.hoveredLabel = None
        return
    if battleContinueButton.contains(mouseX, mouseY):
        leaveBattle(app)

# ===================================================================
# Shared drawing helpers (cards and the roster row)
# ===================================================================

def drawBattleBackdrop(app):
    drawRect(0, 0, app.width, app.height, fill=rgb(40, 60, 45))

def drawBattleLives(app):
    drawLabel(f'Lives: {app.lives}', app.width - 30, 30, size=20,
              bold=True, fill='white', align='right')

def drawPokemonCard(name, levelText, cx, cy, selected, timer, subText):
    """A card with a sprite, name, level text and a small line."""
    border = 'gold' if selected else rgb(70, 40, 20)
    drawRect(cx, cy, 170, 200, fill=rgb(245, 235, 210), border=border,
             borderWidth=6 if selected else 3, align='center')
    drawImage(spriteFile(name, 'idle', 'down', timer), cx,
              spriteDrawY(name, cy - 30, cardSpriteSize),
              width=cardSpriteSize, height=cardSpriteSize, align='center')
    drawLabel(f'{name}  {levelText}', cx, cy + 35, size=16, bold=True)
    types = ' / '.join(pokemonData[name]['types'])
    drawLabel(types, cx, cy + 57, size=13,
              fill=typeColors[pokemonData[name]['types'][0]], bold=True)
    drawLabel(subText, cx, cy + 78, size=12, fill='dimGray')

def battleSlotCenter(i):
    """-> center of roster card i (6 cards in a row)."""
    return (200 + 180 * i, 500)

def battleSlotAt(mouseX, mouseY):
    """-> index of the roster card under the mouse, or None."""
    for i in range(len(startingRoster)):
        cx, cy = battleSlotCenter(i)
        if abs(mouseX - cx) <= 85 and abs(mouseY - cy) <= 100:
            return i
    return None

def drawBattleRoster(app, highlightAll):
    for i in range(len(app.roster)):
        cx, cy = battleSlotCenter(i)
        name = app.roster[i]
        if name == None:
            drawRect(cx, cy, 170, 200, fill=None, border='gray',
                     borderWidth=3, dashes=True, align='center')
            drawLabel('empty', cx, cy, size=16, fill='gray')
        else:
            drawPokemonCard(name, '', cx, cy, highlightAll,
                            app.battleTimer, '')

# ===================================================================
# View
# ===================================================================

def battle_redrawAll(app):
    if app.battleView == 'pick':
        drawPickView(app)
    elif app.battleView == 'arena':
        drawArenaView(app)
    else:
        drawResultView(app)
    drawFps(app)

# ---------------- pick ----------------

def drawPickView(app):
    """The wild Pokémon's card and my roster to choose from."""
    enemy = app.battleEnemy
    drawBattleBackdrop(app)
    drawBattleLives(app)
    title = f'A wild {enemy.name} appeared!'
    if enemy.isBoss:
        title = f'The boss {enemy.name} appeared!'
    drawLabel(title, app.width / 2, 45, size=28, bold=True, fill='white')
    drawLabel('(The tower defense is paused until the battle ends.)',
              app.width / 2, 78, size=14, fill='lightGray')
    drawPokemonCard(enemy.name, f'Lv {enemy.level}', wildCardX, wildCardY,
                    True, app.battleTimer,
                    f'catch rate {catchRates[enemy.name]}')
    drawLabel(f'Click the Pokémon you want to battle with '
              f'(it fights at Lv {enemy.level})',
              app.width / 2, 375, size=20, bold=True, fill='gold')
    drawBattleRoster(app, True)
    battleCancelButton.draw(app.hoveredLabel == battleCancelButton.label)

# ---------------- arena ----------------

def drawField():
    drawRect(fieldLeft, fieldTop, fieldRight - fieldLeft,
             fieldBottom - fieldTop, fill=rgb(110, 180, 85),
             border=rgb(60, 110, 50), borderWidth=6)
    # mowed-grass stripes
    stripeWidth = 80
    for x in range(fieldLeft, fieldRight, 2 * stripeWidth):
        width = min(stripeWidth, fieldRight - x)
        drawRect(x, fieldTop, width, fieldBottom - fieldTop,
                 fill=rgb(125, 195, 95))

def drawHpBar(fighter, x, align, label):
    """HP bar 400 px wide; x is its left (align 'left') or right edge."""
    width = 400
    left = x if align == 'left' else x - width
    fraction = fighter.hpFraction()
    if fraction > 0.5:
        color = 'limeGreen'
    elif fraction > 0.2:
        color = 'gold'
    else:
        color = 'red'
    drawLabel(f'{label}{fighter.name}  Lv {fighter.level}', left, 20,
              size=18, bold=True, fill='white', align='left')
    drawRect(left, 34, width, 18, fill=rgb(50, 50, 50), border='white')
    if fraction > 0:
        drawRect(left, 34, width * fraction, 18, fill=color)
    drawLabel(f'{max(0, math.ceil(fighter.hp))} / {int(fighter.maxHP)}',
              left + width, 20, size=14, fill='white', align='right')
    if fighter.status != None:
        text, color = statusTags[fighter.status]
        drawLabel(text, left + width + (8 if align == 'left' else -width - 8),
                  43, size=14, bold=True, fill=color,
                  align='left' if align == 'left' else 'right')

def drawFighter(fighter):
    drawOval(fighter.x, fighter.y + 14, 50, 16, fill='black', opacity=25)
    drawImage(fighter.spritePath(), fighter.x,
              spriteDrawY(fighter.name, fighter.y, arenaSpriteSize),
              width=arenaSpriteSize, height=arenaSpriteSize, align='center')

def drawThrownBall(x, y, radius, angle):
    """A Poké Ball turned by `angle` degrees: red top half, white bottom
    half, a black band and a white button."""
    drawCircle(x, y, radius, fill='white', border='black', borderWidth=2)
    points = []
    for i in range(13):          # the red half as a 13-point polygon
        a = math.radians(angle + 180 + 15 * i)
        points.extend([x + radius * math.cos(a), y + radius * math.sin(a)])
    drawPolygon(*points, fill='red')
    a = math.radians(angle)
    drawLine(x - radius * math.cos(a), y - radius * math.sin(a),
             x + radius * math.cos(a), y + radius * math.sin(a),
             fill='black', lineWidth=2)
    drawCircle(x, y, radius * 0.35, fill='white', border='black',
               borderWidth=2)

def drawBattleTrainer(app):
    """The trainer (Red's sprite, the same one as on the map) at the
    bottom left, facing the wild Pokémon. He plays his 'catch' (throw)
    animation right after B, otherwise 'idle'. Red's files already
    face the right way, so no left/right swap (unlike spriteFile)."""
    arena = app.arena
    wild = arena.wild
    direction = directionName(wild.x - trainerX, wild.y - trainerY)
    if arena.throwTimer > 0:
        state = 'catch'
        timer = throwAnimSteps - arena.throwTimer   # starts at frame 0
    else:
        state = 'idle'
        timer = app.battleTimer
    frame = (timer // stepsPerFrame) % framesPerAnimation
    drawImage(f'{trainerFolder}/{state}/{direction}_{frame}.png',
              trainerX, trainerY - trainerBodyOffset,
              width=spriteFileSize, height=spriteFileSize, align='center')

def drawAim(app):
    """A faint line from my Pokémon toward the mouse, as long as my
    longest move can reach."""
    me = app.arena.me
    dx, dy = app.mouseX - me.x, app.mouseY - me.y
    d = math.sqrt(dx ** 2 + dy ** 2)
    if d == 0:
        return
    reach = max(moveRange(move) for move in me.moves)
    drawLine(me.x, me.y, me.x + dx / d * reach, me.y + dy / d * reach,
             fill='white', opacity=35, lineWidth=2, dashes=True)

def drawAutoAim(app):
    """TP3: a gold cross where a finger sign would aim (leadAim)."""
    aimX, aimY = app.arena.leadAim()
    drawCircle(aimX, aimY, 10, fill=None, border='gold', borderWidth=2)
    drawLine(aimX - 15, aimY, aimX + 15, aimY, fill='gold', lineWidth=2)
    drawLine(aimX, aimY - 15, aimX, aimY + 15, fill='gold', lineWidth=2)

def drawHandPreview(app):
    """TP3: a dark box in the top right of the field with the 21 hand
    points and their lines (like mpDraw.draw_landmarks in my Capstone),
    the gesture and its confidence, or why the camera is off."""
    left, top = previewLeft, previewTop
    drawRect(left, top, previewWidth, previewHeight, fill='black',
             opacity=60, border='white', borderWidth=1)
    cx = left + previewWidth / 2
    cy = top + previewHeight / 2
    tracker = app.handTracker
    if not app.cameraOn:
        tracker = None             # Camera is OFF in Settings
    if tracker == None or tracker.status == 'off':
        drawLabel('Camera off', cx, cy - 10, size=16, bold=True,
                  fill='white')
        if tracker != None:
            drawLabel(tracker.problem, cx, cy + 12, size=11,
                      fill='lightGray')
        return
    result = tracker.latest()
    if tracker.status == 'starting' or result == None:
        drawLabel('Camera starting...', cx, cy, size=15, fill='white')
        return
    points = result['points']
    if points != None:
        # camera points are 0..1 of the frame -> pixels in the box
        screen = [(left + x * previewWidth, top + y * previewHeight)
                  for (x, y) in points]
        for (a, b) in handConnections:
            drawLine(screen[a][0], screen[a][1], screen[b][0], screen[b][1],
                     fill='white', lineWidth=2)
        for (x, y) in screen:
            drawCircle(x, y, 3, fill='red')
    gestures = app.gestures
    if gestures.label != None:
        color = 'limeGreen' if gestures.conf >= minConfidence else 'salmon'
        drawLabel(f'{gestures.label} ({gestures.conf:.2f})', left + 6,
                  top + 12, size=13, bold=True, fill=color, align='left')

def drawMoveBar(app):
    """The 4 move boxes (key, name, type, range, cooldown) and the ball."""
    me = app.arena.me
    for i in range(maxMoves):
        cx, cy = 300 + 205 * i, 690
        if i >= len(me.moves):
            drawRect(cx, cy, 190, 80, fill=None, border='gray',
                     align='center', dashes=True)
            continue
        moveName = me.moves[i]
        moveType, category, power = moveData[moveName]
        drawRect(cx, cy, 190, 80, fill=rgb(245, 235, 210),
                 border=typeColors[moveType], borderWidth=4, align='center')
        fraction = me.cooldownFraction(i)
        if fraction > 0:          # gray cover that shrinks as it recharges
            drawRect(cx - 95, cy - 40, 190 * fraction, 80, fill='gray',
                     opacity=55)
        drawLabel(str(i + 1), cx - 80, cy - 25, size=16, bold=True)
        drawLabel(moveName, cx, cy - 12, size=17, bold=True)
        drawLabel(f'{moveType}  {category[:4]}.  pow {power}', cx, cy + 10,
                  size=12, fill=typeColors[moveType], bold=True)
        drawLabel(f'range {moveRange(moveName)}', cx, cy + 27, size=12,
                  fill='dimGray')
    # ball box
    arena = app.arena
    cx, cy = 1155, 690
    canThrow = arena.canThrow()
    drawRect(cx, cy, 180, 80, fill=rgb(245, 235, 210) if canThrow else 'gray',
             border='red', borderWidth=4, align='center')
    drawThrownBall(cx - 60, cy, 16, 0)
    drawLabel(f'B  x{arena.ballsLeft}', cx + 15, cy - 18, size=17, bold=True)
    drawLabel(f'{arena.catchPercent()}% catch', cx + 15, cy + 8,
              size=13, bold=True)

def drawBallReady(app):
    """TP3: a gold BALL READY tag next to the trainer while a fist
    is held (READY), until the flick."""
    drawRect(trainerX + 45, trainerY - 50, 120, 26, fill='gold',
             border=rgb(70, 40, 20), borderWidth=2)
    drawLabel('BALL READY', trainerX + 105, trainerY - 37, size=14,
              bold=True, fill=rgb(70, 40, 20))

def drawArenaView(app):
    arena = app.arena
    drawBattleBackdrop(app)
    drawField()
    drawHpBar(arena.me, 30, 'left', 'You: ')
    drawHpBar(arena.wild, app.width - 30, 'right', 'Wild ')
    drawLabel(arena.message, app.width / 2, 75, size=16, bold=True,
              fill='gold')
    if arena.phase == 'fight':
        drawAim(app)
        if cameraIsOn(app):
            drawAutoAim(app)
    drawFighter(arena.me)
    if arena.phase != 'shaking' and arena.phase != 'caught':
        drawFighter(arena.wild)
    for p in arena.projectiles:
        drawProjectile(p)
    for impact in arena.impacts:
        drawImpact(impact)
    if arena.ball != None:
        angle = arena.ball.spin
        if arena.phase == 'shaking':
            # wobble: swing +-25 degrees once per shakeSteps
            t = arena.shakeTimer % shakeSteps / shakeSteps
            shakeNumber = arena.shakeTimer // shakeSteps
            angle = 0
            if 0 < shakeNumber <= arena.shakesToShow:
                angle = 25 * math.sin(2 * math.pi * t)
        elif arena.phase == 'caught':
            angle = 0
        drawThrownBall(arena.ball.x, arena.ball.y, ballRadius + 3, angle)
    drawBattleTrainer(app)
    if app.gestures.isReady():
        drawBallReady(app)
    drawMoveBar(app)
    drawHandPreview(app)
    hint = 'Move: arrows/WASD   Aim: mouse   Moves: 1-4   Ball: B'
    if cameraIsOn(app):
        hint += '   Hand: 1-4 fingers = moves, fist then flick = ball'
    drawLabel(hint, app.width / 2, 620, size=13, fill='white')
    drawBattleLives(app)

# ---------------- result ----------------

def drawResultView(app):
    drawBattleBackdrop(app)
    drawBattleLives(app)
    titles = {'caught': 'Gotcha!', 'lost': 'You lost...',
              'fainted': 'It fainted'}
    drawLabel(titles[app.battleResult], app.width / 2, 110, size=48,
              bold=True, fill=rgb(255, 215, 80))
    drawLabel(app.battleText, app.width / 2, 180, size=20, fill='white')
    if app.lives <= 0:
        drawLabel('Out of lives...', app.width / 2, 215, size=18,
                  fill='salmon')
    drawBattleRoster(app, app.battleReplacing)
    for button in battleButtons(app):
        button.draw(app.hoveredLabel == button.label)

# ===================================================================
# Buttons
# ===================================================================

battleCancelButton = Button('Cancel', canvasWidth / 2, 680, width=240)
battleContinueButton = Button('Continue', canvasWidth / 2, 680, width=240)
battleReleaseButton = Button('Release it', canvasWidth / 2, 680, width=240)
