# gesture_controller.py -- turns the tracker's results into game
# actions: "use move i" or "throw the ball this way".
#
# Algorithm 1 (stable gesture): a label only counts when it shows for
#   stableFrames (5) camera frames in a row, each with confidence of at
#   least minConfidence (0.8). Once one/two/three/four is stable, the
#   move fires on EVERY new frame that still shows that sign (each at
#   least 0.8 sure), like holding a key: Arena only fires it when its
#   cooldown is over, so holding "two" fires move 2 again and again.
#   Changing the sign stops it right away.
#   (Changed 2026-11-28: before, it only fired once per sign.)
# Algorithm 2 (fist, then flick): a new stable fist -> READY. While
#   READY, the wrist's last flickFrames (8) spots are kept in a deque.
#   If the wrist moved at least flickSpeed (3) hand-widths per second
#   over them, the ball is thrown. (battle_screen aims it at the wild
#   Pokémon with lead; the flick's own direction isn't used anymore.)
#   A stable open hand cancels.
#
# It only does work when the tracker has a NEW camera frame (the game
# runs at 30 steps per second, but the camera's speed can differ), so
# "5 frames" always means 5 camera frames.

import math
from collections import deque
from data import (stableFrames, minConfidence, flickFrames, flickSpeed,
                  flickMaxGap, moveGestures)

class GestureController:
    def __init__(self):
        # Algorithm 1
        self.candidate = None      # the label being counted
        self.count = 0             # frames in a row it has shown
        self.lastStable = None     # the last label that became stable
        self.lastFrame = 0         # the newest camera frame already used
        # Algorithm 2
        self.throwState = 'idle'   # 'idle' or 'ready'
        self.history = deque(maxlen=flickFrames)   # (wristX, wristY, time)
        # for the hand preview
        self.label = None
        self.conf = 0

    def update(self, result, canThrow):
        """Called every game step with the tracker's newest result.
        canThrow: Arena.canThrow() right now.
        -> a list of actions: ('move', i), ('throw', ux, uy) or
        ('noBall',) when a fist is made but no ball can be thrown."""
        if result == None or result['frame'] == self.lastFrame:
            return []                       # no new camera frame
        self.lastFrame = result['frame']
        self.label, self.conf = result['label'], result['conf']
        actions = []
        label, conf = result['label'], result['conf']
        newStable = self.stableLabel(label, conf)
        if self.isHoldingMove(label, conf) and self.throwState == 'idle':
            actions.append(('move', moveGestures.index(label)))
        elif newStable == 'fist' and self.throwState == 'idle':
            if canThrow:
                self.throwState = 'ready'
                self.history.clear()
            else:
                actions.append(('noBall',))
        elif newStable == 'open' and self.throwState == 'ready':
            self.cancelThrow()              # opened the hand: no throw
        if self.throwState == 'ready' and result['points'] != None:
            direction = self.checkFlick(result)
            if direction != None:
                actions.append(('throw', direction[0], direction[1]))
        return actions

    # ---------------- Algorithm 1: stable gesture ----------------

    def stableLabel(self, label, conf):
        """Counts how many frames in a row the same sure label showed.
        -> the label the moment it becomes stable (count reaches
        stableFrames) AND is different from the last stable one;
        otherwise None."""
        if conf < minConfidence:
            self.candidate = None           # too unsure: start over
            self.count = 0
        elif label == self.candidate:
            self.count += 1
        else:
            self.candidate = label
            self.count = 1
        if self.count == stableFrames and self.candidate != self.lastStable:
            self.lastStable = self.candidate
            return self.candidate
        return None

    def isHoldingMove(self, label, conf):
        """-> True if a move sign (one..four) is the stable sign AND this
        frame still shows it, at least minConfidence sure. Then the move
        is asked for again (it fires whenever its cooldown is over)."""
        return (self.lastStable in moveGestures and
                label == self.lastStable and conf >= minConfidence)

    # ---------------- Algorithm 2: fist, then flick ----------------

    def checkFlick(self, result):
        """Adds the wrist to the history. Once it has flickFrames spots:
        speed = distance / handWidth / time (hand-widths per second).
        -> the throw direction (ux, uy) if speed >= flickSpeed, else
        None."""
        t = result['time']
        # a long gap (the hand was lost) would make the speed too low,
        # so the history starts over
        if len(self.history) > 0 and t - self.history[-1][2] > flickMaxGap:
            self.history.clear()
        self.history.append((result['wristX'], result['wristY'], t))
        if len(self.history) < flickFrames or result['handWidth'] == 0:
            return None
        firstX, firstY, firstT = self.history[0]
        lastX, lastY, lastT = self.history[-1]
        dx, dy = lastX - firstX, lastY - firstY
        d = math.sqrt(dx ** 2 + dy ** 2)
        seconds = lastT - firstT
        if d == 0 or seconds <= 0:
            return None
        speed = d / result['handWidth'] / seconds
        if speed < flickSpeed:
            return None
        self.cancelThrow()                  # thrown: back to idle
        return (dx / d, dy / d)

    def cancelThrow(self):
        """Back to idle (opened hand, thrown, or the battle ended)."""
        self.throwState = 'idle'
        self.history.clear()

    def isReady(self):
        return self.throwState == 'ready'
