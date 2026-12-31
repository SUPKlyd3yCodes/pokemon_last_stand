# main.py -- Pokémon: Last Stand, a 15-112 Term Project
#
# This file starts the app and holds the menu screens (title,
# settings, credits, results). Run from inside the project folder:
#   python main.py
#
# Files:
#   main.py           app start + title, settings, credits, results
#   game_screen.py    the tower defense screen: controller ('game')
#   game_draw.py      the tower defense screen: view and layout
#   entities.py       Tower, Enemy, Projectile, Impact (core algorithms)
#   data.py           Pokémon data, type chart, and all game numbers
#   ui.py             Button, Cloud, background, sounds, shared helpers
#   game_map.py       GameMap(seed): Voronoi town + BFS routes + road
#                     network + decorations + drawing
#   effects_draw.py   projectile shapes (one per type) and hit bursts
#   battle_screen.py  the battle / catching screen ('battle'), opened
#                     with E next to an enemy
#   battle.py         the battle's model: Fighter, Arena, wild AI
#   catch_formula.py  the catch chance and the one-roll catch
#
# TP3 (hand gestures in the battle arena, needs the .venv, see README):
#   gesture_features.py   21 hand points -> 42 numbers (shared)
#   record_gestures.py    tool: record my gestures to game_gestures.csv
#   train_gestures.py     tool: train the 1D CNN -> game_gestures.keras
#   hand_tracker.py       starts hand_camera.py, reads its results
#   hand_camera.py        its own program: webcam + MediaPipe + model
#   gesture_controller.py stable gestures + fist-then-flick throw
#
# Image sources are cited on the Credits screen.

from cmu_graphics import *
from data import *
from ui import *
from game_screen import *
from battle_screen import *
# Import random LAST: cmu_graphics has its own function called random,
# and the "import *" lines above would replace the random module with it.
import random

def onAppStart(app):
    """Sets up the window, title screen, buttons and the first map."""
    # The MVC checker hashes all of app twice per frame, which slows the
    # game down. Turned off, as cmu_graphics suggests for large models.
    app.disableMvcChecker = True
    app.width = canvasWidth
    app.height = canvasHeight
    app.stepsPerSecond = stepsPerSecond

    # Scale the logo to 520px wide while keeping its proportions.
    logoW, logoH = getImageSize(logoPath)
    app.logoWidth = 520
    app.logoHeight = logoH * app.logoWidth / logoW
    preloadSprites()          # every sprite loaded now, not mid-wave
    resetFps(app)

    app.clouds = makeClouds(app)
    makeMenuButtons(app)
    app.hoveredLabel = None   # label of the button under the mouse, or None
    app.resultWon = False     # shown on the results screen
    app.resultWave = 0
    app.seedPicker = random.Random()   # picks the seed of each new map
    # music starts ON and stays as chosen until the app closes
    app.musicOn = True
    app.musicHeld = False      # True while the game is paused / popup
    # TP3: hand gestures in the battle arena (Settings -> Camera)
    app.cameraOn = True
    app.handTracker = None     # the camera program (battles, Hand button)
    app.handPointer = None     # the map's hand pointer while Hand is ON
    app.handDragging = False   # True while a pinch holds a roster Pokémon
    app.battleUsesCamera = False   # True during a battle with Camera ON
    if app.cameraOn:
        startCamera(app)       # opens the webcam in the background now
    loadMusic(app)             # map music queue + battle music, 30%
    newGameMap(app)
    resetGame(app)

def makeClouds(app):
    """-> 8 clouds at random spots, sizes and speeds."""
    clouds = []
    for i in range(8):
        x = random.randint(0, app.width)
        y = random.randint(40, 330)
        size = random.uniform(0.8, 1.6)
        speed = random.uniform(18, 60) / stepsPerSecond   # px per step
        clouds.append(Cloud(x, y, size, speed))
    return clouds

def makeMenuButtons(app):
    """Makes the buttons of the title, settings/credits and results
    screens and stores them in app."""
    cx = app.width / 2
    app.titleButtons = [
        Button('Start Game',  cx, 380, width=280, height=54),
        Button('How to Play', cx, 445, width=280, height=54),
        Button('Settings',    cx, 510, width=280, height=54),
        Button('Credits',     cx, 575, width=280, height=54),
        Button('Quit Game',   cx, 640, width=280, height=54),
    ]
    app.backButton = Button('Back', cx, 660, width=180)
    app.settingsButtons = makeSoundButtons(cx, 300)
    app.settingsSliderY = 380   # the music volume slider, under it
    app.cameraButton = Button('Camera', cx, 475, width=280, height=58)
    app.resultButtons = [Button('Play Again', cx, 470, width=260),
                         Button('Title', cx, 540, width=260)]

def drawPlaceholderScreen(app, title, lines):
    """Draws a title, some lines of text and a Back button over the
    sunset (used by the How to Play, Settings and Credits screens)."""
    drawBackground(app)
    drawRect(app.width / 2, 340, 700, 440, fill='black', opacity=45,
             align='center')
    drawLabel(title, app.width / 2, 170, size=48, bold=True,
              fill=rgb(255, 215, 80), border=rgb(70, 40, 20), borderWidth=2)
    for i in range(len(lines)):
        drawLabel(lines[i], app.width / 2, 240 + i * 30, size=18,
                  fill='white')
    app.backButton.draw(app.hoveredLabel == 'Back')

# --------------------------------------------------------------------
# Title screen
# --------------------------------------------------------------------

def title_onStep(app):
    """Drifts the clouds and keeps the music queue going."""
    moveClouds(app)
    updateMusic(app)

def title_onMouseMove(app, mouseX, mouseY):
    """Highlights the button under the mouse."""
    updateHover(app, mouseX, mouseY, app.titleButtons)

def title_onMousePress(app, mouseX, mouseY):
    """Handles the title buttons."""
    for button in app.titleButtons:
        if button.contains(mouseX, mouseY):
            if button.label == 'Start Game':
                newGameMap(app)        # a new random town every game
                resetGame(app)
                changeScreen(app, 'game')
            elif button.label == 'How to Play':
                changeScreen(app, 'howTo')
            elif button.label == 'Settings':
                changeScreen(app, 'settings')
            elif button.label == 'Credits':
                changeScreen(app, 'credits')
            elif button.label == 'Quit Game':
                app.quit()

def title_redrawAll(app):
    """Draws the logo, title, Pikachu and the menu buttons."""
    drawBackground(app)
    # Pokémon logo, top middle
    drawImage(logoPath, app.width / 2, 120, width=app.logoWidth,
              height=app.logoHeight, align='center')
    # "LAST STAND" title, with a dark shadow drawn first underneath
    drawLabel('LAST STAND', app.width / 2 + 4, 289, size=72, bold=True,
              fill=rgb(60, 25, 15))
    drawLabel('LAST STAND', app.width / 2, 285, size=72, bold=True,
              fill=rgb(255, 215, 80), border=rgb(110, 50, 20),
              borderWidth=2)
    # Big Pikachu in the bottom-right corner. Its top-left corner is
    # placed at (900, 380); the tail and lower body go past the edges
    # of the screen on purpose so the face is the focus. Drawn before
    # the buttons so the buttons stay on top.
    drawImage(pikachuPath, 900, 380, width=440, height=452,
              align='left-top')
    for button in app.titleButtons:
        button.draw(button.label == app.hoveredLabel)

# --------------------------------------------------------------------
# Settings (Music and Camera toggles) and Credits
# --------------------------------------------------------------------

def backButtonMouseMove(app, mouseX, mouseY):
    """Highlights the Back button."""
    updateHover(app, mouseX, mouseY, [app.backButton])

def backButtonMousePress(app, mouseX, mouseY):
    """Back button -> title screen."""
    if app.backButton.contains(mouseX, mouseY):
        changeScreen(app, 'title')

def settings_onStep(app):
    """Drifts the clouds and keeps the music queue going."""
    moveClouds(app)
    updateMusic(app)

def settings_onMouseMove(app, mouseX, mouseY):
    """Highlights the toggle or Back button under the mouse."""
    updateHover(app, mouseX, mouseY, app.settingsButtons +
                [app.cameraButton, app.backButton])

def settings_onMousePress(app, mouseX, mouseY):
    """Music and Camera toggles, and Back to the title screen. (The
    pause menu has its own copy of these buttons, whose Back returns to
    the pause menu.)"""
    pressSoundButtons(app, mouseX, mouseY, app.settingsButtons)
    if app.cameraButton.contains(mouseX, mouseY):
        app.cameraOn = not app.cameraOn    # hand gestures in battles
        if app.cameraOn:
            startCamera(app)   # opens it in the background
        else:
            closeCamera(app)   # closes it (and turns the Hand pointer off)
    pressVolumeSlider(app, app.width / 2, app.settingsSliderY, mouseX,
                      mouseY)
    backButtonMousePress(app, mouseX, mouseY)

def settings_onMouseDrag(app, mouseX, mouseY):
    """Drags the music volume knob."""
    dragVolumeSlider(app, app.width / 2, mouseX)

def settings_onMouseRelease(app, mouseX, mouseY):
    releaseVolumeSlider(app)

def settings_redrawAll(app):
    """Draws the settings page."""
    drawPlaceholderScreen(app, 'Settings', [])
    drawSoundButtons(app, app.settingsButtons)
    drawVolumeSlider(app, app.width / 2, app.settingsSliderY, 'white')
    app.cameraButton.draw(app.hoveredLabel == 'Camera',
                          subLabel='ON' if app.cameraOn else 'OFF')

# --------------------------------------------------------------------
# How to Play screen (just the controls)
# --------------------------------------------------------------------

def howTo_onStep(app):
    """Drifts the clouds and keeps the music queue going."""
    moveClouds(app)
    updateMusic(app)

def howTo_onMouseMove(app, mouseX, mouseY):
    backButtonMouseMove(app, mouseX, mouseY)

def howTo_onMousePress(app, mouseX, mouseY):
    backButtonMousePress(app, mouseX, mouseY)

def howTo_redrawAll(app):
    """The controls in two columns (drawHowToGuide in ui.py, the same
    guide as the in-game How to Play)."""
    drawPlaceholderScreen(app, 'How to Play', [])
    drawHowToGuide(app.width / 2, 235, 'white')

def credits_onStep(app):
    """Drifts the clouds and keeps the music queue going."""
    moveClouds(app)
    updateMusic(app)

def credits_onMouseMove(app, mouseX, mouseY):
    """Highlights the Back button."""
    backButtonMouseMove(app, mouseX, mouseY)

def credits_onMousePress(app, mouseX, mouseY):
    """Handles the Back button."""
    backButtonMousePress(app, mouseX, mouseY)

def credits_redrawAll(app):
    """Draws the credits and image sources."""
    drawPlaceholderScreen(app, 'Credits', [
        'Made for 15-112 (CMU-Q)',
        '',
        'Pokémon logo: Wikimedia Commons (public domain)',
        'Pikachu image: i.redd.it/hzebuu38durb1.jpg',
        '(background removed; used for educational purposes)',
        'Pokémon sprites: PMD Sprite Collab (sprites.pmdcollab.org)',
        'Trainer sprites: pret/pokefirered (edited / mirrored)',
        'Base stats and types: Bulbapedia / PokeAPI',
        'Pokémon © Nintendo / Creatures / GAME FREAK',
        'Music: not included in this public copy',
        '',
        'Graphics library: cmu_graphics',
    ])

# --------------------------------------------------------------------
# Results screen (after winning the boss wave or losing all lives)
# --------------------------------------------------------------------

def results_onStep(app):
    """Drifts the clouds and keeps the music queue going."""
    moveClouds(app)
    updateMusic(app)

def results_onMouseMove(app, mouseX, mouseY):
    """Highlights the button under the mouse."""
    updateHover(app, mouseX, mouseY, app.resultButtons)

def results_onMousePress(app, mouseX, mouseY):
    """Handles Play Again (new run, same map) or back to the title."""
    for button in app.resultButtons:
        if button.contains(mouseX, mouseY):
            if button.label == 'Play Again':
                resetGame(app)
                changeScreen(app, 'game')
            elif button.label == 'Title':
                changeScreen(app, 'title')

def results_redrawAll(app):
    """Draws the Victory or Defeat message and the buttons."""
    drawBackground(app)
    drawRect(app.width / 2, 400, 560, 400, fill='black', opacity=45,
             align='center')
    if app.resultWon:
        title = 'Victory!'
        message = f'You survived all {finalWave} waves!'
    else:
        title = 'Defeat'
        message = f'Team Rocket broke through on wave {app.resultWave}.'
    drawLabel(title, app.width / 2, 280, size=56, bold=True,
              fill=rgb(255, 215, 80), border=rgb(70, 40, 20), borderWidth=2)
    drawLabel(message, app.width / 2, 360, size=20, fill='white')
    for button in app.resultButtons:
        button.draw(button.label == app.hoveredLabel)

def main():
    """Starts the app on the title screen."""
    runAppWithScreens(initialScreen='title')

main()
