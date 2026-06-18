import pandas as pd
import numpy as np
import pytest

from src.transform import (
    clean_customers,
    clean_products,
    clean_orders,
    clean_payments,
    clean_events,
)

def test_clean_customers_phone_normalization():
    df = pd.DataFrame({
        'customer_id': [1, 2, 3, 4],
        'full_name': ['Test User', 'Test User', 'Test User', 'Test User'],
        'phone': ['81234567890', '1234567890', '+74951234567', 'UNKNOWN'],
    })
    result = clean_customers(df)
    
    assert result['phone_normalized'].iloc[0] == '+71234567890'
    assert result['phone_normalized'].iloc[1] == '+71234567890'
    assert result['phone_normalized'].iloc[2] == '+74951234567'
    assert pd.isna(result['phone_normalized'].iloc[3])


def test_clean_customers_name_cleaning():
    df = pd.DataFrame({
        'customer_id': [1],
        'full_name': ['г-н Иванов Иван Иванович'],
        'phone': [None],
    })
    result = clean_customers(df)
    
    assert result['full_name_clean'].iloc[0] == 'Иванов Иван Иванович'


def test_clean_customers_unknown_to_nan():
    df = pd.DataFrame({
        'customer_id': [1],
        'full_name': ['UNKNOWN'],
        'email': [''],
        'phone': ['UNKNOWN'],
        'city': [' '],
    })
    result = clean_customers(df)
    
    assert pd.isna(result['full_name_clean'].iloc[0])
    assert pd.isna(result['email'].iloc[0])
    assert pd.isna(result['phone_normalized'].iloc[0])
    assert pd.isna(result['city'].iloc[0])

def test_clean_products_is_active_mapping():
    df = pd.DataFrame({
        'product_id': [1, 2, 3],
        'product_name': ['A', 'B', 'C'],
        'is_active': ['ИСТИНА', 'ЛОЖЬ', True],
    })
    result = clean_products(df)
    
    assert result['is_active'].tolist() == [True, False, True]


def test_clean_products_price_with_comma():
    df = pd.DataFrame({
        'product_id': [1],
        'product_name': ['X'],
        'price': ['1234,56'],
    })
    result = clean_products(df)
    
    assert result['price'].iloc[0] == 1234.56


# ============ clean_orders ============

def test_clean_orders_numeric_and_timestamp():
    df = pd.DataFrame({
        'order_id': [1],
        'customer_id': [10],
        'product_id': [20],
        'quantity': ['5'],
        'unit_price': ['199.99'],
        'order_timestamp': ['2025-01-15 10:30:00'],
        'status': ['completed'],
    })
    result = clean_orders(df)
    
    assert result['quantity'].iloc[0] == 5
    assert result['unit_price'].iloc[0] == 199.99
    assert pd.api.types.is_datetime64_any_dtype(result['order_timestamp'])


# ============ clean_payments ============

def test_clean_payments_error_amount():
    df = pd.DataFrame({
        'payment_id': [1, 2],
        'order_id': [100, 101],
        'amount': ['error_amount', '450.75'],
        'payment_timestamp': ['2025-01-01', '2025-01-02'],
    })
    result = clean_payments(df)
    
    assert pd.isna(result['amount'].iloc[0])
    assert result['amount'].iloc[1] == 450.75


# ============ clean_events ============

def test_clean_events_timestamp_parsing():
    df = pd.DataFrame({
        'event_id': [1],
        'customer_id': [5],
        'event_type': ['view'],
        'event_timestamp': ['2025-06-18 14:22:00'],
    })
    result = clean_events(df)
    
    assert pd.api.types.is_datetime64_any_dtype(result['event_timestamp'])


if __name__ == "__main__":
    # Allow running directly with pytest
    pytest.main([__file__, "-v"])