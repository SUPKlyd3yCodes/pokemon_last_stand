# game_draw.py -- the VIEW of the game screen.
#
# Everything the game screen draws, plus the layout positions that the
# controller (game_screen.py) also needs for hit-testing. Layout (from
# the proposal): 1000 x 750 map on the left, 300 x 750 sidebar on the
# right with a 20 px margin.
# Nothing in this file changes app; it only reads it.

from cmu_graphics import *
from data import *
from entities import spriteFile, loadSpriteSheet, spriteFrames
from game_map import drawMap, drawRoad, markerPosition, roadHalfWidth
from effects_draw import drawProjectile, drawImpact
from ui import drawSoundButtons, drawFps, drawVolumeSlider, drawHowToGuide
import time      # TP3: how long the hand pointer has hovered

brownColor = rgb(130, 80, 40)
darkBrownColor = rgb(70, 40, 20)
paperColor = rgb(245, 230, 200)

# ---------------------------------------------------------------
# Layout positions (also used by game_screen.py for clicks)
# ---------------------------------------------------------------
hamburgerX, hamburgerY, hamburgerSize = 15, 12, 34
promptCx, promptCy = mapWidth / 2, 45
yesCx, yesCy, yesW, yesH = promptCx, 62, 80, 28
rosterRadius = 45
rosterSpots = [(1090, 140), (1210, 240), (1090, 340),
                (1210, 440), (1090, 540), (1210, 640)]
howToLinkRight, howToLinkY = 990, 18   # underlined link, top right of map
howToLinkW, howToLinkH = 92, 22
spriteSize = 96          # placed Pokémon and the dragged copy
# 96 = the sprite files' own size. cmu_graphics has to resize an image
# drawn at any other size on every frame, which is slow with many
# enemies (it was 80).
enemySize = 96
bossSize = 120
sidebarCx = 1150
moveRowX, moveRowY, moveRowDy = 1130, 398, 34   # sidebar move list
moveRowW, moveRowH = 180, 28
plusX, plusW = 1243, 30                             # '+' rank buttons
closeButtonX, closeButtonY, closeButtonSize = 1255, 45, 28  # sidebar X
levelButtonX, sellButtonX, shopButtonY = 1095, 1205, 655
shopButtonW, shopButtonH = 104, 46
offerY, offerDx, offerW, offerH = 375, 220, 180, 220   # offer cards
skipButtonY = 545                                       # under the cards

def spriteDrawY(name, y, size):
    """-> the y to draw a sprite's image center at so that the
    Pokémon's body (not the empty image center) is at y. The offset is
    measured on the 96 px file, so it grows with the drawn size."""
    return y - spriteBodyOffsets[name] * size / spriteFileSize

spriteStates = ['idle', 'walk', 'attack', 'hurt']
trainerStates = ['idle', 'walk', 'attack', 'catch']

# (Pokémon, state) pairs whose images are already loaded. With 1025
# Pokémon, loading every image at the start (~131,000 images) would
# take far too long, and reading a new Pokémon from disk the first
# time takes ~0.17 s (measured: 81 new Pokémon at the start of wave 20
# froze the game 13.5 s). So each one is loaded shortly before it is
# needed: the roster at the start, enemies one at a time a few spawns
# before they walk in (only 'walk' and 'hurt', all the map uses), the
# offers after a boss, a caught Pokémon, and the wild Pokémon when a
# battle starts. cmu_graphics keeps every image it has loaded.
loadedSprites = set()
enemySpriteStates = ['walk', 'hurt']   # the states an enemy on the map uses

def isLoaded(name, states):
    """-> True if all these states of this Pokémon are loaded."""
    for state in states:
        if (name, state) not in loadedSprites:
            return False
    return True

def preloadPokemon(name, states=spriteStates):
    """Loads these states of this Pokémon once: each state is one
    sprite sheet, cut into 8 directions x 4 frames = 32 images
    (entities.loadSpriteSheet). getImageSize hands each frame to
    cmu_graphics now, so its first draw doesn't have to."""
    for state in states:
        if (name, state) in loadedSprites:
            continue
        loadedSprites.add((name, state))
        loadSpriteSheet(name, state)
        for direction in spriteDirections:
            for frame in range(framesPerAnimation):
                getImageSize(spriteFrames[(name, state, direction, frame)])

def preloadLine(name):
    """Loads this Pokémon and everything it can evolve into (every
    branch), so a tower never loads images when it evolves."""
    preloadPokemon(name)
    for nextName in pokemonData[name]['evolvesTo']:
        preloadLine(nextName)

def preloadSprites():
    """At the start: the trainer and the starting roster's lines."""
    for name in startingRoster:
        if name != None:
            preloadLine(lineOf(name))
    for state in trainerStates:
        for direction in spriteDirections:
            for frame in range(framesPerAnimation):
                getImageSize(f'{trainerFolder}/{state}/'
                             f'{direction}_{frame}.png')

def offerCenter(i):
    """-> center of the i-th 'pick a new Pokémon' card."""
    return (mapWidth / 2 + (i - 1) * offerDx, offerY)

def moveRowCenter(i):
    """-> center of the i-th move row in the sidebar."""
    return (moveRowX, moveRowY + i * moveRowDy)

def plusButtonCenter(i):
    """-> center of the '+' (buy a rank) button of move row i."""
    return (plusX, moveRowY + i * moveRowDy)

# ===================================================================
# Whole screen
# ===================================================================

def drawGameScreen(app):
    """Draws the game screen, back to front."""
    drawMap(app.gameMap, app.mapImage)
    if app.waveState == 'intro':
        drawIntro(app)
    if app.selectedIndex != None:
        tower = app.towers[app.selectedIndex]
        drawCircle(tower.x, tower.y, tower.range, fill='white', opacity=20,
                   border='white', borderWidth=2)
    drawTowers(app)
    drawEnemies(app)
    drawTrainer(app)
    for impact in app.impacts:
        drawImpact(impact)
    for projectile in app.projectiles:
        # each move type has its own shape (effects_draw.py)
        drawProjectile(projectile)
    drawHUD(app)
    drawHowToLink()
    drawHandButton(app)
    if app.waveState == 'waiting':
        drawWavePrompt(app)
    drawSidebar(app)
    if app.dragName != None:
        drawDragCopy(app)
    if app.waveState == 'offer':
        drawOffers(app)
    elif app.waveState == 'replace':
        drawReplacePrompt(app)
    drawCatchCooldown(app)
    if app.paused:
        drawPauseMenu(app)
    drawHandPointer(app)         # TP3: over the menus too
    drawFps(app)                 # on top of everything

def drawCatchCooldown(app):
    """Bottom left of the map: whether E can start a battle yet."""
    drawRect(8, 721, 170, 22, fill='black', opacity=45)
    if app.catchCooldown > 0:
        # whole seconds left, rounded up (29.1 s shows as 30 s)
        seconds = ((app.catchCooldown + stepsPerSecond - 1) //
                   stepsPerSecond)
        drawLabel(f'Catch (E): {seconds} s', 16, 732, size=14, bold=True,
                  fill='white', align='left')
    else:
        drawLabel('Catch (E): ready', 16, 732, size=14, bold=True,
                  fill='lightGreen', align='left')

# ===================================================================
# Map layer: intro, towers, enemies
# ===================================================================

def drawIntro(app):
    """Wave 1 only: each route's segments turn yellow one after another
    from the start, the start flashes green and the end flashes red."""
    for checkpoints in app.gameMap.paths:
        segments = len(checkpoints) - 1
        # how many segments are lit: grows from 1 to all of them over
        # the intro (introSteps)
        litCount = int(app.introTimer * segments / introSteps) + 1
        drawRoad(checkpoints[:litCount + 1], 'gold', roadHalfWidth)
    # toggles every introFlashSteps steps
    flashOn = (app.introTimer // introFlashSteps) % 2 == 0
    startX, startY = markerPosition(app.gameMap.paths[0][0])
    endX, endY = markerPosition(app.gameMap.paths[0][-1])
    drawCircle(startX, startY, 14, fill='lime' if flashOn else 'green',
               border='white', borderWidth=3)
    drawCircle(endX, endY, 14, fill='red' if flashOn else 'darkRed',
               border='white', borderWidth=3)

def drawTowers(app):
    """Placed Pokémon, with the body centered on (x, y). An orange ring
    means a new move is waiting. While a Pokémon is being dragged, every
    placed one shows its circle, so the player can see where the new
    one can't go (circles may touch but not overlap)."""
    for tower in app.towers:
        if app.dragName != None:
            drawCircle(tower.x, tower.y, towerRadius, fill='red',
                       opacity=20)
            drawCircle(tower.x, tower.y, towerRadius, fill=None,
                       border='red', borderWidth=2)
        drawImage(tower.spritePath(), tower.x,
                  spriteDrawY(tower.name, tower.y, spriteSize),
                  width=spriteSize, height=spriteSize, align='center')
        if tower.canUpgrade():
            drawCircle(tower.x, tower.y, towerRadius, fill=None,
                       border='orange', borderWidth=4)

def drawTrainer(app):
    """The trainer, with his body centered on (x, y), and his zone: a
    faint blue circle (trainerZoneRadius) around him."""
    trainer = app.trainer
    drawCircle(trainer.x, trainer.y, trainerZoneRadius, fill='dodgerBlue',
               opacity=15)
    drawCircle(trainer.x, trainer.y, trainerZoneRadius, fill=None,
               border='dodgerBlue', borderWidth=2, opacity=50)
    drawImage(trainer.spritePath(app.animTimer), trainer.x,
              trainer.y - trainerBodyOffset,
              width=spriteFileSize, height=spriteFileSize, align='center')

def drawEnemies(app):
    """Fainting enemies spin (rotateAngle) and fade out; live ones get
    a status glow (if any), an HP bar and level tag. The enemy closest
    to the trainer (inside his zone) gets a blue ring."""
    nearEnemy = app.trainer.nearestEnemy(app.enemies)
    for enemy in app.fainting:
        size = bossSize if enemy.isBoss else enemySize
        fade = 100 * (1 - enemy.faintTimer / faintSteps)
        drawImage(enemy.spritePath(), enemy.x,
                  spriteDrawY(enemy.name, enemy.y, size), width=size,
                  height=size, align='center', opacity=fade,
                  rotateAngle=enemy.faintTimer * faintSpinDegrees)
    for enemy in app.enemies:
        size = bossSize if enemy.isBoss else enemySize
        if enemy.status != None:
            # colored glow under the enemy, same color as its tag
            color = statusTags[enemy.status][1]
            drawCircle(enemy.x, enemy.y, size * 0.32, fill=color,
                       opacity=statusGlowOpacity)
        drawY = spriteDrawY(enemy.name, enemy.y, size)
        drawImage(enemy.spritePath(), enemy.x, drawY,
                  width=size, height=size, align='center')
        if enemy == nearEnemy:
            # around the body; bigger for bosses (size grows)
            drawCircle(enemy.x, enemy.y, size * 0.32, fill=None,
                       border='dodgerBlue', borderWidth=4)
        drawEnemyBar(enemy, size, drawY)

def drawEnemyBar(enemy, size, drawY):
    """HP bar above the enemy. drawY is where the image's center was
    drawn (the sprite images have empty space around the Pokémon, so
    0.3 * size above the image center is just above its head)."""
    barWidth = 40
    barY = drawY - size * 0.3
    drawRect(enemy.x - barWidth / 2, barY, barWidth, 5, fill='dimGray')
    hpWidth = barWidth * max(enemy.hp, 0) / enemy.maxHP
    if hpWidth > 0:
        drawRect(enemy.x - barWidth / 2, barY, hpWidth, 5, fill='lime')
    tagY = barY - 9
    if enemy.isBoss:
        drawLabel('BOSS', enemy.x, tagY, size=12, bold=True, fill='red')
        tagY -= 14                     # status tag goes above BOSS
    if enemy.status != None:
        # small colored tag (BRN / PSN / PAR / FRZ) above the HP bar
        text, color = statusTags[enemy.status]
        drawRect(enemy.x, tagY, 30, 12, fill=color, border='black',
                 borderWidth=1, align='center')
        drawLabel(text, enemy.x, tagY, size=9, bold=True)
    drawLabel(f'Lv {enemy.level}', enemy.x, barY + 12, size=10,
              bold=True, fill='white', border='black', borderWidth=0.3)

# ===================================================================
# HUD and wave prompt
# ===================================================================

def drawHUD(app):
    """Hamburger menu button, Poképoints, hearts and the wave count."""
    drawRect(hamburgerX, hamburgerY, hamburgerSize, hamburgerSize,
             fill='black', opacity=40)
    for i in range(3):
        drawLine(hamburgerX + 6, hamburgerY + 9 + i * 8,
                 hamburgerX + hamburgerSize - 6, hamburgerY + 9 + i * 8,
                 fill='white', lineWidth=3)
    textX = hamburgerX + hamburgerSize + 10
    drawLabel(f'{app.pokepoints} Poképoints', textX, 22, size=18, bold=True,
              fill='white', border='black', borderWidth=0.5, align='left')
    for i in range(startingLives):
        color = 'red' if i < app.lives else 'gray'
        drawHeart(textX + 9 + i * 24, 44, color)
    drawLabel(f'Wave {app.wave}/{finalWave}', textX + 85, 44, size=14,
              bold=True, fill='white', align='left')

def drawHeart(cx, cy, color):
    """A small heart (one life) made of two circles and a triangle."""
    drawCircle(cx - 4, cy - 2, 5, fill=color)
    drawCircle(cx + 4, cy - 2, 5, fill=color)
    drawPolygon(cx - 9, cy, cx + 9, cy, cx, cy + 9, fill=color)

def drawWavePrompt(app):
    """'Start Wave N?' box with a Yes button."""
    drawRect(promptCx, promptCy, 260, 70, fill='white', opacity=90,
             border='black', borderWidth=2, align='center')
    drawLabel(f'Start Wave {app.wave + 1}?', promptCx, promptCy - 18,
              size=18, bold=True)
    drawRect(yesCx, yesCy, yesW, yesH, fill=brownColor,
             border=darkBrownColor, borderWidth=2, align='center')
    drawLabel('Yes', yesCx, yesCy, size=16, bold=True,
              fill=rgb(255, 235, 200))

# ===================================================================
# Sidebar
# ===================================================================

def drawSidebar(app):
    """Brown frame with either the roster or the selected Pokémon."""
    drawRect(sidebarLeft, 0, canvasWidth - sidebarLeft, canvasHeight,
             fill=rgb(60, 35, 25))
    drawRect(sidebarLeft + sidebarMargin, sidebarMargin,
             canvasWidth - sidebarLeft - 2 * sidebarMargin,
             canvasHeight - 2 * sidebarMargin, fill=paperColor,
             border=brownColor, borderWidth=4)
    if app.selectedIndex == None:
        drawRosterView(app)
    else:
        drawDetailView(app, app.towers[app.selectedIndex])

def drawRosterView(app):
    """The 6 roster slots (Pokémon to drag onto the map, or empty
    Poké Balls)."""
    drawLabel('Your Pokémon', sidebarCx, 60, size=24, bold=True,
              fill=darkBrownColor)
    for i in range(len(app.roster)):
        name = app.roster[i]
        cx, cy = rosterSpots[i]
        if name == None:
            drawPokeball(cx, cy, rosterRadius)
        else:
            # orange rings while choosing who to replace
            if app.waveState == 'replace':
                border, borderWidth = 'orange', 5
            else:
                border, borderWidth = brownColor, 3
            drawCircle(cx, cy, rosterRadius, fill='white', border=border,
                       borderWidth=borderWidth)
            drawImage(spriteFile(name, 'idle', 'down', app.animTimer),
                      cx, cy, width=96, height=96, align='center')
            types = '/'.join(pokemonData[name]['types']).title()
            drawLabel(name, cx, cy + rosterRadius + 10, size=14, bold=True)
            drawLabel(f'{types}  {placementCost(name)}P', cx,
                      cy + rosterRadius + 26, size=12)

def drawPokeball(cx, cy, radius):
    """An empty roster slot: a Poké Ball centered at (cx, cy)."""
    drawCircle(cx, cy, radius, fill='white', border='black', borderWidth=3)
    # red top half: 0 is 12 o'clock, clockwise, so 270 (9 o'clock) + 180
    drawArc(cx, cy, 2 * radius, 2 * radius, 270, 180, fill='red',
            border='black', borderWidth=3)
    drawLine(cx - radius, cy, cx + radius, cy, lineWidth=3)
    drawCircle(cx, cy, radius / 4, fill='white', border='black',
               borderWidth=3)

def drawDetailView(app, tower):
    """Everything about the selected Pokémon: picture, level, XP,
    stats, moves (with ranks and cooldowns) and the shop buttons."""
    drawImage(spriteFile(tower.name, 'idle', 'down', app.animTimer),
              sidebarCx, 92, width=120, height=120, align='center')
    drawLabel(tower.name, sidebarCx, 158, size=24, bold=True,
              fill=darkBrownColor)
    drawLabel(f'Lv {tower.level}   {tower.archetype} ({tower.range} px)',
              sidebarCx, 183, size=15)
    drawXPBar(tower)
    # stats in a 2-column grid: even indexes left, odd indexes right
    for i in range(len(statNames)):
        x = 1060 if i % 2 == 0 else 1170
        y = 258 + (i // 2) * 24
        drawLabel(f'{statNames[i]}: {int(tower.stats[i])}', x, y, size=15,
                  align='left')
    types = '/'.join(tower.types).title()
    drawLabel(f'Type: {types}', sidebarCx, 334, size=15)
    drawLabel('Moves', sidebarCx, 366, size=18, bold=True,
              fill=darkBrownColor)
    drawMoveRows(app, tower)
    if tower.canUpgrade():
        drawLearnPrompt(tower)
    drawShopButtons(app, tower)
    # X in the top right corner: back to the roster
    app.closeButton.draw(app.hoveredLabel == 'X')
    drawLabel('Click X or anywhere else to go back', sidebarCx, 708,
              size=12, fill='dimGray')

def drawXPBar(tower):
    """Blue bar of XP toward the next level."""
    needed = xpToNextLevel(tower.level)
    left, top, width = 1045, 198, 210
    drawRect(left, top, width, 14, fill='lightGray', border='black')
    drawRect(left, top, max(width * min(tower.xp / needed, 1), 1), 14,
             fill='dodgerBlue')
    drawLabel(f'XP {tower.xp} / {needed}', sidebarCx, top + 25, size=12)

def drawMoveRows(app, tower):
    """One colored row per move. While a new move waits, rows are
    outlined (white = will be forgotten if clicked); otherwise each
    row has a '+' button to buy a rank and a cooldown bar."""
    rows = list(tower.moves)
    if tower.canUpgrade():
        rows.append(tower.pendingMoves[0])        # the new move, last
    for i in range(len(rows)):
        moveName = rows[i]
        moveType = moveData[moveName][0]
        x, y = moveRowCenter(i)
        border, borderWidth = 'black', 1
        if tower.canUpgrade():
            if i == app.hoverMoveIndex:
                border, borderWidth = 'white', 4
            else:
                border, borderWidth = 'lime', 2
        drawRect(x, y, moveRowW, moveRowH, fill=typeColors[moveType],
                 opacity=80, border=border, borderWidth=borderWidth,
                 align='center')
        drawMoveRowText(tower, moveName, i, x, y)
        if i < len(tower.moves) and not tower.canUpgrade():
            drawCooldownBar(tower, moveName, x, y)
            drawPlusButton(app, tower, i)

def drawMoveRowText(tower, moveName, i, x, y):
    """Move name (+ rank) on the left, power and category on the right."""
    rank = tower.moveRank(moveName)
    title = moveName + (f' +{rank}' if rank > 0 else '')
    if i == len(tower.moves):
        title = 'NEW: ' + title
    left = x - moveRowW / 2 + 6
    right = x + moveRowW / 2 - 6
    drawLabel(title, left, y - 4, size=12, bold=True, align='left')
    category = moveData[moveName][1]
    drawLabel(f'{tower.movePower(moveName)} pw  {category}', right, y + 6,
              size=10, align='right')

def drawCooldownBar(tower, moveName, x, y):
    """Thin dark bar along the row's bottom: full right after use,
    empty when the move is ready again."""
    fraction = tower.cooldownFraction(moveName)
    if fraction > 0:
        barWidth = (moveRowW - 4) * fraction
        drawRect(x - moveRowW / 2 + 2, y + moveRowH / 2 - 5, barWidth, 3,
                 fill='black', opacity=50)

def drawPlusButton(app, tower, i):
    """'+' button that buys a rank for move i (gray if maxed or too
    expensive), with its price underneath."""
    cx, cy = plusButtonCenter(i)
    cost = tower.rankCost(i)
    canBuy = cost != None and app.pokepoints >= cost
    drawRect(cx, cy, plusW, moveRowH, fill=brownColor if canBuy else 'gray',
             border=darkBrownColor, borderWidth=2, align='center')
    drawLabel('+' if cost != None else 'MAX', cx, cy - 4,
              size=16 if cost != None else 9, bold=True, fill='white')
    if cost != None:
        drawLabel(f'{cost}P', cx, cy + 9, size=8, fill='white')

def drawLearnPrompt(tower):
    """Orange instructions for the 'forget a move' choice."""
    newMove = tower.pendingMoves[0]
    drawLabel(f'{tower.name} wants to learn {newMove}!', sidebarCx, 574,
              size=13, bold=True, fill='darkOrange')
    drawLabel('Click a move to forget it', sidebarCx, 592, size=13,
              bold=True, fill='darkOrange')
    drawLabel('(click NEW to skip it)', sidebarCx, 609, size=12,
              fill='darkOrange')

def drawShopButtons(app, tower):
    """'Level Up' (with its price) and 'Sell' (with the refund)."""
    cost = tower.levelCost()
    canLevel = cost != None and app.pokepoints >= cost
    levelText = f'{cost}P' if cost != None else 'MAX'
    app.levelButton.draw(app.hoveredLabel == 'Level Up', enabled=canLevel,
                         subLabel=levelText)
    app.sellButton.draw(app.hoveredLabel == 'Sell',
                        subLabel=f'+{tower.sellValue()}P')

# ===================================================================
# Dragging, offers, pause menu
# ===================================================================

def drawDragCopy(app):
    """The Pokémon being dragged, with a green (can place) or red
    (can't) ring."""
    outline = 'lime' if app.dragValid else 'red'
    drawImage(spriteFile(app.dragName, 'idle', 'down', app.animTimer),
              app.dragX, spriteDrawY(app.dragName, app.dragY, spriteSize),
              width=spriteSize, height=spriteSize, align='center')
    # the ring is exactly the area that must stay clear (towerRadius)
    drawCircle(app.dragX, app.dragY, towerRadius, fill=None,
               border=outline, borderWidth=4)

def drawOffers(app):
    """'Pick 1 of 3' popup after a boss wave (the game waits)."""
    drawRect(0, 0, mapWidth, canvasHeight, fill='black', opacity=55)
    drawLabel('A new Pokémon wants to join you!', mapWidth / 2, 215,
              size=28, bold=True, fill='white')
    if None in app.roster:
        subtitle = 'Click one to add it to your team'
    else:
        subtitle = 'Your team is full: click one, then pick who it replaces'
    drawLabel(subtitle, mapWidth / 2, 248, size=16, fill='white')
    app.skipButton.draw(app.hoveredLabel == 'Skip')
    for i in range(len(app.offers)):
        name = app.offers[i]
        cx, cy = offerCenter(i)
        drawRect(cx, cy, offerW, offerH, fill=paperColor, border=brownColor,
                 borderWidth=4, align='center')
        drawImage(spriteFile(name, 'idle', 'down', app.animTimer), cx,
                  cy - 40, width=110, height=110, align='center')
        types = '/'.join(pokemonData[name]['types']).title()
        archetype = evolutionLines[name]['archetype']
        drawLabel(name, cx, cy + 30, size=18, bold=True)
        drawLabel(types, cx, cy + 52, size=13)
        drawLabel(f'{archetype}  {placementCost(name)}P', cx, cy + 72,
                  size=13)

def drawReplacePrompt(app):
    """Full roster: asks which roster Pokémon the chosen offer replaces
    (the roster slots get orange rings in drawRosterView)."""
    drawRect(0, 0, mapWidth, canvasHeight, fill='black', opacity=55)
    drawLabel(f'Who should {app.chosenOffer} replace?', mapWidth / 2, 330,
              size=28, bold=True, fill='white')
    drawLabel('Click a Pokémon in your team on the right', mapWidth / 2,
              365, size=16, fill='white')
    drawLabel('(Pokémon already on the map stay)', mapWidth / 2, 390,
              size=14, fill='white')
    app.skipButton.draw(app.hoveredLabel == 'Skip')

def drawHowToLink():
    """A small underlined 'How to Play' in the top right of the map."""
    drawLabel('How to Play', howToLinkRight, howToLinkY, size=14, bold=True,
              fill='white', border='black', borderWidth=0.4, align='right')
    drawLine(howToLinkRight - howToLinkW + 4, howToLinkY + 10,
             howToLinkRight, howToLinkY + 10, fill='white', lineWidth=2)

def drawHandButton(app):
    """TP3: the 'Hand: ON/OFF' toggle left of How to Play. While the
    webcam is starting (or can't start) it says so under it."""
    isOn = app.handPointer != None
    drawRect(handButtonX, handButtonY, handButtonW, handButtonH,
             fill='gold' if isOn else 'black', opacity=80,
             border='white', borderWidth=1, align='center')
    drawLabel('Hand: ON' if isOn else 'Hand: OFF', handButtonX, handButtonY,
              size=13, bold=True, fill='black' if isOn else 'white')
    tracker = app.handTracker
    if isOn and tracker != None and tracker.status != 'on':
        if tracker.status == 'starting':
            text = 'camera starting...'
        else:
            text = f'camera off: {tracker.problem}'
        drawLabel(text, handButtonX + handButtonW / 2, handButtonY + 22,
                  size=12, bold=True, fill='white', border='black',
                  borderWidth=0.3, align='right')

def drawHandPointer(app):
    """TP3: the small circle at the index fingertip (gold while
    pinching), with the hover-click arc filling up around it."""
    pointer = app.handPointer
    if pointer == None or pointer.x == None:
        return
    x, y = pointer.x, pointer.y
    fraction = pointer.hoverFraction(time.time())
    if fraction > 0:
        ringSize = 2 * pointerRadius + 22
        drawCircle(x, y, ringSize / 2, fill=None, border='white',
                   borderWidth=3, opacity=50)
        # a wedge from the top, clockwise, that grows to a full circle
        drawArc(x, y, ringSize, ringSize, 0, 360 * fraction, fill='gold',
                opacity=70)
    drawCircle(x, y, pointerRadius, fill='gold' if pointer.pinched else
               'white', border='black', borderWidth=2)

def drawHowToOverlay(app):
    """The How to Play guide over the (paused) game, with Close."""
    drawRect(canvasWidth / 2, 380, 760, 440, fill=paperColor,
             border=brownColor, borderWidth=5, align='center')
    drawLabel('How to Play', canvasWidth / 2, 195, size=32, bold=True,
              fill=darkBrownColor)
    drawHowToGuide(canvasWidth / 2, 245, darkBrownColor)
    app.howToCloseButton.draw(app.hoveredLabel == 'Close')

def drawPauseMenu(app):
    """Dimmed screen with the pause menu, its settings page, or the
    How to Play guide."""
    drawRect(0, 0, canvasWidth, canvasHeight, fill='black', opacity=55)
    if app.pauseView == 'howTo':
        drawHowToOverlay(app)
        return
    drawRect(canvasWidth / 2, 390, 420, 360, fill=paperColor,
             border=brownColor, borderWidth=5, align='center')
    if app.pauseView == 'menu':
        drawLabel('Paused', canvasWidth / 2, 245, size=32, bold=True,
                  fill=darkBrownColor)
        for button in app.pauseButtons:
            button.draw(button.label == app.hoveredLabel)
    else:
        drawLabel('Settings', canvasWidth / 2, 245, size=32, bold=True,
                  fill=darkBrownColor)
        drawSoundButtons(app, app.pauseSoundButtons)
        drawVolumeSlider(app, canvasWidth / 2, app.pauseSliderY,
                         darkBrownColor)
        app.pauseBackButton.draw(app.hoveredLabel == 'Back')
