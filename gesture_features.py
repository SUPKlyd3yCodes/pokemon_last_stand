# gesture_features.py -- turns one hand (21 MediaPipe points) into the
# 42 numbers the gesture model reads. Shared by record_gestures.py
# (making the training rows) and hand_camera.py (in the game), so both
# make the numbers in exactly the same way.
#
# Same idea as my CapstoneFinal project (ImageExtraction.py and
# livefeed.py): normalize every point to the hand's own bounding box,
# so it doesn't matter where the hand is in the frame or how close it
# is to the camera. New for TP3: a left hand is mirrored so it looks
# like a right hand (one model for both hands).

def landmarksToPoints(handLandmarks):
    """-> the 21 points of one MediaPipe hand as a list of (x, y).
    MediaPipe gives x and y between 0 and 1 of the frame (x to the
    right, y down)."""
    return [(lm.x, lm.y) for lm in handLandmarks.landmark]

def isLeftHand(handedness):
    """-> True if MediaPipe says this hand is a left hand. (MediaPipe
    expects a mirrored selfie image, which is what we give it.)"""
    return handedness.classification[0].label == 'Left'

def handBox(points):
    """-> (xMin, xMax, yMin, yMax) of the points."""
    xs = [x for (x, y) in points]
    ys = [y for (x, y) in points]
    return (min(xs), max(xs), min(ys), max(ys))

def handFeatures(points, leftHand):
    """-> 42 numbers between 0 and 1 (nx0, ny0, nx1, ny1, ...), or None
    if the hand's box has no width or height (no divide by 0).
      nx = (x - xMin) / (xMax - xMin)
      ny = (y - yMin) / (yMax - yMin)
      left hand: nx = 1 - nx"""
    xMin, xMax, yMin, yMax = handBox(points)
    if xMax == xMin or yMax == yMin:
        return None
    features = []
    for (x, y) in points:
        nx = (x - xMin) / (xMax - xMin)
        ny = (y - yMin) / (yMax - yMin)
        if leftHand:
            nx = 1 - nx
        features.extend([nx, ny])
    return features
