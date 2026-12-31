# hand_pointer.py -- TP3: control the map with a hand instead of the mouse.
#
# Turned on with the 'Hand' button at the top of the map. It reads the
# same results as the battle (hand_tracker.py) and turns them into
# pointer actions that game_screen.py handles like mouse actions:
#   - the INDEX FINGERTIP moves a small circle on the screen
#   - HOVERING on something clickable (a placed Pokémon, a button) fills
#     an arc around the circle; when it is full (dwellSeconds) it clicks
#   - PINCHING (thumb tip touches index tip) on a roster Pokémon picks it
#     up, moving drags it, and opening the pinch places it
#
# Smoothing: a One Euro filter (Casiez, Roussel and Vogel, "1€ Filter",
#   CHI 2012). Strong smoothing while the hand is still or slow (no
#   wiggle), weak smoothing while it moves fast (no lag). See
#   OneEuroFilter below.
# Releasing: opening the fingers moves the index fingertip (the pointer)
#   by ~50-70 px on the screen before the pinch counts as open. So as
#   soon as the pinch STARTS to open (the ratio goes releaseStartMargin
#   above the smallest ratio of this pinch), the drag freezes at where
#   the pointer was one frame before, and the Pokémon is placed there
#   when the pinch is open (over pinchOpenRatio). Closing the pinch
#   again before that unfreezes it.
#
# Pinch: no model, just a distance. pinch = distance(thumb tip, index
#   tip) / palm size, where palm size = distance(wrist, middle finger's
#   base knuckle). Dividing by the palm size makes it work close to or
#   far from the camera. Pinched when pinch < pinchCloseRatio, released
#   when pinch > pinchOpenRatio (two numbers, so it doesn't flicker).

import math
from data import (canvasWidth, canvasHeight, cameraWidth, cameraHeight,
                  pointerTip, pointerMargin, filterMinCutoff, filterBeta,
                  filterSpeedCutoff, pinchCloseRatio, pinchOpenRatio,
                  releaseStartMargin,
                  dwellSeconds, dwellRadius)

thumbTip, wrist, middleKnuckle = 4, 0, 9      # MediaPipe point numbers

def smoothingFactor(cutoff, dt):
    """-> a, how far to move toward the new value (0..1), for a low-pass
    filter with this cutoff frequency (Hz) and dt seconds between
    frames: tau = 1 / (2 pi cutoff), a = 1 / (1 + tau / dt).
    A low cutoff gives a small a (smooth), a high one a big a (fast)."""
    tau = 1 / (2 * math.pi * cutoff)
    return 1 / (1 + tau / dt)

class OneEuroFilter:
    """Smooths the pointer (a point (x, y) in px) with a cutoff that
    changes with the speed:
      1. speed = distance moved / dt, itself smoothed (filterSpeedCutoff)
      2. cutoff = filterMinCutoff + filterBeta * speed
      3. point = point + (new - point) * smoothingFactor(cutoff, dt)
    Still or slow hand -> low cutoff -> heavy smoothing (no wiggle).
    Fast hand -> high cutoff -> follows almost at once (no lag)."""

    def __init__(self):
        self.x = None              # the smoothed point
        self.y = None
        self.speed = 0             # the smoothed speed (px per second)
        self.time = None           # time of the last frame

    def reset(self):
        self.x = self.y = self.time = None
        self.speed = 0

    def filter(self, x, y, now):
        """-> the smoothed (x, y) for the new raw point (x, y)."""
        if self.x == None:         # first point: nothing to smooth yet
            self.x, self.y, self.time = x, y, now
            return (x, y)
        dt = now - self.time
        if dt <= 0:
            dt = 1 / 30            # same time stamp: assume one frame
        self.time = now
        rawSpeed = math.dist((x, y), (self.x, self.y)) / dt
        self.speed += ((rawSpeed - self.speed) *
                       smoothingFactor(filterSpeedCutoff, dt))
        cutoff = filterMinCutoff + filterBeta * self.speed
        a = smoothingFactor(cutoff, dt)
        self.x += (x - self.x) * a
        self.y += (y - self.y) * a
        return (self.x, self.y)

def cameraToScreen(px, py):
    """A point of the camera frame (0..1, already mirrored like a
    selfie) -> canvas px. Only the middle of the frame is used: the
    outer pointerMargin on each side is cut off and the rest is
    stretched over the whole window, then kept inside it."""
    usable = 1 - 2 * pointerMargin
    x = (px - pointerMargin) / usable * canvasWidth
    y = (py - pointerMargin) / usable * canvasHeight
    return (min(max(x, 0), canvasWidth), min(max(y, 0), canvasHeight))

def pinchRatio(points):
    """-> distance(thumb tip, index tip) / palm size. The x values are
    multiplied by width / height so a sideways and an up-down distance
    of the same real size give the same number."""
    aspect = cameraWidth / cameraHeight
    def dist(a, b):
        dx = (points[a][0] - points[b][0]) * aspect
        dy = points[a][1] - points[b][1]
        return math.sqrt(dx ** 2 + dy ** 2)
    palm = dist(wrist, middleKnuckle)
    if palm == 0:
        return None
    return dist(thumbTip, pointerTip) / palm

class HandPointer:
    def __init__(self):
        self.x = None              # pointer on the canvas (None = no hand)
        self.y = None
        self.pinched = False
        self.lastFrame = 0         # newest camera frame already used
        self.smoother = OneEuroFilter()
        self.lastX = None          # the pointer one frame ago
        self.lastY = None
        self.holdX = None          # where the drag froze while releasing
        self.holdY = None          # (None = not releasing)
        self.tightest = None       # smallest pinch ratio of this pinch
        self.dwellX = None         # where the current hover started
        self.dwellY = None
        self.dwellStart = None     # time it started (None = not hovering)
        self.clicked = False       # this hover already clicked

    def update(self, result, isClickable):
        """Called every game step with the tracker's newest result.
        isClickable(x, y) -> True if a click there would do something.
        -> a list of actions, each (kind, x, y):
           'move'       the pointer moved here
           'click'      a hover finished: click here
           'pinchStart' / 'drag' / 'pinchEnd'   pick up / move / drop
           'lost'       the hand left the camera (cancel a drag)"""
        if result == None or result['frame'] == self.lastFrame:
            return []                         # no new camera frame
        self.lastFrame = result['frame']
        points = result['points']
        if points == None:                    # no hand
            if self.x == None:
                return []
            actions = [('lost', self.x, self.y)]
            self.x = self.y = self.lastX = self.lastY = None
            self.holdX = self.holdY = None
            self.pinched = False
            self.smoother.reset()
            self.stopHover()
            return actions
        actions = []
        self.movePointer(points, result['time'])
        actions.append(('move', self.x, self.y))
        actions += self.updatePinch(points)
        if self.pinched:
            self.stopHover()                  # no clicks while pinching
            actions.append(('drag',) + self.dragPoint())
        elif self.updateHover(isClickable, result['time']):
            actions.append(('click', self.x, self.y))
        return actions

    def movePointer(self, points, now):
        """Moves the pointer to the fingertip, smoothed by the One Euro
        filter (so the small shakes of a hand don't move it)."""
        targetX, targetY = cameraToScreen(points[pointerTip][0],
                                          points[pointerTip][1])
        self.lastX, self.lastY = self.x, self.y
        self.x, self.y = self.smoother.filter(targetX, targetY, now)
        if self.lastX == None:                # the hand just showed up
            self.lastX, self.lastY = self.x, self.y

    def dragPoint(self):
        """-> where the dragged Pokémon is: the frozen spot while the
        pinch is opening, else the pointer."""
        if self.holdX != None:
            return (self.holdX, self.holdY)
        return (self.x, self.y)

    def updatePinch(self, points):
        """-> [('pinchStart', x, y)] or [('pinchEnd', x, y)] when the
        pinch closes or opens, else []. While pinched, a ratio
        releaseStartMargin over the tightest one so far means the
        fingers started to open: the drag freezes at the pointer from
        one frame before (before they moved it), and the drop happens
        there."""
        ratio = pinchRatio(points)
        if ratio == None:
            return []
        if not self.pinched:
            if ratio < pinchCloseRatio:
                self.pinched = True
                self.holdX = self.holdY = None
                self.tightest = ratio
                return [('pinchStart', self.x, self.y)]
            return []
        self.tightest = min(self.tightest, ratio)
        if ratio > pinchOpenRatio:            # open: drop it
            dropX, dropY = self.dragPoint()
            self.pinched = False
            self.holdX = self.holdY = None
            return [('pinchEnd', dropX, dropY)]
        if ratio > self.tightest + releaseStartMargin:   # opening: freeze
            if self.holdX == None:
                self.holdX, self.holdY = self.lastX, self.lastY
        else:                                 # closed again: follow
            self.holdX = self.holdY = None
        return []

    def updateHover(self, isClickable, now):
        """The hover-click. -> True the moment a hover is full.
        A hover starts on something clickable and restarts if the
        pointer moves more than dwellRadius from where it started.
        After a click, it has to move away (or leave and come back)
        before the same spot clicks again."""
        if not isClickable(self.x, self.y):
            self.stopHover()
            return False
        if (self.dwellStart == None or
            math.dist((self.x, self.y),
                      (self.dwellX, self.dwellY)) > dwellRadius):
            self.dwellX, self.dwellY = self.x, self.y
            self.dwellStart = now
            self.clicked = False
        if not self.clicked and now - self.dwellStart >= dwellSeconds:
            self.clicked = True
            return True
        return False

    def stopHover(self):
        self.dwellStart = None
        self.clicked = False

    def hoverFraction(self, now):
        """-> 0..1: how full the hover arc is (0 = no hover)."""
        if self.dwellStart == None or self.clicked:
            return 0
        return min(1, (now - self.dwellStart) / dwellSeconds)
