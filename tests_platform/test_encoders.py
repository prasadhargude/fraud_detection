"""
Tests for Category and Country Label Encoders
"""
import pytest
from fraud_platform.preprocessing.encoders import (
    EncoderManager,
    UnknownCategoryError,
    UnknownCountryError
)

@pytest.fixture
def encoders():
    return EncoderManager()

def test_encoder_loading(encoders):
    assert len(encoders.allowed_categories) == 10
    assert len(encoders.allowed_countries) == 10
    assert "electronics" in encoders.allowed_categories
    assert "US" in encoders.allowed_countries

def test_encode_category_success(encoders):
    enc = encoders.encode_category("electronics")
    assert enc == 2
    # Case insensitivity
    assert encoders.encode_category("ELECTRONICS") == 2
    # Numeric passing
    assert encoders.encode_category(2) == 2

def test_encode_country_success(encoders):
    enc = encoders.encode_country("US")
    assert enc == 9
    # Lowercase handling
    assert encoders.encode_country("us") == 9
    # Numeric passing
    assert encoders.encode_country(9) == 9

def test_unknown_category_rejection(encoders):
    with pytest.raises(UnknownCategoryError) as exc_info:
        encoders.encode_category("submarine_rentals")
    assert "submarine_rentals" in str(exc_info.value)
    assert "electronics" in str(exc_info.value)

def test_unknown_country_rejection(encoders):
    with pytest.raises(UnknownCountryError) as exc_info:
        encoders.encode_country("ZZ")
    assert "ZZ" in str(exc_info.value)
    assert "US" in str(exc_info.value)

def test_invalid_numeric_code(encoders):
    with pytest.raises(ValueError):
        encoders.encode_category(999)
    with pytest.raises(ValueError):
        encoders.encode_country(-1)
