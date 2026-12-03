# pip install neuralforecast   (needs PyTorch)
import pandas as pd
from neuralforecast import NeuralForecast
from neuralforecast.models import TiDE

# ETTh1: hourly electricity-transformer data, a standard long-horizon benchmark
URL = "https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTh1.csv"
raw = pd.read_csv(URL, parse_dates=["date"])
df = raw.rename(columns={"date": "ds", "OT": "y"}).assign(unique_id="ETTh1")
df["hour"] = df["ds"].dt.hour                    # known-in-advance (future) covariate
H = 96                                           # forecast four days ahead
train, test = df.iloc[:-H], df.iloc[-H:]

model = TiDE(h=H, input_size=336, hidden_size=256, decoder_output_dim=16,
             futr_exog_list=["hour"], scaler_type="standard", max_steps=1000, random_seed=1)
nf = NeuralForecast(models=[model], freq="h")
nf.fit(df=train[["unique_id", "ds", "y", "hour"]])
fc = nf.predict(futr_df=test[["unique_id", "ds", "hour"]])
print(f"TiDE MAE over 96 hours: {abs(test['y'].values - fc['TiDE'].values).mean():.3f}")
