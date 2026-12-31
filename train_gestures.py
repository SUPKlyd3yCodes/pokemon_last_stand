# train_gestures.py -- trains the gesture model from game_gestures.csv
# (made with record_gestures.py). Run once from inside this folder:
#   .venv\Scripts\python train_gestures.py
# It saves game_gestures.keras and gesture_classes.json, which the game
# loads, so the game itself never trains anything.
#
# This is the same 1D CNN as my CapstoneFinal AIModel.py:
#   Conv1D 32 -> 64 -> 128 (each with max pooling), Dense 64,
#   Dropout 0.3, softmax over the classes, Adam, 70/30 split,
#   early stopping (patience 5).
# New: it also prints a confusion matrix (to see e.g. if "four" gets
# mixed up with "open") and saves the class names in order.

import json
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import confusion_matrix
from tensorflow.keras import layers, models
from tensorflow.keras.callbacks import EarlyStopping
from data import gestureCsvPath, gestureModelPath, gestureClassesPath

def loadData():
    """-> (x, y, classNames): x is every row's 42 numbers, y is each
    row's class as a number (LabelEncoder sorts the names A-Z)."""
    df = pd.read_csv(gestureCsvPath, header=0)
    x = df.values[:, :-1].astype('float32')
    encoder = LabelEncoder()
    y = encoder.fit_transform(df.iloc[:, -1])
    return x, y, list(encoder.classes_)

def makeModel(featureCount, classCount):
    """-> the 1D CNN (same layers as CapstoneFinal)."""
    model = models.Sequential([
        # one input per feature: (42, 1)
        layers.Input(shape=(featureCount, 1)),
        # 32 filters that each look at 3 numbers next to each other
        layers.Conv1D(32, kernel_size=3, activation='relu', padding='same'),
        # keeps the biggest of every 2 (halves the length)
        layers.MaxPooling1D(pool_size=2),
        layers.Conv1D(64, kernel_size=3, activation='relu', padding='same'),
        layers.MaxPooling1D(pool_size=2),
        layers.Conv1D(128, kernel_size=3, activation='relu', padding='same'),
        layers.MaxPooling1D(pool_size=2),
        # flattens to one long list of numbers
        layers.Flatten(),
        layers.Dense(64, activation='relu'),
        # drops 30% of the connections while training (less overfitting)
        layers.Dropout(0.3),
        # one probability per class, adding up to 1
        layers.Dense(classCount, activation='softmax'),
    ])
    model.compile(optimizer='adam', loss='sparse_categorical_crossentropy',
                  metrics=['accuracy'])
    return model

def printConfusion(model, xTest, yTest, classNames):
    """Prints a table: row = the real class, column = what the model
    said. Everything off the diagonal is a mistake."""
    predicted = np.argmax(model.predict(xTest, verbose=0), axis=1)
    matrix = confusion_matrix(yTest, predicted)
    print('\nConfusion matrix (rows = real, columns = predicted):')
    print(' ' * 8 + ''.join(f'{name[:6]:>7}' for name in classNames))
    for i in range(len(classNames)):
        print(f'{classNames[i][:7]:>8}' +
              ''.join(f'{count:>7}' for count in matrix[i]))

def main():
    x, y, classNames = loadData()
    print(f'{len(x)} rows, classes: {classNames}')

    # 70% training, 30% testing, with the same share of every class
    xTrain, xTest, yTrain, yTest = train_test_split(
        x, y, test_size=0.30, random_state=42, stratify=y)

    # reshape for the CNN: (rows, 42) -> (rows, 42, 1)
    featureCount = xTrain.shape[1]
    xTrain = xTrain.reshape(-1, featureCount, 1)
    xTest = xTest.reshape(-1, featureCount, 1)

    model = makeModel(featureCount, len(classNames))
    # stops when validation accuracy hasn't improved for 5 epochs and
    # keeps the best weights
    earlyStop = EarlyStopping(monitor='val_accuracy', patience=5,
                              restore_best_weights=True)
    model.fit(xTrain, yTrain, epochs=50, batch_size=32,
              validation_split=0.2, callbacks=[earlyStop])

    loss, accuracy = model.evaluate(xTest, yTest, verbose=0)
    print(f'\nTest accuracy: {accuracy:.2%}')
    printConfusion(model, xTest, yTest, classNames)

    model.save(gestureModelPath)
    with open(gestureClassesPath, 'w') as f:
        json.dump(classNames, f)
    print(f'\nSaved {gestureModelPath} and {gestureClassesPath}')

main()
