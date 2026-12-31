# ui.py -- pieces shared by several screens.
#
# Holds the image paths, the Button and Cloud classes, the sunset
# background, button hover tracking, screen switching, and the music
# (Settings page).

from cmu_graphics import *
from data import (mapMusicPaths, mapMusicSeconds, battleMusicPath,
                  introMusicPath, startingMusicVolume)
import time      # real time: the FPS and how long a track has played

# ---------------------------------------------------------------
# FPS counter (bottom right of the game and battle screens)
# ---------------------------------------------------------------

def resetFps(app):
    """Starts counting frames from now."""
    app.fps = 0
    app.fpsFrames = 0
    app.fpsStart = time.time()

def updateFps(app):
    """Called once per frame. Every second (of REAL time), the FPS is
    the frames counted / the seconds that passed. If drawing is slow,
    fewer frames fit in a second, so this drops below stepsPerSecond."""
    app.fpsFrames += 1
    seconds = time.time() - app.fpsStart
    if seconds >= 1:
        app.fps = app.fpsFrames / seconds
        app.fpsFrames = 0
        app.fpsStart = time.time()

def drawFps(app):
    """FPS in the bottom-right corner of the window."""
    drawLabel(f'FPS {int(app.fps)}', app.width - 8, app.height - 10,
              size=12, bold=True, fill='white', border='black',
              borderWidth=0.4, align='right')

# Image paths are relative to the project folder, so run the game
# from inside the project folder (python main.py).
logoPath = 'assets/pokemon_logo.png'
pikachuPath = 'assets/pikachu_face.png'


class Cloud:
    """A cloud is a few overlapping ovals that drift to the right."""

    def __init__(self, x, y, size, speed):
        """Makes a cloud at (x, y); size 1.0 = normal; speed in px/step."""
        self.x = x
        self.y = y
        self.size = size
        self.speed = speed

    def move(self, screenWidth):
        """Drifts right. Once the whole cloud has left the right edge,
        it wraps back around to just off the left edge."""
        self.x += self.speed
        # 80 * size is a bit more than the cloud's half-width (60 * size)
        if self.x - 80 * self.size > screenWidth:
            self.x = -80 * self.size

    def draw(self):
        """Draws three pinkish ovals, lit by the sunset."""
        s = self.size
        color = rgb(255, 200, 210)
        drawOval(self.x, self.y, 120 * s, 40 * s, fill=color, opacity=85)
        drawOval(self.x - 30 * s, self.y - 12 * s, 60 * s, 40 * s,
                 fill=color, opacity=85)
        drawOval(self.x + 15 * s, self.y - 18 * s, 70 * s, 50 * s,
                 fill=color, opacity=85)


class Button:
    """A brown rectangular button that can tell if a point is inside it."""

    def __init__(self, label, cx, cy, width=240, height=50, fontSize=22):
        """Makes a button centered at (cx, cy). label is both the text
        shown and the button's name when handling clicks."""
        self.label = label
        self.cx = cx
        self.cy = cy
        self.width = width
        self.height = height
        self.fontSize = fontSize

    def contains(self, x, y):
        """-> True if (x, y) is on the button."""
        return (abs(x - self.cx) <= self.width / 2 and
                abs(y - self.cy) <= self.height / 2)

    def draw(self, isHovered, enabled=True, subLabel=None):
        """Draws the button: lighter when hovered, gray when disabled.
        subLabel is an optional small second line (e.g. a price)."""
        if not enabled:
            fill = 'gray'
        elif isHovered:
            fill = rgb(170, 110, 60)    # lighter brown on hover
        else:
            fill = rgb(130, 80, 40)     # normal brown
        # drop shadow, body, then a thin highlight strip for a 3D look
        drawRect(self.cx + 4, self.cy + 4, self.width, self.height,
                 fill='black', opacity=35, align='center')
        drawRect(self.cx, self.cy, self.width, self.height, fill=fill,
                 border=rgb(70, 40, 20), borderWidth=4, align='center')
        drawRect(self.cx, self.cy - self.height / 2 + 7, self.width - 12, 4,
                 fill='white', opacity=25, align='center')
        # with a sub label, lift the main text to make room under it
        textY = self.cy if subLabel == None else self.cy - 7
        drawLabel(self.label, self.cx, textY, size=self.fontSize, bold=True,
                  fill=rgb(255, 235, 200), font='arial')
        if subLabel != None:
            drawLabel(subLabel, self.cx, self.cy + 10, size=12, bold=True,
                      fill=rgb(255, 235, 200), font='arial')


def moveClouds(app):
    """Moves every cloud one step (title/settings/credits/results)."""
    for cloud in app.clouds:
        cloud.move(app.width)

def drawBackground(app):
    """Sunset sky: purple at the top fading to orange near the horizon,
    a setting sun, clouds, and dark hills."""
    drawRect(0, 0, app.width, app.height,
             fill=gradient(rgb(60, 30, 100), rgb(190, 70, 120),
                           rgb(255, 150, 70), start='top'))
    drawCircle(app.width / 2, app.height - 70, 170,
               fill=rgb(255, 200, 90), opacity=80)
    for cloud in app.clouds:
        cloud.draw()
    # two dark hills whose centers sit on the bottom edge
    drawOval(220, app.height, 800, 220, fill=rgb(50, 25, 60))
    drawOval(950, app.height, 1000, 280, fill=rgb(40, 20, 50))

def updateHover(app, mouseX, mouseY, buttons):
    """Remembers which button (by label) is under the mouse, if any."""
    app.hoveredLabel = None
    for button in buttons:
        if button.contains(mouseX, mouseY):
            app.hoveredLabel = button.label

def changeScreen(app, screen):
    """Switches screens, clears the hover highlight, and switches to
    that screen's music (menus: intro, game: map queue, battle)."""
    app.hoveredLabel = None
    setMusicMode(app, musicModeForScreen(screen))
    setActiveScreen(screen)

# --------------------------------------------------------------------
# Music
# --------------------------------------------------------------------

def loadSound(path):
    """-> a Sound for the file at path, or None if it can't be loaded
    (e.g. the file isn't there), so the game still runs, just silent."""
    try:
        return Sound(path)
    except Exception:
        return None

def loadMusic(app):
    """Loads the map tracks (played as a queue), the battle music and
    the intro (menu) music, and sets them all to the starting volume."""
    app.mapTracks = [loadSound(path) for path in mapMusicPaths]
    app.battleMusic = loadSound(battleMusicPath)
    app.introMusic = loadSound(introMusicPath)   # title / menu screens
    app.trackIndex = 0           # which map track is playing (0 or 1)
    app.trackPlayed = 0          # seconds of that track played so far
    app.musicClock = time.time() # real time of the last updateMusic
    app.musicMode = 'menu'       # 'menu' (intro), 'map' (the queue) or
                                 # 'battle'; set by changeScreen
    app.musicVolume = startingMusicVolume
    app.volumeDragging = False   # True while dragging the slider knob
    applyMusicVolume(app)

def allMusic(app):
    """-> every music Sound that loaded (missing files are None)."""
    sounds = []
    for sound in app.mapTracks + [app.battleMusic, app.introMusic]:
        if sound != None:
            sounds.append(sound)
    return sounds

def applyMusicVolume(app):
    """The slider's volume goes to every music track."""
    for sound in allMusic(app):
        sound.setVolume(app.musicVolume)

def refreshMusic(app):
    """Plays the one track that should play now and pauses the others
    (pausing keeps a track's position): nothing if Music is OFF or the
    game holds the music (paused / new-Pokémon popup); otherwise the
    looping intro on menus, the looping battle music in a battle, or the
    current map track in the game (no loop: updateMusic queues the next)."""
    wanted = None
    if app.musicOn and not app.musicHeld:
        if app.musicMode == 'menu':
            wanted = app.introMusic
        elif app.musicMode == 'battle':
            wanted = app.battleMusic
        else:
            wanted = app.mapTracks[app.trackIndex]
    for sound in allMusic(app):
        if sound != wanted:
            sound.pause()
    if wanted != None:
        wanted.play(loop=(app.musicMode != 'map'))

def updateMusic(app):
    """Called every step on every screen. Counts the REAL seconds the
    current map track has played (not while it is paused or the battle
    music is on). At the track's length, the next track in the queue
    starts from its beginning: music1 -> music2 -> music1 -> ...
    (Menus and battles don't count: the map track is paused then.)"""
    now = time.time()
    seconds = now - app.musicClock
    app.musicClock = now
    if not app.musicOn or app.musicHeld or app.musicMode != 'map':
        return
    app.trackPlayed += seconds
    if app.trackPlayed >= mapMusicSeconds[app.trackIndex]:
        oldTrack = app.mapTracks[app.trackIndex]
        if oldTrack != None:
            oldTrack.pause()     # in case it runs a tiny bit longer
        app.trackIndex = (app.trackIndex + 1) % len(app.mapTracks)
        app.trackPlayed = 0
        track = app.mapTracks[app.trackIndex]
        if track != None:
            track.play(restart=True)

def musicModeForScreen(screen):
    """-> which music a screen plays: the game -> 'map', the battle ->
    'battle', every menu screen (title, how to play, settings, credits,
    results) -> 'menu'."""
    if screen == 'game':
        return 'map'
    elif screen == 'battle':
        return 'battle'
    return 'menu'

def setMusicMode(app, mode):
    """Changes the music when the mode changes. The intro and the
    battle music start from their beginning each time they come back;
    the map track continues where it was paused."""
    if mode == app.musicMode:
        return
    app.musicMode = mode
    if app.musicOn and not app.musicHeld:
        if mode == 'menu' and app.introMusic != None:
            app.introMusic.play(loop=True, restart=True)
        elif mode == 'battle' and app.battleMusic != None:
            app.battleMusic.play(loop=True, restart=True)
    refreshMusic(app)

def setMusicHeld(app, held):
    """The game screen holds the music while paused or picking a new
    Pokémon, and lets it go again afterwards."""
    app.musicHeld = held
    refreshMusic(app)

# ---------------------------------------------------------------
# Music volume slider (Settings page and the pause menu's Settings)
# ---------------------------------------------------------------
volumeSliderWidth = 280

def isOnVolumeSlider(cx, y, mouseX, mouseY):
    """-> True if the mouse is on the slider's bar (a little extra
    room around it so it's easy to grab)."""
    return (abs(mouseX - cx) <= volumeSliderWidth / 2 + 10 and
            abs(mouseY - y) <= 16)

def setVolumeFromMouse(app, cx, mouseX):
    """The bar goes from 0% (left end) to 100% (right end)."""
    left = cx - volumeSliderWidth / 2
    fraction = (mouseX - left) / volumeSliderWidth
    app.musicVolume = min(1, max(0, fraction))
    applyMusicVolume(app)

def pressVolumeSlider(app, cx, y, mouseX, mouseY):
    """Clicking the bar jumps there and starts a drag."""
    if isOnVolumeSlider(cx, y, mouseX, mouseY):
        app.volumeDragging = True
        setVolumeFromMouse(app, cx, mouseX)

def dragVolumeSlider(app, cx, mouseX):
    """While dragging, the knob follows the mouse (even if the mouse
    moves off the bar)."""
    if app.volumeDragging:
        setVolumeFromMouse(app, cx, mouseX)

def releaseVolumeSlider(app):
    app.volumeDragging = False

def drawVolumeSlider(app, cx, y, textColor):
    """'Music volume: 30%', a gray bar, the filled part, and a knob."""
    left = cx - volumeSliderWidth / 2
    knobX = left + volumeSliderWidth * app.musicVolume
    percent = int(100 * app.musicVolume + 0.5)
    drawLabel(f'Music volume: {percent}%', cx, y - 22, size=16, bold=True,
              fill=textColor)
    drawLine(left, y, left + volumeSliderWidth, y, fill='gray', lineWidth=6)
    if knobX > left:
        drawLine(left, y, knobX, y, fill=rgb(130, 80, 40), lineWidth=6)
    drawCircle(knobX, y, 10, fill='white', border=rgb(70, 40, 20),
               borderWidth=2)

# ---------------------------------------------------------------
# How to Play guide (title screen and the in-game overlay)
# ---------------------------------------------------------------
# (key, what it does) rows for each column
mapControls = [('Drag', 'place a Pokémon (sidebar)'),
               ('Click', 'select: level up / moves / sell'),
               ('Yes', 'start the next wave'),
               ('WASD', 'walk the trainer'),
               ('E', 'battle the enemy (blue ring)'),
               ('P', 'pause'),
               ('R', 'restart'),
               ('G', 'new map (between waves)')]
battleControls = [('WASD', 'move (arrow keys work too)'),
                  ('Mouse', 'aim'),
                  ('1-4', 'use a move'),
                  ('B', 'throw a Poké Ball'),
                  ('Hand', '1-4 fingers = moves (camera)'),
                  ('Fist', 'then flick = throw a ball')]
battleTips = ['Lower HP or a status = easier catch',
              'Wait 30 s after a battle for the next one']

def drawKeyRow(key, text, x, y, textColor):
    """A key in a small box, then what it does to its right."""
    drawRect(x + 32, y, 64, 24, fill='white', border=rgb(70, 40, 20),
             borderWidth=2, align='center')
    drawLabel(key, x + 32, y, size=13, bold=True, fill=rgb(70, 40, 20))
    drawLabel(text, x + 76, y, size=15, fill=textColor, align='left')

def drawHowToGuide(cx, topY, textColor):
    """Two columns, TOWER DEFENSE and BATTLE, each a header and its
    key rows; the battle column ends with two tips."""
    rowGap = 30
    columns = [(cx - 330, 'TOWER DEFENSE', mapControls),
               (cx + 20, 'BATTLE', battleControls)]
    for (x, header, rows) in columns:
        drawLabel(header, x, topY, size=18, bold=True,
                  fill=rgb(255, 170, 60), align='left')
        for i in range(len(rows)):
            key, text = rows[i]
            drawKeyRow(key, text, x, topY + 35 + i * rowGap, textColor)
    tipY = topY + 35 + len(battleControls) * rowGap + 10
    for i in range(len(battleTips)):
        drawLabel(battleTips[i], cx + 20, tipY + i * 24, size=14,
                  italic=True, fill=textColor, align='left')
    # a thin line between the two columns
    drawLine(cx, topY - 10, cx, topY + 35 + len(mapControls) * rowGap - 15,
             fill='gray', lineWidth=1)

def makeSoundButtons(cx, topY):
    """-> the Music toggle button (in a list, so more can be added)."""
    return [Button('Music', cx, topY, width=280, height=58)]

def pressSoundButtons(app, mouseX, mouseY, buttons):
    """Flips Music ON/OFF if its button was clicked."""
    for button in buttons:
        if button.contains(mouseX, mouseY) and button.label == 'Music':
            app.musicOn = not app.musicOn
            refreshMusic(app)

def drawSoundButtons(app, buttons):
    """Each toggle shows ON or OFF under its name."""
    for button in buttons:
        button.draw(button.label == app.hoveredLabel,
                    subLabel='ON' if app.musicOn else 'OFF')
