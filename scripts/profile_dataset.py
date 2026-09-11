import pandas as pd
import numpy as np
import json
import sys

print("Loading Base.csv ...")
df = pd.read_csv(r"c:\fraud_detection\data\raw\Base.csv")

print(f"Shape: {df.shape}")
print(f"\nColumns:\n{list(df.columns)}")
print(f"\ndtypes:\n{df.dtypes.to_string()}")

target_counts = df["fraud_bool"].value_counts()
print(f"\nTarget distribution:\n{target_counts.to_string()}")
print(f"\nFraud %: {df['fraud_bool'].mean()*100:.4f}%")
print(f"Legitimate %: {(1-df['fraud_bool'].mean())*100:.4f}%")
print(f"Imbalance ratio (Legit:Fraud): {(target_counts[0]/target_counts[1]):.2f}:1")

missing = df.isnull().sum()
print(f"\nMissing per column:")
for c in df.columns:
    m = missing[c]
    pct = (m / len(df)) * 100
    print(f"  {c}: {m} ({pct:.2f}%)")

print(f"\nTotal missing cells: {df.isnull().sum().sum()}")

print("\nUnique counts per col:")
for c in df.columns:
    print(f"  {c}: {df[c].nunique()} unique | dtype={df[c].dtype} | sample vals={list(df[c].dropna().unique()[:5])}")

# Numerical summary
num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
print(f"\nNumerical columns ({len(num_cols)}): {num_cols}")

obj_cols = df.select_dtypes(include=["object"]).columns.tolist()
print(f"\nObject/String columns ({len(obj_cols)}): {obj_cols}")

# Month distribution
if "month" in df.columns:
    print(f"\nMonth distribution:\n{df['month'].value_counts().sort_index().to_string()}")
    print(f"\nFraud rate by month:")
    monthly = df.groupby("month")["fraud_bool"].agg(["count","sum","mean"]).round(4)
    print(monthly.to_string())

# Categorical fraud rates
print("\nFraud rate by categorical features:")
for c in obj_cols:
    if c != "fraud_bool":
        gr = df.groupby(c)["fraud_bool"].mean().sort_values(ascending=False)
        print(f"\n  {c}:\n{gr.to_string()}")

# Numerical stats
print("\nNumerical describe (fraud=1 vs fraud=0):")
for c in num_cols:
    if c not in ["fraud_bool","month"]:
        fraud_mean = df[df["fraud_bool"]==1][c].mean()
        legit_mean = df[df["fraud_bool"]==0][c].mean()
        print(f"  {c}: fraud_mean={fraud_mean:.4f}, legit_mean={legit_mean:.4f}")

print("\nDone.")
