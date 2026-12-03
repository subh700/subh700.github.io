# pip install chronos-forecasting   (needs PyTorch; the model downloads on first run)
import numpy as np
import pandas as pd
import torch
from chronos import ChronosPipeline

pipeline = ChronosPipeline.from_pretrained("amazon/chronos-t5-small", device_map="cpu",
                                           torch_dtype=torch.bfloat16)

URL = "https://raw.githubusercontent.com/jbrownlee/Datasets/master/airline-passengers.csv"
y = pd.read_csv(URL)["Passengers"].to_numpy(dtype=float)
context, actual = torch.tensor(y[:-12]), y[-12:]

# zero-shot: no training. Returns sample paths with shape [series, samples, horizon]
samples = pipeline.predict(context, prediction_length=12, num_samples=50)
low, median, high = np.quantile(samples[0].numpy(), [0.1, 0.5, 0.9], axis=0)
print(f"Chronos MAE: {np.mean(np.abs(median - actual)):.1f}")
print(f"80% interval coverage: {np.mean((actual >= low) & (actual <= high)):.0%}")
