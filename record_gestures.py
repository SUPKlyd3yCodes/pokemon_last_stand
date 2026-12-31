# record_gestures.py -- a tool (not part of the game) to record my own
# gesture data for the battle arena. Run from inside this folder:
#   .venv\Scripts\python record_gestures.py
#
# In CapstoneFinal I used a dataset of ASL photos (ImageExtraction.py
# turned every photo into 42 numbers). For TP3 I record the gestures
# myself with the webcam instead, so this makes the same kind of rows
# (f0..f41, label) live.
#
# How it works:
#   - Press a class key: 1 2 3 4 (fingers), f (fist), o (open hand),
#     n (none = any other hand shape).
#   - After a 2 second countdown it records the next 100 frames that
#     have a hand in them (about 3-4 seconds) as one "burst". Move and
#     turn the hand a little while it records so the data has variety.
#   - r replays the last burst as a hand skeleton (to check it).
#   - u removes the last burst. Press it again to remove the one before,
#     and so on, back through every burst in the file (also the ones
#     from earlier sessions: every burst is exactly 100 rows, so the
#     file can be cut back into bursts).
#   - q quits. If anything changed it asks first: s = save to
#     game_gestures.csv, d = discard (the file stays as it was),
#     c = keep recording. Nothing is written to the file before that.
#   - The counts per class and the number of unsaved changes show on
#     the screen.

import csv
import time
import cv2 as cv
import mediapipe as mp
from data import (gestureCsvPath, gestureKeys, cameraIndex, cameraWidth,
                  cameraHeight, handConnections)
from gesture_features import landmarksToPoints, isLeftHand, handFeatures

burstRows = 100          # rows saved per key press
countdownSeconds = 2     # time to get the hand ready
featureCount = 42        # 21 points x (x, y)
replayLeft, replayTop = 350, 20   # the replay box (top right of the window)
replaySize = 280                  # px; the hand is drawn inside it
messageSeconds = 2       # how long a message (e.g. "Removed ...") shows
windowName = 'Record gestures'

def loadRows():
    """-> every row already in the CSV (without the header), or [] if
    the file doesn't exist yet."""
    try:
        with open(gestureCsvPath, newline='') as f:
            rows = list(csv.reader(f))
        return rows[1:]
    except FileNotFoundError:
        return []

def saveRows(rows):
    """Writes the header (f0..f41, label) and every row (same format as
    my Capstone asl_landmarks.csv)."""
    header = [f'f{i}' for i in range(featureCount)] + ['label']
    with open(gestureCsvPath, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

def countRows(rows):
    """-> {class name: number of rows} for every class."""
    counts = {label: 0 for label in gestureKeys.values()}
    for row in rows:
        counts[row[-1]] = counts.get(row[-1], 0) + 1
    return counts

def drawText(img, text, x, y, color=(255, 255, 255), size=0.6):
    """Text with a black outline so it shows on any background."""
    cv.putText(img, text, (x, y), cv.FONT_HERSHEY_SIMPLEX, size,
               (0, 0, 0), 4)
    cv.putText(img, text, (x, y), cv.FONT_HERSHEY_SIMPLEX, size, color, 2)

def drawCounts(img, counts):
    """The key, class name and row count of every class, top left."""
    y = 30
    for key in gestureKeys:
        label = gestureKeys[key]
        drawText(img, f'[{key}] {label}: {counts[label]}', 10, y)
        y += 26
    drawText(img, '[r] replay  [u] undo  [q] quit', 10, y + 6,
             (200, 200, 200))

def drawSkeleton(img, row):
    """Draws one saved row (42 numbers + label) as a hand: a dark box,
    the bone lines and the 21 points. The numbers are already 0..1 inside
    the hand's own box, so each point is box corner + number * box size.
    (A left hand was mirrored when it was saved, so it shows as a right
    hand: that is exactly what the model sees.)"""
    values = [float(v) for v in row[:featureCount]]
    margin = 20               # keeps the hand off the box's edges
    inner = replaySize - 2 * margin
    points = []
    for i in range(0, featureCount, 2):
        x = int(replayLeft + margin + values[i] * inner)
        y = int(replayTop + margin + values[i + 1] * inner)
        points.append((x, y))
    cv.rectangle(img, (replayLeft, replayTop),
                 (replayLeft + replaySize, replayTop + replaySize),
                 (40, 40, 40), -1)
    for (a, b) in handConnections:
        cv.line(img, points[a], points[b], (255, 255, 255), 2)
    for (x, y) in points:
        cv.circle(img, (x, y), 4, (0, 200, 255), -1)

def splitIntoBursts(rows):
    """-> the rows cut into bursts of burstRows (every burst the
    recorder makes has exactly that many rows), so old bursts can be
    undone too."""
    return [rows[i:i + burstRows] for i in range(0, len(rows), burstRows)]

def joinBursts(bursts):
    """-> every row of every burst, in order (what gets saved)."""
    rows = []
    for burst in bursts:
        rows += burst
    return rows

def drawQuitPrompt(img):
    """A dark bar across the middle asking what to do with the changes."""
    cv.rectangle(img, (0, 190), (img.shape[1], 290), (30, 30, 30), -1)
    drawText(img, 'Save your changes?', 190, 225, (0, 255, 255), 0.9)
    drawText(img, '[s] save   [d] discard   [c] keep recording', 95, 265)

def askInTerminal():
    """The window was closed with X, so the prompt can't be shown there:
    -> True to save, False to discard (asked in the terminal)."""
    while True:
        answer = input('Save your changes to game_gestures.csv? (s = save, '
                       'd = discard): ').strip().lower()
        if answer in ('s', 'd'):
            return answer == 's'

def main():
    savedRows = loadRows()                # what the file has now
    bursts = splitIntoBursts(savedRows)   # changes only in memory until saved
    state = 'idle'            # 'idle' -> 'countdown' -> 'recording',
                              # 'idle' -> 'replay' -> 'idle',
                              # 'quitPrompt' (s / d / c)
    label = None              # the class being recorded
    stateStart = 0            # time the countdown started
    burst = []                # rows of the burst being recorded
    replayIndex = 0           # which row of the last burst the replay shows
    message = ''              # e.g. 'Removed a "two" burst', shown 2 s
    messageTime = 0
    save = False              # what to do with the changes at the end

    # camera + MediaPipe Hands (1 hand)
    cam = cv.VideoCapture(cameraIndex)
    cam.set(cv.CAP_PROP_FRAME_WIDTH, cameraWidth)
    cam.set(cv.CAP_PROP_FRAME_HEIGHT, cameraHeight)
    mpHands = mp.solutions.hands
    hands = mpHands.Hands(max_num_hands=1, min_detection_confidence=0.6)
    mpDraw = mp.solutions.drawing_utils

    while True:
        ret, img = cam.read()
        if not ret:
            print('No camera frame. Is the webcam in use by another app?')
            save = joinBursts(bursts) != savedRows and askInTerminal()
            break
        # mirror it like a selfie so moving right moves right on screen
        img = cv.flip(img, 1)
        results = hands.process(cv.cvtColor(img, cv.COLOR_BGR2RGB))

        features = None
        if results.multi_hand_landmarks:
            hand = results.multi_hand_landmarks[0]
            leftHand = isLeftHand(results.multi_handedness[0])
            features = handFeatures(landmarksToPoints(hand), leftHand)
            mpDraw.draw_landmarks(img, hand, mpHands.HAND_CONNECTIONS)

        # countdown -> recording -> save
        if state == 'countdown':
            left = countdownSeconds - (time.time() - stateStart)
            drawText(img, f'{label} in {left:.1f}', 230, 240, (0, 255, 255),
                     1.2)
            if left <= 0:
                state = 'recording'
                burst = []
        elif state == 'recording':
            if features != None:
                burst.append([f'{v:.6f}' for v in features] + [label])
            drawText(img, f'RECORDING {label} {len(burst)}/{burstRows}',
                     180, 240, (0, 0, 255), 1.0)
            if len(burst) >= burstRows:
                bursts.append(burst)      # kept in memory until saved
                state = 'idle'
        elif state == 'replay':
            # one row per camera frame, so it plays at about the speed it
            # was recorded (~3-4 s)
            lastBurst = bursts[-1]
            drawSkeleton(img, lastBurst[replayIndex])
            drawText(img, f'REPLAY {lastBurst[0][-1]} '
                     f'{replayIndex + 1}/{len(lastBurst)}',
                     replayLeft, replayTop + replaySize + 30, (255, 200, 0))
            replayIndex += 1
            if replayIndex >= len(lastBurst):
                state = 'idle'
        if features == None:
            drawText(img, 'no hand', 10, img.shape[0] - 15, (0, 0, 255))

        rows = joinBursts(bursts)
        changed = rows != savedRows
        drawCounts(img, countRows(rows))
        if changed:
            drawText(img, 'unsaved changes (q to save or discard)',
                     250, img.shape[0] - 15, (0, 165, 255), 0.5)
        if time.time() - messageTime < messageSeconds:
            drawText(img, message, 10, img.shape[0] - 45, (255, 200, 0))
        if state == 'quitPrompt':
            drawQuitPrompt(img)
        cv.imshow(windowName, img)

        # keys
        key = cv.waitKey(1) & 0xFF
        # closed with the window's X button: ask in the terminal instead
        if cv.getWindowProperty(windowName, cv.WND_PROP_VISIBLE) < 1:
            save = changed and askInTerminal()
            break
        if key == 255:
            continue
        char = chr(key)
        if state == 'quitPrompt':
            if char in ('s', 'd'):
                save = (char == 's')
                break
            elif char == 'c':
                state = 'idle'
        elif char == 'q':
            if not changed:
                break
            state = 'quitPrompt'      # a burst being recorded is dropped
        elif state == 'idle' and char in gestureKeys:
            label = gestureKeys[char]
            state = 'countdown'
            stateStart = time.time()
        elif state == 'idle' and char == 'r' and bursts != []:
            state = 'replay'
            replayIndex = 0
        elif state == 'idle' and char == 'u' and bursts != []:
            removed = bursts.pop()
            message = (f'Removed a "{removed[0][-1]}" burst '
                       f'({len(bursts)} left)')
            messageTime = time.time()

    if save:
        saveRows(joinBursts(bursts))
        print(f'Saved {len(joinBursts(bursts))} rows to {gestureCsvPath}.')
    else:
        print('Nothing saved; game_gestures.csv is unchanged.')

    cam.release()
    cv.destroyAllWindows()

main()
