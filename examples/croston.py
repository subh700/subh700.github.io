import numpy as np
import pandas as pd
from statsforecast import StatsForecast
from statsforecast.models import CrostonClassic, CrostonSBA, TSB, Naive

# two years of daily spare-part demand: sold on ~15% of days, in small quantities
rng = np.random.default_rng(7)
n = 730
demand = np.where(rng.random(n) < 0.15, rng.poisson(4, n) + 1, 0)
df = pd.DataFrame({"unique_id": "part-42", "ds": pd.date_range("2024-01-01", periods=n, freq="D"),
                   "y": demand.astype(float)})
train, test = df.iloc[:-60], df.iloc[-60:]

models = [CrostonClassic(), CrostonSBA(), TSB(alpha_d=0.1, alpha_p=0.1), Naive()]
fc = StatsForecast(models=models, freq="D").forecast(df=train, h=60)

# compare against total demand over the horizon: what inventory planning cares about
print(f"actual demand next 60 days: {test['y'].sum():.0f} units")
for m in ["CrostonClassic", "CrostonSBA", "TSB", "Naive"]:
    print(f"{m:15s} per-day {fc[m].iloc[0]:.3f}   60-day total {fc[m].sum():6.1f}")
