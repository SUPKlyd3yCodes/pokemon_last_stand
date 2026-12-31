# hand_tracker.py -- TP3: the game's side of the webcam. It starts the
# camera program (hand_camera.py) as its own process and reads its newest
# result. Used by battles (gesture_controller.py) and the map's Hand
# pointer (hand_pointer.py).
#
# Why a separate process: cmu_graphics' window loop keeps Python's GIL,
# so a camera THREAD inside the game hardly got to run (it was slow to
# start and laggy). hand_camera.py runs on its own Python with its own
# GIL; the game only has to read a few numbers each frame.
#
# How the two talk:
#   game -> camera: lines through the camera program's stdin (a pipe):
#                   "process 1" / "process 0" / "quit"
#   camera -> game: a small shared memory block (SharedMemory), a list
#                   of resultSlots numbers (8-byte floats, see below).
#                   The camera writes the newest result there; the game
#                   reads it in onStep (no thread needed in the game).
#
# Reading safely (a "sequence lock"): slot 0 counts up by one before
# the camera writes a result (odd = writing) and once more after (even =
# done). The game reads slot 0, the result, then slot 0 again: if both
# are the same even number, the camera didn't write in between, so the
# result isn't half old / half new.

import json
import struct
import subprocess
import sys
from multiprocessing import shared_memory
from data import gestureClassesPath, noHandLabel

# ---------------- the shared memory layout ----------------
# slot  0      sequence counter (odd while the camera is writing)
# slot  1      status: 0 starting, 1 on, 2 off
# slot  2      problem code (why it's off, see problems)
# slot  3      frame number (counts up for every analysed frame)
# slot  4      time the frame was read (time.time())
# slot  5      gesture: index into the class names, -1 = no hand
# slot  6      confidence (0..1)
# slot  7      1 if there are hand points, else 0
# slots 8-49   the 21 points: x0, y0, x1, y1, ... (0..1 of the frame)
# slots 50-52  wristX, wristY, handWidth
resultSlots = 53
slotSize = 8                    # bytes in one float ('d')
statusStarting, statusOn, statusOff = 0, 1, 2
problems = ['', 'missing package (cv2 / mediapipe)',
            'no model yet: run train_gestures.py', 'no webcam found',
            'the webcam stopped sending frames']
problemNames = ['', 'missing package', 'no model', 'no webcam', 'stopped']
cameraProgram = 'hand_camera.py'    # run from the project folder

def problemCode(name):
    """'no webcam' -> its number in problems."""
    return problemNames.index(name)

def readSlot(shm, i):
    return struct.unpack_from('d', shm.buf, i * slotSize)[0]

def writeSlot(shm, i, value):
    struct.pack_into('d', shm.buf, i * slotSize, value)

def writeStatus(shm, status, problem):
    """(camera side) status and problem code."""
    writeSlot(shm, 2, problem)
    writeSlot(shm, 1, status)

def writeResult(shm, frameNumber, readTime, analysed):
    """(camera side) writes one result between the two sequence-counter
    steps. analysed = (label index, conf, points or None, wristX,
    wristY, handWidth) from hand_camera.analyse."""
    label, conf, points, wristX, wristY, handWidth = analysed
    values = [frameNumber, readTime, label, conf, 0 if points == None else 1]
    if points == None:
        values += [0] * 42
    else:
        for (x, y) in points:
            values += [x, y]
    values += [wristX, wristY, handWidth]
    sequence = readSlot(shm, 0)
    writeSlot(shm, 0, sequence + 1)            # odd: writing
    struct.pack_into(f'{len(values)}d', shm.buf, 3 * slotSize, *values)
    writeSlot(shm, 0, sequence + 2)            # even: done

class HandTracker:
    """The camera program as seen from the game.
    status: 'starting' -> 'on', or 'off' (the reason is in problem)."""

    def __init__(self):
        self.running = False
        self.processing = False      # does the camera analyse frames?
        self.process = None          # the camera program (subprocess)
        self.shm = None              # the shared memory block
        self.ignoreUpTo = 0          # sequence counter of stale results
        self.lastResult = None
        self.classNames = []

    def start(self):
        """Makes the shared memory and starts the camera program in the
        background (returns at once; the camera takes ~8 s to be ready).
        stdin=PIPE: our command line; stdout/stderr go nowhere. Its stdin
        must NOT be the game's own: cmu_graphics' console waits on that,
        and on Windows a new process sharing it can hang while starting."""
        try:
            with open(gestureClassesPath) as f:
                self.classNames = json.load(f)
        except OSError:
            self.classNames = []
        self.shm = shared_memory.SharedMemory(create=True,
                                              size=resultSlots * slotSize)
        self.shm.buf[:resultSlots * slotSize] = bytes(resultSlots * slotSize)
        self.process = subprocess.Popen(
            [sys.executable, cameraProgram, self.shm.name],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, text=True)
        self.running = True

    def send(self, command):
        """One command line to the camera program (ignored if it ended)."""
        try:
            self.process.stdin.write(command + '\n')
            self.process.stdin.flush()
        except (OSError, ValueError):
            pass

    def stop(self):
        """Tells the camera program to quit (it releases the webcam)."""
        if not self.running:
            return
        self.running = False
        self.send('quit')
        try:
            self.process.stdin.close()
        except OSError:
            pass
        self.shm.close()
        try:
            self.shm.unlink()      # (does nothing on Windows: it goes
        except FileNotFoundError:  # away when both sides closed it)
            pass

    @property
    def status(self):
        if not self.running:
            return 'off'
        status = readSlot(self.shm, 1)
        if status == statusOn and self.process.poll() == None:
            return 'on'
        if status == statusOff or self.process.poll() != None:
            return 'off'
        return 'starting'

    @property
    def problem(self):
        if not self.running:
            return 'camera closed'
        code = int(readSlot(self.shm, 2))
        if code == 0 and self.process.poll() != None:
            return 'the camera program stopped'
        return problems[code]

    def setProcessing(self, on):
        """Turns the slow part (MediaPipe + the model) on or off. Turning
        it on forgets the old result, so nobody reads one from long ago."""
        if on and not self.processing and self.running:
            self.ignoreUpTo = readSlot(self.shm, 0)
            self.lastResult = None
        if on != self.processing and self.running:
            self.send('process 1' if on else 'process 0')
        self.processing = on

    def latest(self):
        """-> the newest result as a dictionary (the same keys as before:
        frame, time, label, conf, points, wristX, wristY, handWidth), or
        None if there is none yet. Called by the game every step."""
        if not self.running or not self.processing:
            return None
        for attempt in range(3):           # the camera may be writing
            before = readSlot(self.shm, 0)
            values = struct.unpack_from(f'{resultSlots - 3}d', self.shm.buf,
                                        3 * slotSize)
            after = readSlot(self.shm, 0)
            if before == after and before % 2 == 0:
                break
        else:
            return self.lastResult         # keep the last good one
        if before <= self.ignoreUpTo:
            return None                    # nothing new since turned on
        self.lastResult = makeResult(values, self.classNames)
        return self.lastResult

def makeResult(values, classNames):
    """The numbers from the shared memory -> the result dictionary."""
    frame, readTime, label, conf, hasPoints = values[:5]
    result = {'frame': int(frame), 'time': readTime, 'label': noHandLabel,
              'conf': conf, 'points': None, 'wristX': values[47],
              'wristY': values[48], 'handWidth': values[49]}
    if hasPoints == 1:
        coords = values[5:47]
        result['points'] = [(coords[i], coords[i + 1])
                            for i in range(0, 42, 2)]
        if 0 <= label < len(classNames):
            result['label'] = classNames[int(label)]
    return result
