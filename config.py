# ============================================================
# config.py — Central Project Configuration
# Fraud Detection | BAF Dataset Suite
# ============================================================

import os
from pathlib import Path

# ── Reproducibility ──────────────────────────────────────────
RANDOM_SEED = 42

# ── Project Root ─────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.resolve()

# ── Directory Paths ──────────────────────────────────────────
DATA_DIR       = PROJECT_ROOT / "data"
RAW_DIR        = DATA_DIR / "raw"
PROCESSED_DIR  = DATA_DIR / "processed"
NOTEBOOKS_DIR  = PROJECT_ROOT / "notebooks"
RESEARCH_DIR   = PROJECT_ROOT / "research"
FIGURES_DIR    = PROJECT_ROOT / "figures"
MODELS_DIR     = PROJECT_ROOT / "models"
RESULTS_DIR    = PROJECT_ROOT / "results"

# ── Dataset File Paths ───────────────────────────────────────
DATASET_FILES = {
    "base":       RAW_DIR / "Base.csv",
    "variant_1":  RAW_DIR / "Variant I.csv",
    "variant_2":  RAW_DIR / "Variant II.csv",
    "variant_3":  RAW_DIR / "Variant III.csv",
    "variant_4":  RAW_DIR / "Variant IV.csv",
    "variant_5":  RAW_DIR / "Variant V.csv",
}

# Primary dataset for Phase 1 analysis
PRIMARY_DATASET = DATASET_FILES["base"]

# ── Column Names ─────────────────────────────────────────────
TARGET_COL = "fraud_bool"

# Columns to inspect for graph entity detection
POTENTIAL_ENTITY_COLS = [
    "device_fraud_count",
    "phone_home_valid",
    "phone_mobile_valid",
    "email_is_free",
    "zip_count_4w",
    "bank_months_count",
    "bank_branch_count_8w",
    "foreign_request",
    "device_os",
    "source",
    "payment_type",
    "housing_status",
    "employment_status",
]

# Known sensitive / demographic columns (to be verified from paper)
SENSITIVE_COLS_CANDIDATE = [
    "customer_age",
    "income",
    "housing_status",
    "employment_status",
    "foreign_request",
]

# ── Figure Settings ───────────────────────────────────────────
FIGURE_DPI   = 150
FIGURE_FORMAT = "png"

# ── Pandas Display ────────────────────────────────────────────
import pandas as pd
pd.set_option("display.max_columns", 50)
pd.set_option("display.max_rows", 100)
pd.set_option("display.float_format", "{:.4f}".format)

# ── Matplotlib Style ──────────────────────────────────────────
import matplotlib
matplotlib.rcParams.update({
    "figure.dpi":      FIGURE_DPI,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "font.family":     "sans-serif",
})
