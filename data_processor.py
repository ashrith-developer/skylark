import pandas as pd
import numpy as np
import re

# Standard sectors dictionary mapping lower-case substrings to canonical sector names
SECTOR_MAP = {
    "renew": "Renewables",
    "solar": "Renewables",
    "wind": "Renewables",
    "mine": "Mining",
    "mining": "Mining",
    "power": "Powerline",
    "trans": "Powerline",
    "rail": "Railways",
    "railway": "Railways",
    "tender": "Tender",
    "dsp": "DSP",
    "construct": "Construction",
    "security": "Security and Surveillance",
    "surveillance": "Security and Surveillance",
    "aviat": "Aviation",
    "manufac": "Manufacturing",
}

def standardize_sector(val):
    if pd.isna(val) or not isinstance(val, str) or val.strip() == "":
        return "Others"
    
    val_clean = val.lower().strip()
    for key, canonical in SECTOR_MAP.items():
        if key in val_clean:
            return canonical
    return "Others"

def clean_numeric(val):
    if pd.isna(val):
        return np.nan
    val_str = str(val).strip().replace(",", "").replace("$", "").replace(" ", "")
    # Check if value is a placeholder error like #VALUE! or empty
    if val_str == "" or "#" in val_str or "nan" in val_str.lower() or "na" in val_str.lower():
        return np.nan
    try:
        return float(val_str)
    except ValueError:
        return np.nan

def clean_date(val):
    if pd.isna(val):
        return pd.NaT
    val_str = str(val).strip()
    if val_str == "" or val_str.lower() in ["nan", "na", "null", "none"]:
        return pd.NaT
    try:
        # Standardize to YYYY-MM-DD
        return pd.to_datetime(val_str).date()
    except Exception:
        return pd.NaT

def generate_deals_dq_report(df: pd.DataFrame) -> dict:
    total_records = len(df)
    report = {
        "total_records": total_records,
        "missing_counts": {},
        "missing_pct": {},
        "warnings": []
    }
    
    # Check critical columns
    critical_cols = {
        "Deal Name": "Deal Name",
        "Deal Status": "Deal Status",
        "Masked Deal value": "Deal Value",
        "Close Date (A)": "Close Date",
        "Sector/service": "Sector/Service"
    }
    
    for df_col, display_name in critical_cols.items():
        if df_col in df.columns:
            missing_cnt = df[df_col].isna().sum()
            pct = (missing_cnt / total_records) * 100 if total_records > 0 else 0
            report["missing_counts"][display_name] = int(missing_cnt)
            report["missing_pct"][display_name] = round(pct, 2)
            
            if pct > 0:
                report["warnings"].append(
                    f"{display_name} has {missing_cnt} missing values ({round(pct, 1)}%)."
                )
                
    # Specific warnings for high-risk data issues
    if "Masked Deal value" in df.columns:
        zero_deals = (df["Masked Deal value"] == 0).sum()
        if zero_deals > 0:
            report["warnings"].append(
                f"{zero_deals} deals have a recorded value of exactly 0. These might be unrecorded values."
            )
            
    return report

def generate_orders_dq_report(df: pd.DataFrame) -> dict:
    total_records = len(df)
    report = {
        "total_records": total_records,
        "missing_counts": {},
        "missing_pct": {},
        "warnings": []
    }
    
    critical_cols = {
        "Deal name masked": "Deal Name",
        "Execution Status": "Execution Status",
        "Amount in Rupees (Excl of GST) (Masked)": "Amount Excl. GST",
        "Date of PO/LOI": "PO Date",
        "Sector": "Sector"
    }
    
    for df_col, display_name in critical_cols.items():
        if df_col in df.columns:
            missing_cnt = df[df_col].isna().sum()
            pct = (missing_cnt / total_records) * 100 if total_records > 0 else 0
            report["missing_counts"][display_name] = int(missing_cnt)
            report["missing_pct"][display_name] = round(pct, 2)
            
            if pct > 0:
                report["warnings"].append(
                    f"{display_name} has {missing_cnt} missing values ({round(pct, 1)}%)."
                )
                
    # Check logical consistency warnings
    if "Probable Start Date" in df.columns and "Probable End Date" in df.columns:
        valid_dates = df.dropna(subset=["Probable Start Date", "Probable End Date"])
        mismatch_cnt = (valid_dates["Probable Start Date"] > valid_dates["Probable End Date"]).sum()
        if mismatch_cnt > 0:
            report["warnings"].append(
                f"{mismatch_cnt} work orders have a 'Probable Start Date' that occurs after their 'Probable End Date'."
            )
            
    return report

def normalize_deals(raw_rows: list) -> tuple[pd.DataFrame, dict]:
    """
    Cleans raw board data from the Deals board.
    Returns (cleaned_dataframe, data_quality_report).
    """
    if not raw_rows:
        return pd.DataFrame(), {"warnings": ["No Deals data available."]}
        
    df = pd.DataFrame(raw_rows)
    
    # 1. Clean item name column
    if "item_name" in df.columns:
        df["Deal Name"] = df["item_name"]
        
    # Standardize column titles
    df.columns = [c.strip() for c in df.columns]
    
    # 2. Clean numeric/currency values
    if "Masked Deal value" in df.columns:
        df["Masked Deal value"] = df["Masked Deal value"].apply(clean_numeric)
    else:
        df["Masked Deal value"] = np.nan
        
    # 3. Clean Date columns
    date_cols = ["Close Date (A)", "Tentative Close Date", "Created Date"]
    for col in date_cols:
        if col in df.columns:
            df[col] = df[col].apply(clean_date)
        else:
            df[col] = pd.NaT
            
    # 4. Standardize Sector category names
    if "Sector/service" in df.columns:
        df["Sector/service"] = df["Sector/service"].apply(standardize_sector)
    else:
        df["Sector/service"] = "Others"
        
    # Clean up textual columns
    text_cols = ["Deal Status", "Closure Probability", "Deal Stage", "Product deal"]
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace(["nan", "None", "null", "NA"], np.nan)
        else:
            df[col] = np.nan

    # Generate the DQ Report
    dq_report = generate_deals_dq_report(df)
    
    return df, dq_report

def normalize_work_orders(raw_rows: list) -> tuple[pd.DataFrame, dict]:
    """
    Cleans raw board data from the Work Orders board.
    Returns (cleaned_dataframe, data_quality_report).
    """
    if not raw_rows:
        return pd.DataFrame(), {"warnings": ["No Work Orders data available."]}
        
    df = pd.DataFrame(raw_rows)
    
    # 1. Clean item name column
    if "item_name" in df.columns:
        df["Deal name masked"] = df["item_name"]
        
    df.columns = [c.strip() for c in df.columns]
    
    # 2. Clean numeric columns
    numeric_cols = [
        "Amount in Rupees (Excl of GST) (Masked)",
        "Amount in Rupees (Incl of GST) (Masked)",
        "Billed Value in Rupees (Excl of GST.) (Masked)",
        "Billed Value in Rupees (Incl of GST.) (Masked)",
        "Collected Amount in Rupees (Incl of GST.) (Masked)",
        "Amount to be billed in Rs. (Exl. of GST) (Masked)",
        "Amount to be billed in Rs. (Incl. of GST) (Masked)",
        "Amount Receivable (Masked)"
    ]
    
    for col in numeric_cols:
        if col in df.columns:
            df[col] = df[col].apply(clean_numeric)
        else:
            df[col] = np.nan
            
    # 3. Clean Date columns
    date_cols = [
        "Data Delivery Date",
        "Date of PO/LOI",
        "Probable Start Date",
        "Probable End Date",
        "Last invoice date",
        "Collection Date"
    ]
    
    for col in date_cols:
        if col in df.columns:
            df[col] = df[col].apply(clean_date)
        else:
            df[col] = pd.NaT
            
    # 4. Standardize Sector category
    if "Sector" in df.columns:
        df["Sector"] = df["Sector"].apply(standardize_sector)
    else:
        df["Sector"] = "Others"
        
    # Clean text columns
    text_cols = [
        "Customer Name Code", "Serial #", "Nature of Work",
        "Execution Status", "Document Type", "BD/KAM Personnel code",
        "Type of Work", "Invoice Status", "Billing Status", "Collection status"
    ]
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace(["nan", "None", "null", "NA"], np.nan)
        else:
            df[col] = np.nan
            
    # Generate the DQ Report
    dq_report = generate_orders_dq_report(df)
    
    return df, dq_report
