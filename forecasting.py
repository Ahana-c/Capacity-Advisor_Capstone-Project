import pandas as pd
from prophet import Prophet
from sklearn.linear_model import LinearRegression
import numpy as np


# ----------------------------- #
# Generic Prophet Forecast
# ----------------------------- #
def prophet_forecast(samples, metric_path, periods=60, freq='S'):
    """
    Generic Prophet forecaster for any metric (CPU, Memory, Network).
    Args:
        samples: list of dicts containing time series samples
        metric_path: list of nested keys, e.g. ['cpu', 'total_percent']
        periods: number of future data points to predict
        freq: frequency string for Prophet (e.g. 'S', 'T', 'H')
    Returns:
        Forecast DataFrame with ds, yhat, yhat_lower, yhat_upper
    """
    rows = []
    for s in samples:
        try:
            v = s
            for k in metric_path:
                v = v[k]
            # ensure timezone-naive timestamp
            rows.append({'ds': pd.to_datetime(s['timestamp']).tz_localize(None), 'y': float(v)})
        except Exception:
            continue

    if not rows:
        return None

    df = pd.DataFrame(rows).sort_values('ds')
    m = Prophet()
    m.fit(df)
    future = m.make_future_dataframe(periods=periods, freq=freq)
    fc = m.predict(future)
    return fc[['ds', 'yhat', 'yhat_lower', 'yhat_upper']]


# ----------------------------- #
# Disk Usage Forecast (Linear Regression)
# ----------------------------- #
def linear_disk_forecast(samples, partition_mountpoint=None, predict_days=None):
    """
    Predict when disk usage will reach 90% using Linear Regression.
    Args:
        samples: list of dicts with disk usage info
        partition_mountpoint: optional specific partition to analyze
    Returns:
        Dict with predicted_full_date and days_needed
    """
    rows = []
    for s in samples:
        try:
            disks = s.get('disks', [])
            if not disks:
                continue
            if partition_mountpoint:
                chosen = next((d for d in disks if d['mountpoint'] == partition_mountpoint), disks[0])
                percent = float(chosen.get('percent', 0.0))
            else:
                percent = float(sum(d.get('percent', 0) for d in disks) / len(disks))
            rows.append({'ds': pd.to_datetime(s['timestamp']).tz_localize(None), 'percent': percent})
        except Exception:
            continue

    if not rows:
        return None

    df = pd.DataFrame(rows).sort_values('ds')
    df['ts'] = (df['ds'] - df['ds'].min()).dt.total_seconds() / (3600 * 24)  # days since start
    X = df[['ts']].values
    y = df['percent'].values
    model = LinearRegression()
    model.fit(X, y)

    # predict when usage crosses 90%
    if model.coef_[0] <= 0:
        return None
    remaining = (90 - y[-1])
    if remaining <= 0:
        return {"predicted_full_date": df['ds'].max().isoformat(), "days_needed": 0}

    days_needed = remaining / model.coef_[0]
    predicted_date = (df['ds'].max() + pd.Timedelta(days=days_needed)).isoformat()

    # for visualization, generate trend line
    future_ts = np.linspace(X.min(), X.max() + days_needed, 100)
    y_pred = model.predict(future_ts.reshape(-1, 1))
    trend_df = pd.DataFrame({
        "ds": [df['ds'].min() + pd.Timedelta(days=float(t)) for t in future_ts],
        "yhat": y_pred
    })

    return {
        "predicted_full_date": predicted_date,
        "days_needed": float(days_needed),
        "trend_df": trend_df
    }


# ----------------------------- #
# CPU Utilization Forecast
# ----------------------------- #
def forecast_cpu(samples, periods=300, freq='S'):
    """Forecast CPU utilization (%) using Prophet."""
    return prophet_forecast(samples, ['cpu', 'total_percent'], periods, freq)


# ----------------------------- #
# Memory Utilization Forecast
# ----------------------------- #
def forecast_memory(samples, periods=300, freq='S'):
    """Forecast Memory utilization (%) using Prophet."""
    return prophet_forecast(samples, ['memory', 'percent'], periods, freq)


# ----------------------------- #
# Network Load Forecast
# ----------------------------- #
def forecast_network(samples, periods=300, freq='S'):
    """
    Forecast total network throughput (bytes sent + bytes recv per second) using Prophet.
    """
    rows = []
    for s in samples:
        try:
            net = s.get('network', {})
            throughput = float(net.get('bytes_sent_per_sec', 0)) + float(net.get('bytes_recv_per_sec', 0))
            rows.append({'ds': pd.to_datetime(s['timestamp']).tz_localize(None), 'y': throughput})
        except Exception:
            continue

    if not rows:
        return None

    df = pd.DataFrame(rows).sort_values('ds')
    m = Prophet()
    m.fit(df)
    future = m.make_future_dataframe(periods=periods, freq=freq)
    fc = m.predict(future)
    return fc[['ds', 'yhat', 'yhat_lower', 'yhat_upper']]


# ----------------------------- #
# Combined Forecast Helper
# ----------------------------- #
def run_all_forecasts(samples):
    """
    Run all four forecasts together and return results.
    """
    print("Running CPU forecast...")
    cpu_fc = forecast_cpu(samples)

    print("Running Memory forecast...")
    mem_fc = forecast_memory(samples)

    print("Running Disk forecast...")
    disk_fc = linear_disk_forecast(samples)

    print("Running Network forecast...")
    net_fc = forecast_network(samples)

    return {
        "cpu_forecast": cpu_fc,
        "memory_forecast": mem_fc,
        "disk_forecast": disk_fc,
        "network_forecast": net_fc
    }
