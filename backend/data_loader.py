import pandas as pd


#loading the csv and validating the columns
valid_cols = {"Member_number", "Date", "itemDescription"}

df = pd.read_csv(
    '../data/Supermarket_dataset_PAI.csv',
    dtype=str,
    keep_default_na=False,
    encoding="utf-8-sig",)

actual_cols = df.columns.str.strip().str.lower() #make it lowercase and stripped

#check if dataset columns are present
if {col.lower() for col in valid_cols} - set(actual_cols):
    raise ValueError("columns are not matching: member_number, date, itemdescription")

print(df.shape) 


#check 
PLACEHOLDERS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?", "unknown"}

for col in ["Member_number", "Date", "itemDescription"]:
    df[col] = df[col].str.strip()
    is_placeholder = df[col].str.lower().isin(PLACEHOLDERS)
    df.loc[is_placeholder, col] = pd.NA

missing_dropped = int(df.isna().any(axis=1).sum())
df = df.dropna().copy()


print(df.shape) 