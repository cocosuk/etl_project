import pandas as pd
import numpy as np

def clean_customers(df):
    df = df.copy()
    
    df.columns = [col.strip().lower().replace(' ', '_') for col in df.columns]
    
    for col in df.select_dtypes(include=['object']).columns:
        df[col] = df[col].astype(str).str.strip()
    
    df.replace(['UNKNOWN', 'unknown', '', ' ', 'nan', 'NaN'], np.nan, inplace=True)
    
    def clean_full_name(name):
        if pd.isna(name):
            return None
        name = str(name).strip()
        
        prefixes = ['г-н', 'г-жа', 'тов.', 'товарищ', 'mr.', 'mrs.', 'ms.', 'mr', 'mrs']
        for p in prefixes:
            name = name.replace(p, '').strip()
        
        name = ' '.join(word.capitalize() for word in name.split())
        name = ' '.join(name.split())
        
        return name if name else None

    if 'full_name' in df.columns:
        df['full_name_clean'] = df['full_name'].apply(clean_full_name)
    
    def normalize_phone(phone):
        if pd.isna(phone):
            return None
        s = ''.join(c for c in str(phone) if c.isdigit() or c == '+')
        if s.startswith('8'):
            s = '+7' + s[1:]
        elif len(s) == 10:
            s = '+7' + s
        elif not s.startswith('+') and s:
            s = '+' + s
        return s if len(s) >= 10 else None

    if 'phone' in df.columns:
        df['phone_normalized'] = df['phone'].apply(normalize_phone)
    
    if 'created_at' in df.columns:
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
    
    print(f"customers очищено → {len(df)} строк")
    return df


def clean_orders(df):
    df = df.copy()
    df.columns = [col.strip().lower() for col in df.columns]
    
    df['order_timestamp'] = pd.to_datetime(df['order_timestamp'], errors='coerce', format='mixed')
    
    for col in ['quantity', 'unit_price']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    print(f"orders очищено → {len(df)} строк")
    return df


def clean_products(df):
    df = df.copy()
    df.columns = [col.strip().lower().replace(' ', '_') for col in df.columns]
    
    if 'is_active' in df.columns:
        df['is_active'] = df['is_active'].map({'ИСТИНА': True, 'ЛОЖЬ': False, True: True, False: False})
    
    if 'price' in df.columns:
        df['price'] = pd.to_numeric(df['price'].astype(str).str.replace(',', '.'), errors='coerce')
    
    print(f"products очищено → {len(df)} строк")
    return df


def clean_payments(df):
    df = df.copy()
    df.columns = [col.strip().lower() for col in df.columns]
    
    df['amount'] = df['amount'].replace('error_amount', np.nan)
    df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
    
    df['payment_timestamp'] = pd.to_datetime(df['payment_timestamp'], errors='coerce')
    
    print(f"payments очищено → {len(df)} строк")
    return df


def clean_events(df):
    df = df.copy()
    df.columns = [col.strip().lower() for col in df.columns]
    
    if 'event_timestamp' in df.columns:
        df['event_timestamp'] = pd.to_datetime(df['event_timestamp'], errors='coerce')
    
    print(f"events очищено → {len(df)} строк")
    return df


def transform_all_data(data_dict):
    
    cleaned = {
        'customers': clean_customers(data_dict['customers']),
        'orders': clean_orders(data_dict['orders']),
        'products': clean_products(data_dict['products']),
        'payments': clean_payments(data_dict['payments']),
        'events': clean_events(data_dict['events'])
    }
    
    print("\nОчистка всех данных завершена!")
    return cleaned