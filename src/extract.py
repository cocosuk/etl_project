import pandas as pd
import json
import xml.etree.ElementTree as ET
from pathlib import Path

DATA_DIR = Path("data")

def load_customers():
    df = pd.read_csv(DATA_DIR / "customers.csv", sep=',', on_bad_lines='skip')
    before = len(df)
    df = df.drop_duplicates(subset=['customer_id']).reset_index(drop=True)
    print(f"customers.csv: {before} → {len(df)} уникальных строк")
    return df

def load_orders():
    with open(DATA_DIR / "orders.json", 'r', encoding='utf-8') as f:
        data = json.load(f)
    df = pd.DataFrame(data)
    before = len(df)
    df = df.drop_duplicates(subset=['order_id']).reset_index(drop=True)
    print(f"orders.json: {before} → {len(df)} уникальных строк")
    return df

def load_products():
    df = pd.read_excel(DATA_DIR / "products.xlsx")
    before = len(df)
    df = df.drop_duplicates(subset=['product_id']).reset_index(drop=True)
    print(f"products.xlsx: {before} → {len(df)} уникальных строк")
    return df

def load_payments():
    df = pd.read_csv(DATA_DIR / "payments.csv", sep='^', on_bad_lines='skip')
    before = len(df)
    df = df.drop_duplicates(subset=['payment_id']).reset_index(drop=True)
    print(f"payments.csv: {before} → {len(df)} уникальных строк")
    return df

def load_events():
    tree = ET.parse(DATA_DIR / "events.xml")
    root = tree.getroot()
    
    events = []
    for event in root.findall('.//event'):
        event_dict = {child.tag: child.text for child in event}
        
        event_id = event_dict.get('event_id')
        if not event_id or event_id in ['BAD_ID', 'bad_id', '', None]:
            continue
        if not str(event_id).strip().isdigit():
            continue
            
        events.append(event_dict)
    
    df = pd.DataFrame(events)
    print(f"events.xml: {len(df)} корректных уникальных строк")
    return df

def load_all_data():
    
    data = {
        'customers': load_customers(),
        'orders': load_orders(),
        'products': load_products(),
        'payments': load_payments(),
        'events': load_events()
    }
    
    print("\nВсе данные успешно загружены!")
    return data

if __name__ == "__main__":
    data_dict = load_all_data()