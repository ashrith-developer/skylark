import os
import sys
import time
import json
import pandas as pd
import requests
from dotenv import load_dotenv

# Load existing environment variables
load_dotenv()

# Configuration
MONDAY_API_URL = "https://api.monday.com/v2"

def get_headers(api_key):
    return {
        "Authorization": api_key,
        "Content-Type": "application/json",
        "API-Version": "2023-10"
    }

def run_query(query, variables, api_key):
    payload = {"query": query, "variables": variables}
    response = requests.post(MONDAY_API_URL, json=payload, headers=get_headers(api_key))
    if response.status_code == 200:
        data = response.json()
        if "errors" in data:
            raise Exception(f"GraphQL Errors: {json.dumps(data['errors'], indent=2)}")
        return data["data"]
    else:
        raise Exception(f"HTTP Error {response.status_code}: {response.text}")

def clean_deals_data(filepath):
    print(f"Reading Deals data from: {filepath}")
    df = pd.read_csv(filepath)
    
    # Exclude any rows that duplicate the header line
    # Sometimes header lines like "Deal Name,Owner code..." are repeating or shifted
    # Check for rows that have 'Deal Status' as the value of the 'Deal Status' column
    df = df[df['Deal Status'] != 'Deal Status']
    df = df[df['Deal Name'] != 'Deal Name']
    # Filter out empty/blank rows
    df = df.dropna(subset=['Deal Name'])
    
    # Strip whitespace from column names and string columns
    df.columns = [c.strip() for c in df.columns]
    for col in df.select_dtypes(include='object').columns:
        df[col] = df[col].astype(str).str.strip()
        
    print(f"Cleaned Deals row count: {len(df)}")
    return df

def clean_work_orders_data(filepath):
    print(f"Reading Work Orders data from: {filepath}")
    # Read, skipping the first row which is blank (has only commas)
    df = pd.read_csv(filepath, skiprows=1)
    
    # Strip whitespace from columns
    df.columns = [c.strip() for c in df.columns]
    # Filter out rows that are entirely null or missing critical identifiers
    df = df.dropna(subset=['Deal name masked'])
    
    for col in df.select_dtypes(include='object').columns:
        df[col] = df[col].astype(str).str.strip()
        
    print(f"Cleaned Work Orders row count: {len(df)}")
    return df

def create_board(board_name, api_key):
    query = """
    mutation ($name: String!) {
      create_board (board_name: $name, board_kind: public) {
        id
      }
    }
    """
    res = run_query(query, {"name": board_name}, api_key)
    return res["create_board"]["id"]

def create_column(board_id, title, column_type, api_key):
    query = """
    mutation ($boardId: ID!, $title: String!, $type: ColumnType!) {
      create_column (board_id: $boardId, title: $title, column_type: $type) {
        id
      }
    }
    """
    variables = {
        "boardId": board_id,
        "title": title,
        "type": column_type
    }
    res = run_query(query, variables, api_key)
    return res["create_column"]["id"]

def map_column_type(col_name):
    # Map pandas columns to Monday column types
    col_lower = col_name.lower()
    if any(k in col_lower for k in ["date", "close date", "delivery date"]):
        return "date"
    elif any(k in col_lower for k in ["value", "amount", "rupees", "masked"]):
        return "numbers"
    else:
        return "text"

def upload_rows(board_id, df, col_map, name_col, api_key):
    query = """
    mutation ($boardId: ID!, $itemName: String!, $columnValues: JSON!) {
      create_item (board_id: $boardId, item_name: $itemName, column_values: $columnValues) {
        id
      }
    }
    """
    
    total = len(df)
    print(f"Uploading {total} items to board {board_id}...")
    for index, row in df.iterrows():
        item_name = str(row[name_col]) if pd.notna(row[name_col]) else "Unnamed Item"
        
        column_values = {}
        for col_title, col_id in col_map.items():
            if col_title == name_col:
                continue
            val = row[col_title]
            
            # Format value based on type
            if pd.isna(val) or str(val) == "nan" or str(val).strip() == "":
                continue
                
            col_type = map_column_type(col_title)
            if col_type == "date":
                # Convert date format to YYYY-MM-DD
                try:
                    # Parse with pandas
                    parsed_date = pd.to_datetime(val).strftime("%Y-%m-%d")
                    column_values[col_id] = {"date": parsed_date}
                except:
                    # If date parsing fails, send as string or ignore
                    pass
            elif col_type == "numbers":
                # Clean numeric values
                cleaned_num = str(val).replace("$", "").replace(",", "").replace(" ", "")
                column_values[col_id] = cleaned_num
            else:
                column_values[col_id] = str(val)
                
        # API Mutation
        variables = {
            "boardId": board_id,
            "itemName": item_name,
            "columnValues": json.dumps(column_values)
        }
        
        try:
            run_query(query, variables, api_key)
        except Exception as e:
            print(f"Error uploading row {index} ({item_name}): {e}")
            
        # Slight delay to respect Monday's complexity budget/rate limits
        time.sleep(0.15)
        
        if (index + 1) % 25 == 0 or (index + 1) == total:
            print(f"Progress: {index + 1}/{total} rows uploaded")

def main():
    print("Monday.com Data Import Tool")
    print("--------------------------")
    
    # 1. Get API Key
    api_key = os.getenv("MONDAY_API_KEY")
    if not api_key:
        api_key = input("Enter your Monday.com API Key: ").strip()
        if not api_key:
            print("API Key is required!")
            sys.exit(1)
            
    # File Paths in workspace
    deals_file = "Deal funnel Data.xlsx - Deal tracker.csv"
    orders_file = "Work_Order_Tracker Data.xlsx - work order tracker.csv"
    
    if not os.path.exists(deals_file) or not os.path.exists(orders_file):
        print("Error: Excel/CSV data files not found in workspace!")
        print(f"Make sure {deals_file} and {orders_file} exist.")
        sys.exit(1)
        
    # Clean data
    deals_df = clean_deals_data(deals_file)
    orders_df = clean_work_orders_data(orders_file)
    
    # Create Boards
    print("\nCreating Deals board on Monday.com...")
    deals_board_id = create_board("Deals Board (Skylark)", api_key)
    print(f"Created Deals board ID: {deals_board_id}")
    
    print("\nCreating Work Orders board on Monday.com...")
    orders_board_id = create_board("Work Orders Board (Skylark)", api_key)
    print(f"Created Work Orders board ID: {orders_board_id}")
    
    # Create columns & upload Deals
    print("\nSetting up column structure for Deals Board...")
    deals_col_map = {}
    for col in deals_df.columns:
        if col == "Deal Name":
            deals_col_map[col] = "name" # name is default column ID
            continue
        c_type = map_column_type(col)
        print(f"Creating column '{col}' (Type: {c_type})")
        c_id = create_column(deals_board_id, col, c_type, api_key)
        deals_col_map[col] = c_id
        time.sleep(0.2)
        
    print("\nUploading Deals rows...")
    upload_rows(deals_board_id, deals_df, deals_col_map, "Deal Name", api_key)
    
    # Create columns & upload Work Orders
    print("\nSetting up column structure for Work Orders Board...")
    orders_col_map = {}
    for col in orders_df.columns:
        if col == "Deal name masked":
            orders_col_map[col] = "name"
            continue
        c_type = map_column_type(col)
        print(f"Creating column '{col}' (Type: {c_type})")
        c_id = create_column(orders_board_id, col, c_type, api_key)
        orders_col_map[col] = c_id
        time.sleep(0.2)
        
    print("\nUploading Work Orders rows...")
    upload_rows(orders_board_id, orders_df, orders_col_map, "Deal name masked", api_key)
    
    # Save IDs to .env
    env_content = f"""# Monday.com Config
MONDAY_API_KEY={api_key}
MONDAY_DEALS_BOARD_ID={deals_board_id}
MONDAY_WORK_ORDERS_BOARD_ID={orders_board_id}
"""
    with open(".env", "w") as f:
        f.write(env_content)
        
    print("\n--------------------------")
    print("SUCCESS: Monday.com Boards successfully set up and populated!")
    print(f"Deals Board ID: {deals_board_id}")
    print(f"Work Orders Board ID: {orders_board_id}")
    print("These keys have been written to your workspace .env file.")
    print("--------------------------")

if __name__ == "__main__":
    main()
