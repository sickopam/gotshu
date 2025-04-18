import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler

def hype_score(csv_path):
    df = pd.read_csv(csv_path)

    # Ensure numeric
    df = df[pd.to_numeric(df['lastSale'], errors='coerce').notnull()]
    df = df[pd.to_numeric(df['currentLastSale'], errors='coerce').notnull()]
    df['lastSale'] = df['lastSale'].astype(float)
    df['currentLastSale'] = df['currentLastSale'].astype(float)
    df = df[(df['lastSale'] > 0) & (df['currentLastSale'] > 0)]

    # Price growth
    df['saleGrowth'] = (df['currentLastSale'] - df['lastSale']) / df['lastSale']
    df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=['saleGrowth'])

    # Normalize sale growth
    scaler_growth = MinMaxScaler()
    df['saleGrowth_norm'] = scaler_growth.fit_transform(df[['saleGrowth']])

    # Sale score = value + growth
    df['saleScore'] = 0.7 * df['currentLastSale'] + 0.3 * df['saleGrowth_norm']

    features = [
        'saleScore',
        'deadstockSold',
        'pricePremium',
        'volatility',
        'averageDeadstockPrice',
        'annualHigh',
        'annualLow'
    ]
    df = df.dropna(subset=features).copy()

    # Normalize features
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(df[features])
    scaled_df = pd.DataFrame(scaled, columns=features, index=df.index)

    weights = {
        'saleScore': 0.30,
        'deadstockSold': 0.20,
        'pricePremium': 0.15,
        'volatility': 0.15,
        'averageDeadstockPrice': 0.10,
        'annualHigh': 0.05,
        'annualLow': 0.05
    }

    df['hypeScore'] = sum(scaled_df[feat] * weight for feat, weight in weights.items())
    df = df.sort_values('hypeScore', ascending=False).drop_duplicates(subset='item', keep='first')

    return df
