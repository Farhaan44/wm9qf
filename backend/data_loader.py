import pandas as pd


#loading the csv and validating the columns
valid = {"Member_number", "Date", "itemDescription"}

df = pd.read_csv(
    '../data/Supermarket_dataset_PAI.csv',
    dtype=str,
    keep_default_na=False,
    encoding="utf-8-sig",)

print(df.shape)