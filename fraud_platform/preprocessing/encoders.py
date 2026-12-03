"""
Encoder Management Module
Handles category and country label encoders with strict validation and safe handling.
"""
import pickle
from pathlib import Path
from typing import List, Set, Union
import numpy as np
import pandas as pd
from ..config import settings
from ..audit.logger import audit_logger

class UnknownCategoryError(ValueError):
    """Raised when an unseen category string is submitted."""
    def __init__(self, category: str, allowed: List[str]):
        super().__init__(
            f"Unrecognized category '{category}'. Allowed categories: {allowed}"
        )
        self.category = category
        self.allowed = allowed

class UnknownCountryError(ValueError):
    """Raised when an unseen country code is submitted."""
    def __init__(self, country: str, allowed: List[str]):
        super().__init__(
            f"Unrecognized country code '{country}'. Allowed countries: {allowed}"
        )
        self.country = country
        self.allowed = allowed

class EncoderManager:
    """Loads and encapsulates LabelEncoders for country and category."""
    def __init__(
        self,
        category_path: Path = settings.category_encoder_path,
        country_path: Path = settings.country_encoder_path
    ):
        self.category_path = category_path
        self.country_path = country_path
        
        self.category_encoder = self._load_encoder(category_path, "category")
        self.country_encoder = self._load_encoder(country_path, "country")
        
        self.allowed_categories: List[str] = [str(c) for c in self.category_encoder.classes_]
        self.allowed_countries: List[str] = [str(c) for c in self.country_encoder.classes_]
        
        self._cat_set: Set[str] = set(self.allowed_categories)
        self._country_set: Set[str] = set(self.allowed_countries)
        
        # Fast lookup dictionaries
        self._cat_map = {cat: idx for idx, cat in enumerate(self.allowed_categories)}
        self._country_map = {country: idx for idx, country in enumerate(self.allowed_countries)}

    def _load_encoder(self, path: Path, name: str):
        if not path.exists():
            raise FileNotFoundError(f"{name} encoder artifact not found at {path}")
        with open(path, "rb") as f:
            encoder = pickle.load(f)
            audit_logger.info(f"Loaded {name} encoder with {len(encoder.classes_)} classes.")
            return encoder

    def encode_category(self, cat: Union[str, int]) -> int:
        """Encodes a single category value strictly. Never silently defaults."""
        if isinstance(cat, (int, np.integer)):
            if 0 <= cat < len(self.allowed_categories):
                return int(cat)
            raise ValueError(
                f"category_enc code {cat} out of valid range [0, {len(self.allowed_categories)-1}]"
            )
        cat_str = str(cat).strip().lower()
        if cat_str not in self._cat_set:
            raise UnknownCategoryError(cat_str, self.allowed_categories)
        return self._cat_map[cat_str]

    def encode_country(self, country: Union[str, int]) -> int:
        """Encodes a single country code strictly. Never silently defaults."""
        if isinstance(country, (int, np.integer)):
            if 0 <= country < len(self.allowed_countries):
                return int(country)
            raise ValueError(
                f"country_enc code {country} out of valid range [0, {len(self.allowed_countries)-1}]"
            )
        country_str = str(country).strip().upper()
        if country_str not in self._country_set:
            raise UnknownCountryError(country_str, self.allowed_countries)
        return self._country_map[country_str]

    def encode_category_series(self, series: pd.Series) -> pd.Series:
        """Encodes a Pandas Series of category strings/ints strictly."""
        # Check if already numeric
        if pd.api.types.is_numeric_dtype(series):
            invalid = series[~series.between(0, len(self.allowed_categories) - 1)]
            if len(invalid) > 0:
                raise ValueError(f"Found invalid numeric category codes: {invalid.unique().tolist()}")
            return series.astype(int)
        
        # String encoding
        str_series = series.astype(str).str.strip().str.lower()
        unknowns = set(str_series.unique()) - self._cat_set
        if unknowns:
            raise UnknownCategoryError(list(unknowns)[0], self.allowed_categories)
        return str_series.map(self._cat_map).astype(int)

    def encode_country_series(self, series: pd.Series) -> pd.Series:
        """Encodes a Pandas Series of country strings/ints strictly."""
        if pd.api.types.is_numeric_dtype(series):
            invalid = series[~series.between(0, len(self.allowed_countries) - 1)]
            if len(invalid) > 0:
                raise ValueError(f"Found invalid numeric country codes: {invalid.unique().tolist()}")
            return series.astype(int)
            
        str_series = series.astype(str).str.strip().str.upper()
        unknowns = set(str_series.unique()) - self._country_set
        if unknowns:
            raise UnknownCountryError(list(unknowns)[0], self.allowed_countries)
        return str_series.map(self._country_map).astype(int)
