# hand_camera.py -- TP3: the webcam program. The game starts it as its
# OWN process (hand_tracker.HandTracker.start); it is never run by hand.
#   python hand_camera.py <shared memory name>
#
# Why a separate program (not a thread in the game): cmu_graphics' window
# loop runs in native code that keeps Python's GIL (the lock that lets
# only one thread run Python at a time). A camera THREAD in the game only
# got tiny slices of time: in a test it hadn't even finished importing
# MediaPipe after 60 s, and once running it was laggy. As its own process
# it has its own Python and its own GIL: ready ~8 s after the game starts
# and ~25-30 results per second, without slowing the game down.
#
# What it does (the same steps as my CapstoneFinal livefeed.py):
#   webcam frame -> mirror -> MediaPipe Hands (21 points) -> the 42
#   numbers (gesture_features.py) -> my model -> label + confidence
# and it writes the newest result into a small shared memory block that
# the game reads once per frame (layout in hand_tracker.py).
#
# The game controls it through this program's stdin (a pipe), one line
# per command: "process 1" (analyse frames), "process 0" (only keep the
# camera running), "quit". If the game closes or crashes, the pipe
# closes, the read gets nothing, and this program quits too, so the
# webcam is always released.

import os
import sys
import time
import json
import threading
# Windows' Media Foundation camera gives 30 fps; with its "hardware
# transforms" off it opens in ~1.3 s instead of ~7.6 s. OpenCV only reads
# this when cv2 is first imported, so it is set before that.
os.environ.setdefault('OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS', '0')
from multiprocessing import shared_memory
from data import (gestureModelPath, gestureClassesPath, cameraIndex,
                  cameraWidth, cameraHeight)
from gesture_features import (landmarksToPoints, isLeftHand, handBox,
                              handFeatures)
from hand_tracker import (statusOn, statusOff, problemCode, writeStatus,
                          writeResult)

def readCommands(state):
    """A thread (in THIS program, so it doesn't bother the game) that
    reads the game's commands. A closed pipe (no more lines) = quit."""
    for line in sys.stdin:
        words = line.split()
        if words == ['process', '1']:
            state['processing'] = True
        elif words == ['process', '0']:
            state['processing'] = False
        elif words == ['quit']:
            break
    state['running'] = False

def openCamera(cv):
    """-> the webcam: Media Foundation on Windows (30 fps, fast to open
    with the setting above), else OpenCV's default."""
    if sys.platform == 'win32':
        cam = cv.VideoCapture(cameraIndex, cv.CAP_MSMF)
        if cam.isOpened():
            return cam
        cam.release()
    return cv.VideoCapture(cameraIndex)

def loadModel():
    """-> (model, class names), or (None, None) if they're missing."""
    try:
        import tensorflow as tf
        with open(gestureClassesPath) as f:
            classes = json.load(f)
        return tf.keras.models.load_model(gestureModelPath), classes
    except (ImportError, OSError, ValueError) as error:
        print('Could not load the gesture model:', error)
        return None, None

def analyse(results, model, aspect):
    """MediaPipe's answer for one frame -> (label index or -1 for no
    hand, confidence, 21 points or None, wristX, wristY, handWidth).
    x values are multiplied by width / height, so a flick sideways and
    one up of the same real size give the same numbers."""
    import numpy as np
    if not results.multi_hand_landmarks:
        return (-1, 1.0, None, 0, 0, 0)
    points = landmarksToPoints(results.multi_hand_landmarks[0])
    features = handFeatures(points, isLeftHand(results.multi_handedness[0]))
    if features == None:                   # the box had no width/height
        return (-1, 1.0, None, 0, 0, 0)
    # (1, 42, 1): one row for the 1D CNN. Calling the model directly is
    # much faster than model.predict() for one row.
    row = np.array(features, dtype='float32').reshape(1, -1, 1)
    probs = model(row, training=False).numpy()[0]
    best = int(np.argmax(probs))
    xMin, xMax, yMin, yMax = handBox(points)
    return (best, float(probs[best]), points, points[0][0] * aspect,
            points[0][1], (xMax - xMin) * aspect)

def main():
    shm = shared_memory.SharedMemory(name=sys.argv[1])
    state = {'processing': False, 'running': True}
    try:
        import cv2 as cv
        import mediapipe as mp
    except ImportError as error:
        writeStatus(shm, statusOff, problemCode('missing package'))
        print('missing package:', error.name)
        return
    model, classes = loadModel()
    if model == None:
        writeStatus(shm, statusOff, problemCode('no model'))
        return
    cam = openCamera(cv)
    if not cam.isOpened():
        writeStatus(shm, statusOff, problemCode('no webcam'))
        return
    cam.set(cv.CAP_PROP_FRAME_WIDTH, cameraWidth)
    cam.set(cv.CAP_PROP_FRAME_HEIGHT, cameraHeight)
    hands = mp.solutions.hands.Hands(max_num_hands=1,
                                     min_detection_confidence=0.6)
    # Only now start reading the game's commands (lines sent before this
    # wait in the pipe). On Windows, while a thread is blocked reading a
    # pipe, other code that so much as checks that same stdin can hang,
    # and the big imports above did: the camera never got ready.
    threading.Thread(target=readCommands, args=(state,), daemon=True).start()
    writeStatus(shm, statusOn, 0)
    frameNumber = 0
    while state['running']:
        if not state['processing']:
            # nothing needs results: just take the frame out of the
            # camera (cheap) so it stays running and up to date
            if not cam.grab():
                writeStatus(shm, statusOff, problemCode('stopped'))
                break
            continue
        ret, img = cam.read()
        if not ret:
            writeStatus(shm, statusOff, problemCode('stopped'))
            break
        frameNumber += 1
        img = cv.flip(img, 1)              # mirrored like a selfie
        height, width = img.shape[0], img.shape[1]
        results = hands.process(cv.cvtColor(img, cv.COLOR_BGR2RGB))
        writeResult(shm, frameNumber, time.time(),
                    analyse(results, model, width / height))
    cam.release()
    hands.close()
    shm.close()

main()
