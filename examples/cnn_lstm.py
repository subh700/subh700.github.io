# pip install tensorflow
import numpy as np
import pandas as pd
from tensorflow import keras
from tensorflow.keras import layers

URL = "https://raw.githubusercontent.com/jbrownlee/Datasets/master/daily-min-temperatures.csv"
y = pd.read_csv(URL, index_col="Date", parse_dates=True)["Temp"].to_numpy(dtype="float32")
L, TEST = 60, 365                                   # 60-day input window, last year held out
mu, sd = y[:-TEST].mean(), y[:-TEST].std()          # scale with training data only
z = (y - mu) / sd

X = np.stack([z[i:i + L] for i in range(len(z) - L)])[..., None]   # (samples, 60, 1)
t = z[L:]
X_tr, t_tr, X_te, t_te = X[:-TEST], t[:-TEST], X[-TEST:], t[-TEST:]

model = keras.Sequential([
    layers.Input(shape=(L, 1)),
    layers.Conv1D(32, kernel_size=5, padding="causal", activation="relu"),   # local patterns
    layers.Conv1D(32, kernel_size=5, padding="causal", activation="relu"),
    layers.MaxPooling1D(pool_size=2),                                         # shorter sequence for the LSTM
    layers.LSTM(64),                                                          # longer-range dependencies
    layers.Dropout(0.2),
    layers.Dense(1),
])
model.compile(optimizer=keras.optimizers.Adam(1e-3), loss="mse")
model.fit(X_tr, t_tr, validation_split=0.1, epochs=100, batch_size=64, verbose=0,
          callbacks=[keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True)])

pred = model.predict(X_te, verbose=0).ravel() * sd + mu
print(f"one-step-ahead MAE on the last year: {np.mean(np.abs(pred - y[-TEST:])):.2f} °C")
