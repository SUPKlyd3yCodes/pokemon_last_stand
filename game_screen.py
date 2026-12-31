# game_screen.py -- the CONTROLLER of the tower defense screen ('game').
#
# Game state lives in app (the model). This file changes it on steps,
# clicks and keys; game_draw.py draws it.

from cmu_graphics import *
from data import *
from entities import Tower, Enemy, Impact, Trainer, distance
from ui import *
from game_map import GameMap, makeMapImage
from game_draw import *
from hand_tracker import HandTracker      # TP3: the camera program
from hand_pointer import HandPointer      # TP3: the hand pointer
import time                               # TP3: how long a pinch stays on one
# Import random LAST: cmu_graphics has its own function called random,
# and "from cmu_graphics import *" would replace the random module.
import random

# ===================================================================
# Game state
# ===================================================================

def newGameMap(app):
    """A brand-new random map (Start Game, and key 'g' between waves).
    Its still parts are drawn once into app.mapImage (much faster than
    drawing every shape each frame)."""
    app.gameMap = GameMap(app.seedPicker.randint(0, 999999))
    app.mapImage = makeMapImage(app.gameMap)

def resetGame(app):
    """Called when a game starts, on 'r', on Restart in the pause menu
    and on Play Again. Keeps the same map (app.gameMap)."""
    app.pokepoints = startingPokepoints
    app.lives = startingLives
    resetWaves(app)
    app.towers = []
    app.enemies = []
    app.fainting = []            # fainted enemies spinning out
    app.projectiles = []
    app.impacts = []             # hit bursts growing and fading
    app.roster = list(startingRoster)   # add/replace 1 every boss wave
    app.offers = []              # 3 Pokémon to pick from after a boss
    app.chosenOffer = None       # picked offer waiting for a slot to replace
    app.animTimer = 0            # drives the sidebar's idle animations
    app.trainer = Trainer()      # back to the map center
    app.trainerDx = 0            # WASD held this step (-1, 0 or 1)
    app.trainerDy = 0
    app.catchCooldown = 0        # steps until E can start a battle again
    resetSelection(app)
    makeButtons(app)
    setMusicHeld(app, False)     # not paused anymore: music may play

def resetWaves(app):
    """No wave played yet."""
    app.wave = 0
    app.waveState = 'waiting'    # 'waiting' -> ('intro') -> 'running'
    app.introTimer = 0
    app.spawnTimer = 0
    app.spawnedCount = 0
    app.waveSize = 0
    app.waveEnemies = []         # names of this wave's enemies (planWave)

def resetSelection(app):
    """Nothing selected, dragged, hovered or paused."""
    app.hoverMoveIndex = None    # move row under the mouse (forget move)
    app.dragName = None          # name of the Pokémon being dragged
    app.dragX = 0
    app.dragY = 0
    app.dragValid = False        # green or red ring while dragging
    app.selectedIndex = None     # index in app.towers, or None
    app.paused = False
    app.pauseView = 'menu'       # 'menu' or 'settings'
    app.hoveredLabel = None

def makeButtons(app):
    """Pause menu buttons and the sidebar's Level Up / Sell buttons."""
    cx = canvasWidth / 2
    app.pauseButtons = [Button('Resume', cx, 300, width=260),
                        Button('Restart', cx, 370, width=260),
                        Button('Settings', cx, 440, width=260),
                        Button('Quit to Title', cx, 510, width=260)]
    app.pauseBackButton = Button('Back', cx, 510, width=200)
    app.howToCloseButton = Button('Close', cx, 560, width=200)
    app.pauseSoundButtons = makeSoundButtons(cx, 320)
    app.pauseSliderY = 400       # music volume slider in pause Settings
    app.levelButton = Button('Level Up', levelButtonX, shopButtonY,
                             shopButtonW, shopButtonH, fontSize=15)
    app.sellButton = Button('Sell', sellButtonX, shopButtonY,
                            shopButtonW, shopButtonH, fontSize=15)
    app.skipButton = Button('Skip', mapWidth / 2, skipButtonY, width=180)
    # the X on the selected Pokémon's sidebar (back to the roster)
    app.closeButton = Button('X', closeButtonX, closeButtonY,
                             closeButtonSize, closeButtonSize, fontSize=16)

def startWave(app):
    """Starts the next wave. Only wave 1 lights up the path first;
    later waves start spawning right away."""
    app.wave += 1
    app.waveState = 'intro' if app.wave == 1 else 'running'
    app.introTimer = 0
    app.spawnedCount = 0
    app.spawnTimer = spawnGapSteps(app.wave)   # first one spawns now
    app.waveSize = waveSize(app.wave)          # grows faster after wave 5
    if isBossWave(app.wave):
        app.waveSize += 1                # the boss comes last
    app.waveEnemies = planWave(app)

def planWave(app):
    """-> the names of every enemy of this wave, in spawn order (picked
    when the wave starts so their sprites can be loaded a few spawns
    before they walk in; see preloadNextEnemy).
    Enemies come from the evolution lines unlocked by this wave. Their
    level rises each wave, and a high enough level means an evolved
    form (e.g. Rattata becomes Raticate at Lv 20). On a boss wave the
    last one is the boss: a random fully evolved Pokémon."""
    names = []
    lines = unlockedLines(app.wave)
    for i in range(app.waveSize):
        lineName = random.choice(lines)
        if isBossWave(app.wave) and i == app.waveSize - 1:
            names.append(finalStage(lineName))
        else:
            names.append(stageAtLevel(lineName, enemyLevel(app.wave, False)))
    return names

def spawnEnemy(app):
    """Sends out the next planned enemy of this wave."""
    # on a boss wave, the last enemy to spawn is the boss
    isBoss = (isBossWave(app.wave) and
              app.spawnedCount == app.waveSize - 1)
    level = enemyLevel(app.wave, isBoss)
    name = app.waveEnemies[app.spawnedCount]
    preloadPokemon(name, enemySpriteStates)   # usually already done
    app.enemies.append(Enemy(name, app.gameMap, isBoss, level,
                             enemyHpMultiplierAt(app.wave)))
    app.spawnedCount += 1

def finishWave(app):
    """Wave cleared: bonus Poképoints, then win / new Pokémon / next."""
    app.pokepoints += waveBonus(app.wave)
    if app.wave == finalWave:
        endGame(app, True)
    elif isBossWave(app.wave):
        app.offers = makeOffers(app)
        app.waveState = 'offer'          # waits until the player picks
        app.selectedIndex = None         # sidebar shows the roster
        app.dragName = None
        setMusicHeld(app, True)          # the game is frozen meanwhile
    else:
        app.waveState = 'waiting'

def makeOffers(app):
    """-> up to 3 random first-stage Pokémon the player doesn't have."""
    owned = [name for name in app.roster if name != None]
    # evolutionLines is keyed by each line's first-stage name
    choices = [lineName for lineName in evolutionLines
               if lineName not in owned]
    offers = random.sample(choices, min(offerCount, len(choices)))
    for lineName in offers:      # the cards show them; placing one may
        preloadLine(lineName)    # evolve it later
    return offers

def takeOffer(app, name):
    """Adds the chosen Pokémon to the first empty roster slot. If the
    roster is full, the player clicks a roster slot to replace next."""
    if None in app.roster:
        app.roster[app.roster.index(None)] = name
        closeOffers(app)
    else:
        app.chosenOffer = name
        app.waveState = 'replace'

def replaceRosterSlot(app, i):
    """Puts the chosen offer in roster slot i. Pokémon already placed
    on the map stay; this only changes what can be placed next."""
    app.roster[i] = app.chosenOffer
    closeOffers(app)

def closeOffers(app):
    """Done picking (or skipped): back to the 'Start Wave?' prompt."""
    app.offers = []
    app.chosenOffer = None
    app.hoveredLabel = None
    app.waveState = 'waiting'
    setMusicHeld(app, False)

def endGame(app, won):
    """Shows the results screen."""
    setHandControl(app, False)   # the webcam goes off with the game
    app.resultWon = won
    app.resultWave = app.wave
    changeScreen(app, 'results')

def isValidPlacement(app, name, x, y):
    """-> False (red) if the player can't afford it, or it is off the
    map / on the sidebar, on the path or a house, or on top of another
    Pokémon. Otherwise True (green)."""
    if app.pokepoints < placementCost(name):
        return False
    if not app.gameMap.isPlaceable(x, y, towerRadius):
        return False
    for tower in app.towers:
        # two circles of radius towerRadius overlap if their centers are
        # closer than the sum of the radii
        if distance(x, y, tower.x, tower.y) < 2 * towerRadius:
            return False
    return True

# ===================================================================
# Controller: steps
# ===================================================================

def game_onStep(app):
    """One frame of the game (frozen while paused or picking a reward)."""
    updateFps(app)               # counts frames even while paused
    updateMusic(app)             # next track in the queue when one ends
    updateHandPointer(app)       # TP3 (works in the pause menu too)
    if app.paused or app.waveState in ('offer', 'replace'):
        app.trainerDx = app.trainerDy = 0   # the trainer freezes too
        return
    app.animTimer += 1
    if app.catchCooldown > 0:    # game time: frozen while paused
        app.catchCooldown -= 1
    updateTrainer(app)
    updateWaveState(app)
    updateEnemies(app)
    updateFainting(app)
    for tower in app.towers:
        tower.step(app.enemies, app.projectiles)
    updateProjectiles(app)
    updateImpacts(app)
    if app.dragName != None:      # Poképoints may change mid-drag
        app.dragValid = isValidPlacement(app, app.dragName, app.dragX,
                                         app.dragY)
    if app.lives <= 0:
        endGame(app, False)
    # the wave is over once every enemy has spawned and none are left
    elif (app.waveState == 'running' and
          app.spawnedCount == app.waveSize and app.enemies == []):
        finishWave(app)

def updateTrainer(app):
    """Walks the trainer by the keys held this step, then forgets
    them (game_onKeyHold sets them again while they are held)."""
    app.trainer.move(app.trainerDx, app.trainerDy)
    app.trainerDx = app.trainerDy = 0

def updateWaveState(app):
    """Runs the wave-1 intro timer, then spawns one enemy every
    spawnGapSteps(wave) steps until the wave is complete."""
    if app.waveState == 'intro':
        app.introTimer += 1
        if app.introTimer >= introSteps:
            app.waveState = 'running'
    elif app.waveState == 'running' and app.spawnedCount < app.waveSize:
        app.spawnTimer += 1
        if app.spawnTimer >= spawnGapSteps(app.wave):
            spawnEnemy(app)
            app.spawnTimer = 0
        preloadNextEnemy(app)

def preloadNextEnemy(app):
    """Loads at most ONE new Pokémon per step: the first of the next
    few enemies to spawn whose images aren't loaded yet. Loading one
    at a time spreads the disk reads out (small ~0.08 s pauses instead
    of one long freeze when the wave starts)."""
    upcoming = app.waveEnemies[app.spawnedCount:
                               app.spawnedCount + preloadAheadCount]
    for name in upcoming:
        if not isLoaded(name, enemySpriteStates):
            preloadPokemon(name, enemySpriteStates)
            return

def updateFainting(app):
    """Fainted enemies spin and fade for a moment, then disappear."""
    for enemy in list(app.fainting):
        enemy.faintTimer += 1
        if enemy.faintTimer >= faintSteps:
            app.fainting.remove(enemy)

def updateEnemies(app):
    """Moves every enemy (which also runs its status). Ones that faint
    from burn or poison reward the Pokémon that caused the status; ones
    that escape cost lives."""
    for enemy in list(app.enemies):   # copy, since we remove while looping
        enemy.move()
        if enemy.isFainted():
            faintEnemy(app, enemy, enemy.statusTower)
        elif enemy.reachedEnd():
            app.enemies.remove(enemy)
            app.lives -= enemy.livesCost()

def updateProjectiles(app):
    """Moves every projectile toward its target. If the target is gone
    (fainted or escaped) the projectile is deleted; if it reaches the
    target, the target is damaged and knocked back, and a burst starts
    where it hit."""
    for projectile in list(app.projectiles):
        enemy = projectile.target
        if enemy not in app.enemies:
            app.projectiles.remove(projectile)
        elif projectile.move():
            projectile.hit()
            app.projectiles.remove(projectile)
            app.impacts.append(Impact(projectile.x, projectile.y,
                                      projectile.moveType))
            if enemy.isFainted():
                faintEnemy(app, enemy, projectile.tower)

def updateImpacts(app):
    """Every burst gets one step older; faded ones are removed."""
    for impact in list(app.impacts):
        impact.step()
        if impact.isDone():
            app.impacts.remove(impact)

def faintEnemy(app, enemy, tower):
    """The enemy fainted: reward Poképoints, and XP for the tower that
    landed the hit (or caused the burn / poison), and start the
    spin-out animation. If that tower was sold meanwhile, the player
    still gets the Poképoints but no one gets the XP."""
    app.enemies.remove(enemy)
    app.fainting.append(enemy)
    app.pokepoints += faintReward(enemy.name)
    if tower in app.towers:
        tower.gainXP(faintXP(enemy.name, enemy.level))

# ===================================================================
# Controller: the sidebar shop (level up, move ranks, sell)
# ===================================================================

def selectedTower(app):
    """-> the selected Tower, or None."""
    if app.selectedIndex == None:
        return None
    return app.towers[app.selectedIndex]

def buyLevel(app, tower):
    """Spends Poképoints on one level, if the player can afford it."""
    cost = tower.levelCost()
    if cost != None and app.pokepoints >= cost:
        app.pokepoints -= cost
        tower.buyLevel()

def buyMoveRank(app, tower, moveIndex):
    """Spends Poképoints on +1 rank (+3 power) for a move."""
    cost = tower.rankCost(moveIndex)
    if cost != None and app.pokepoints >= cost:
        app.pokepoints -= cost
        tower.upgradeMove(moveIndex)

def sellTower(app, tower):
    """Removes the tower and refunds half of everything spent on it."""
    app.pokepoints += tower.sellValue()
    app.towers.remove(tower)
    app.selectedIndex = None
    app.hoveredLabel = None

def isInBox(mouseX, mouseY, cx, cy, width, height):
    """-> True if the mouse is inside the box centered at (cx, cy)."""
    return (abs(mouseX - cx) <= width / 2 and
            abs(mouseY - cy) <= height / 2)

def moveRowAt(app, mouseX, mouseY):
    """-> index of the move row under the mouse while the selected
    tower has a new move waiting (row len(moves) = the new move), or
    None."""
    tower = selectedTower(app)
    if tower == None or not tower.canUpgrade():
        return None
    for i in range(len(tower.moves) + 1):
        cx, cy = moveRowCenter(i)
        if isInBox(mouseX, mouseY, cx, cy, moveRowW, moveRowH):
            return i
    return None

def plusButtonAt(app, mouseX, mouseY):
    """-> index of the '+' rank button under the mouse, or None. The
    buttons are hidden while a new move is waiting."""
    tower = selectedTower(app)
    if tower == None or tower.canUpgrade():
        return None
    for i in range(len(tower.moves)):
        cx, cy = plusButtonCenter(i)
        if isInBox(mouseX, mouseY, cx, cy, plusW, moveRowH):
            return i
    return None

def pressSidebarDetail(app, mouseX, mouseY):
    """Clicks on the selected Pokémon's sidebar. -> True if handled."""
    tower = selectedTower(app)
    row = moveRowAt(app, mouseX, mouseY)
    plus = plusButtonAt(app, mouseX, mouseY)
    if tower != None and app.closeButton.contains(mouseX, mouseY):
        app.selectedIndex = None          # X: back to the roster
        app.hoverMoveIndex = None
        app.hoveredLabel = None
    elif row != None:
        # clicked a move: forget it (or the new move) to finish learning
        tower.forgetMove(row)
        app.hoverMoveIndex = None
    elif plus != None:
        buyMoveRank(app, tower, plus)
    elif tower != None and app.levelButton.contains(mouseX, mouseY):
        buyLevel(app, tower)
    elif tower != None and app.sellButton.contains(mouseX, mouseY):
        sellTower(app, tower)
    else:
        return False
    return True

# ===================================================================
# Controller: mouse and keys
# ===================================================================

def game_onMousePress(app, mouseX, mouseY):
    """Handles a click: pause menu, reward cards, sidebar, HUD, then
    the map (select a Pokémon or start dragging from the roster)."""
    if app.paused:
        pauseMenuPress(app, mouseX, mouseY)
    elif app.waveState in ('offer', 'replace'):
        pressOffers(app, mouseX, mouseY)
    elif pressSidebarDetail(app, mouseX, mouseY):
        return
    elif (hamburgerX <= mouseX <= hamburgerX + hamburgerSize and
          hamburgerY <= mouseY <= hamburgerY + hamburgerSize):
        pauseGame(app)
    elif isInBox(mouseX, mouseY, howToLinkRight - howToLinkW / 2,
                 howToLinkY, howToLinkW, howToLinkH):
        pauseGame(app)                 # the guide pauses the game
        app.pauseView = 'howTo'
    elif isInBox(mouseX, mouseY, handButtonX, handButtonY, handButtonW,
                 handButtonH):
        setHandControl(app, app.handPointer == None)   # TP3: ON <-> OFF
    elif (app.waveState == 'waiting' and
          isInBox(mouseX, mouseY, yesCx, yesCy, yesW, yesH)):
        startWave(app)
    elif not pressTower(app, mouseX, mouseY):
        if app.selectedIndex == None:
            pressRoster(app, mouseX, mouseY)
        app.selectedIndex = None   # clicked elsewhere: back to roster

def pressOffers(app, mouseX, mouseY):
    """After a boss: Skip, a reward card ('offer'), or the roster slot
    to replace ('replace')."""
    if app.skipButton.contains(mouseX, mouseY):
        closeOffers(app)
    elif app.waveState == 'offer':
        for i in range(len(app.offers)):
            cx, cy = offerCenter(i)
            if isInBox(mouseX, mouseY, cx, cy, offerW, offerH):
                takeOffer(app, app.offers[i])
                return
    else:
        for i in range(len(app.roster)):
            cx, cy = rosterSpots[i]
            if distance(mouseX, mouseY, cx, cy) <= rosterRadius:
                replaceRosterSlot(app, i)
                return

def pressTower(app, mouseX, mouseY):
    """Selects a clicked placed Pokémon. -> True if one was clicked."""
    for i in range(len(app.towers)):
        tower = app.towers[i]
        if distance(mouseX, mouseY, tower.x, tower.y) <= towerRadius:
            app.selectedIndex = i
            return True
    return False

def pressRoster(app, mouseX, mouseY):
    """Pressed a Pokémon in the sidebar? Start dragging a copy."""
    for i in range(len(app.roster)):
        name = app.roster[i]
        cx, cy = rosterSpots[i]
        if (name != None and
            distance(mouseX, mouseY, cx, cy) <= rosterRadius):
            app.dragName = name
            app.dragX = mouseX
            app.dragY = mouseY
            app.dragValid = isValidPlacement(app, name, mouseX, mouseY)
            return

def game_onMouseDrag(app, mouseX, mouseY):
    """Moves the dragged copy and recolors its ring (or the music
    volume knob in the pause menu's Settings)."""
    dragVolumeSlider(app, canvasWidth / 2, mouseX)
    if app.dragName != None:
        app.dragX = mouseX
        app.dragY = mouseY
        app.dragValid = isValidPlacement(app, app.dragName, mouseX, mouseY)

def game_onMouseRelease(app, mouseX, mouseY):
    """Drops the dragged copy: placed if valid (green), else it just
    disappears."""
    releaseVolumeSlider(app)
    if app.dragName != None:
        if isValidPlacement(app, app.dragName, mouseX, mouseY):
            app.towers.append(Tower(app.dragName, mouseX, mouseY))
            app.pokepoints -= placementCost(app.dragName)
        app.dragName = None

def game_onMouseMove(app, mouseX, mouseY):
    """Hover highlights (pause menu, shop buttons, move rows)."""
    if app.paused:
        if app.pauseView == 'menu':
            updateHover(app, mouseX, mouseY, app.pauseButtons)
        elif app.pauseView == 'howTo':
            updateHover(app, mouseX, mouseY, [app.howToCloseButton])
        else:
            updateHover(app, mouseX, mouseY,
                        app.pauseSoundButtons + [app.pauseBackButton])
        return
    if app.waveState in ('offer', 'replace'):
        updateHover(app, mouseX, mouseY, [app.skipButton])
        return
    app.hoverMoveIndex = moveRowAt(app, mouseX, mouseY)
    if app.selectedIndex != None:
        updateHover(app, mouseX, mouseY,
                    [app.levelButton, app.sellButton, app.closeButton])

def game_onKeyPress(app, key):
    """p = pause, r = restart, g = new map (between waves), e = battle
    the enemy with the blue ring (next to the trainer)."""
    if key == 'p':
        if app.paused:
            resumeGame(app)
        else:
            pauseGame(app)
    elif key == 'r':
        resetGame(app)
    elif key == 'g' and app.waveState == 'waiting' and not app.paused:
        newGameMap(app)          # new random map (restarts the game)
        resetGame(app)
    elif (key == 'e' and not app.paused and
          app.waveState not in ('offer', 'replace')):
        openBattle(app)

def openBattle(app):
    """Opens the battle screen (battle_screen.py) against the enemy in
    the trainer's zone, if there is one and the catch cooldown is
    over. The tower defense freezes
    because game_onStep doesn't run on another screen."""
    if app.catchCooldown > 0:    # 30 s between battles
        return
    enemy = app.trainer.nearestEnemy(app.enemies)
    if enemy == None:
        return
    app.battleEnemy = enemy      # the wild Pokémon, at its own level
    preloadPokemon(enemy.name)   # its card and the arena use every state
    app.battleView = 'pick'      # first: choose my Pokémon
    app.arena = None
    app.battleTimer = 0
    app.mouseX, app.mouseY = 0, 0
    app.dragName = None          # drop anything being dragged
    app.trainerDx = app.trainerDy = 0
    changeScreen(app, 'battle')

def game_onKeyHold(app, keys):
    """WASD (held) walks the trainer; two keys at once go diagonally.
    Only remembers the direction here; updateTrainer moves him on the
    next step, so he freezes with the rest of the game."""
    if app.paused or app.waveState in ('offer', 'replace'):
        return
    dx, dy = 0, 0
    if 'a' in keys:
        dx -= 1
    if 'd' in keys:
        dx += 1                  # a and d together cancel out
    if 'w' in keys:
        dy -= 1                  # y goes down on screen
    if 's' in keys:
        dy += 1
    app.trainerDx = dx
    app.trainerDy = dy

def pauseGame(app):
    """Pauses (and drops anything being dragged)."""
    app.paused = True
    app.pauseView = 'menu'
    app.dragName = None
    app.hoveredLabel = None
    setMusicHeld(app, True)

def resumeGame(app):
    """Unpauses. The music comes back unless the new-Pokémon popup is
    still open."""
    app.paused = False
    setMusicHeld(app, app.waveState in ('offer', 'replace'))

def pauseMenuPress(app, mouseX, mouseY):
    """Clicks in the pause menu, its settings page, or the How to Play
    guide (Close goes straight back to the game)."""
    if app.pauseView == 'howTo':
        if app.howToCloseButton.contains(mouseX, mouseY):
            app.pauseView = 'menu'
            resumeGame(app)
        return
    if app.pauseView == 'settings':
        pressSoundButtons(app, mouseX, mouseY, app.pauseSoundButtons)
        pressVolumeSlider(app, canvasWidth / 2, app.pauseSliderY, mouseX,
                          mouseY)
        if app.pauseBackButton.contains(mouseX, mouseY):
            app.pauseView = 'menu'     # Back returns to the pause menu
        return
    for button in app.pauseButtons:
        if button.contains(mouseX, mouseY):
            if button.label == 'Resume':
                resumeGame(app)
            elif button.label == 'Restart':
                resetGame(app)
            elif button.label == 'Settings':
                app.pauseView = 'settings'
            elif button.label == 'Quit to Title':
                setMusicHeld(app, False)   # menus always play the music
                setHandControl(app, False)
                changeScreen(app, 'title')

# ===================================================================
# TP3: the hand pointer on the map (hand_pointer.py)
# ===================================================================

# ---------------- the webcam: one for the whole game ----------------
# Opened in the background when the game starts (Camera ON in Settings)
# and kept open, so a battle or the Hand pointer can use it at once. It
# only does the slow work (MediaPipe + the model) while something needs
# it (updateCameraUse); otherwise it just keeps grabbing frames.

def startCamera(app):
    """Opens the webcam in the background if it isn't open yet (also
    tries again if it turned off, e.g. no webcam was found before)."""
    if app.handTracker == None or app.handTracker.status == 'off':
        app.handTracker = HandTracker()
        app.handTracker.start()
    updateCameraUse(app)

def closeCamera(app):
    """Closes the webcam (Camera turned OFF in Settings)."""
    setHandControl(app, False)
    if app.handTracker != None:
        app.handTracker.stop()
        app.handTracker = None

def updateCameraUse(app):
    """The slow part runs only while the Hand pointer is ON or a battle
    uses the camera."""
    if app.handTracker != None:
        app.handTracker.setProcessing(app.handPointer != None or
                                      app.battleUsesCamera)

def setHandControl(app, on):
    """Turns the hand pointer on (opens the webcam if it isn't open
    yet) or off (the webcam stays open if Camera is ON in Settings, so
    turning Hand on again is instant)."""
    if on and app.handPointer == None:
        app.handPointer = HandPointer()
        app.handDragging = False
        app.handPickSlot = None          # roster slot a held pinch is on
        app.handPickStart = 0            # when it got there
        startCamera(app)
    elif not on and app.handPointer != None:
        if app.handDragging:
            app.dragName = None          # drop what the hand was holding
        app.handPointer = None
        app.handDragging = False
        if app.cameraOn:
            updateCameraUse(app)         # stays open, stops processing
        elif app.handTracker != None:
            app.handTracker.stop()       # it was only open for the Hand
            app.handTracker = None

def updateHandPointer(app):
    """Does what the hand pointer says, with the same functions the
    mouse uses: move = hover highlights, a finished hover = a click,
    a pinch on a roster Pokémon = pick it up / drag / place it."""
    if app.handPointer == None or app.handTracker == None:
        return
    def clickable(x, y):
        return isClickableAt(app, x, y)
    actions = app.handPointer.update(app.handTracker.latest(), clickable)
    for (kind, x, y) in actions:
        if kind == 'move':
            game_onMouseMove(app, x, y)
        elif kind == 'click':
            game_onMousePress(app, x, y)
            game_onMouseRelease(app, x, y)
        elif kind == 'pinchStart':
            app.handPickSlot = None
            handPickUp(app, x, y)
        elif kind == 'drag' and app.handDragging:
            game_onMouseDrag(app, x, y)
        elif kind == 'drag' and app.dragName == None:
            # already pinching, not holding anything yet: staying on a
            # roster Pokémon for pinchPickUpSeconds picks it up (no need
            # to start the pinch on it; just passing over one doesn't)
            slot = rosterSlotAt(app, x, y)
            if slot != app.handPickSlot:
                app.handPickSlot = slot
                app.handPickStart = time.time()
            elif (slot != None and
                  time.time() - app.handPickStart >= pinchPickUpSeconds):
                handPickUp(app, x, y)
                app.handPickSlot = None
        elif kind == 'pinchEnd' and app.handDragging:
            game_onMouseRelease(app, x, y)   # places it if the ring is green
            app.handDragging = False
        elif kind == 'lost' and app.handDragging:
            app.dragName = None              # hand left the camera: cancel
            app.handDragging = False

def rosterSlotAt(app, x, y):
    """-> the index of the roster Pokémon at (x, y) (an empty slot
    doesn't count), or None."""
    for i in range(len(app.roster)):
        cx, cy = rosterSpots[i]
        if (app.roster[i] != None and
            distance(x, y, cx, cy) <= rosterRadius):
            return i
    return None

def handPickUp(app, x, y):
    """Picks up the roster Pokémon under the hand pointer, if there is
    one: when a pinch starts, or while a pinch is held and the pointer
    moves onto one. Only where the mouse could pick one up too: the
    roster shows when nothing is selected, paused or being picked."""
    if (not app.paused and app.selectedIndex == None and
        app.waveState not in ('offer', 'replace')):
        pressRoster(app, x, y)
        app.handDragging = (app.dragName != None)

def isClickableAt(app, x, y):
    """-> True if a click at (x, y) would do something: the same places
    game_onMousePress checks, without doing them. The hand's hover-click
    only fills up over these. (The roster isn't here: pinch picks those
    up.)"""
    if app.paused:
        if app.pauseView == 'howTo':
            buttons = [app.howToCloseButton]
        elif app.pauseView == 'settings':
            buttons = app.pauseSoundButtons + [app.pauseBackButton]
        else:
            buttons = app.pauseButtons
        return buttonAt(buttons, x, y)
    if app.waveState == 'offer':
        for i in range(len(app.offers)):
            cx, cy = offerCenter(i)
            if isInBox(x, y, cx, cy, offerW, offerH):
                return True
        return app.skipButton.contains(x, y)
    if app.waveState == 'replace':
        for (cx, cy) in rosterSpots:
            if distance(x, y, cx, cy) <= rosterRadius:
                return True
        return app.skipButton.contains(x, y)
    if moveRowAt(app, x, y) != None or plusButtonAt(app, x, y) != None:
        return True
    if (selectedTower(app) != None and
        buttonAt([app.levelButton, app.sellButton, app.closeButton], x, y)):
        return True
    hamburgerCenter = hamburgerSize / 2
    if (isInBox(x, y, hamburgerX + hamburgerCenter,
                hamburgerY + hamburgerCenter, hamburgerSize, hamburgerSize) or
        isInBox(x, y, howToLinkRight - howToLinkW / 2, howToLinkY,
                howToLinkW, howToLinkH) or
        isInBox(x, y, handButtonX, handButtonY, handButtonW, handButtonH)):
        return True
    if (app.waveState == 'waiting' and
        isInBox(x, y, yesCx, yesCy, yesW, yesH)):
        return True
    for tower in app.towers:
        if distance(x, y, tower.x, tower.y) <= towerRadius:
            return True
    return False

def buttonAt(buttons, x, y):
    """-> True if (x, y) is on one of these buttons."""
    for button in buttons:
        if button.contains(x, y):
            return True
    return False

# ===================================================================
# View (see game_draw.py)
# ===================================================================

def game_redrawAll(app):
    """Draws the game screen."""
    drawGameScreen(app)
