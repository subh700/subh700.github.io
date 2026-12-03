import pandas as pd
from statsmodels.tsa.forecasting.theta import ThetaModel

URL = "https://raw.githubusercontent.com/jbrownlee/Datasets/master/airline-passengers.csv"
y = pd.read_csv(URL, index_col="Month", parse_dates=True)["Passengers"].asfreq("MS")
train, test = y[:-12], y[-12:]

# deseasonalize=True removes multiplicative seasonality before fitting, then puts it back
res = ThetaModel(train, period=12, deseasonalize=True, method="auto").fit()
print("SES alpha:", round(res.params["alpha"], 3), " trend slope b0:", round(res.params["b0"], 3))

forecast = res.forecast(12)
intervals = res.prediction_intervals(12, alpha=0.2)      # 80% interval
mae = (test - forecast).abs().mean()
print(f"MAE: {mae:.1f}")
print(pd.concat([forecast.rename("forecast"), intervals], axis=1).head())
