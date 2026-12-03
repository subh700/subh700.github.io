import numpy as np
import pandas as pd
from statsmodels.datasets import macrodata
from statsmodels.tsa.vector_ar.vecm import VECM, select_coint_rank, select_order

data = macrodata.load_pandas().data
data.index = pd.period_range("1959Q1", periods=len(data), freq="Q")
y = np.log(data[["realgdp", "realcons", "realinv"]])
train, test = y[:-8], y[-8:]

lags = select_order(train, maxlags=8, deterministic="ci").aic          # lag order in differences
rank = select_coint_rank(train, det_order=0, k_ar_diff=lags, method="trace", signif=0.05)
print(f"lags: {lags}, cointegration rank: {rank.rank}")

res = VECM(train, k_ar_diff=lags, coint_rank=rank.rank, deterministic="ci").fit()
print("long-run relation (beta):", res.beta.ravel().round(3))

forecast = pd.DataFrame(res.predict(steps=8), index=test.index, columns=y.columns)
mape = ((np.exp(test) - np.exp(forecast)).abs() / np.exp(test)).mean() * 100
print("MAPE %:", mape.round(2).to_dict())
