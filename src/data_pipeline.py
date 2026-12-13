import pandas as pd


class DataLoader:
    def load_csv(self, file_path):
        # Read everything as plain text first so Python doesn't guess data types
        df = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig"
        )

        # Remove any accidental spaces around the column titles
        df.columns = df.columns.str.strip()

        # Check that all 3 required columns exist
        required = ["Member_number", "Date", "itemDescription"]
        for col in required:
            if col not in df.columns:
                raise ValueError(f"Missing column: {col}")

        return df[required].copy()


class DataCleaner:
    def __init__(self, duplicate_mode="aggregate"):
        # Choose "aggregate" (count quantity) or "drop" (delete repeats)
        self.duplicate_mode = duplicate_mode

    def clean(self, raw_df):
        df = raw_df.copy()
        raw_count = len(df)

        # 1. Remove missing or placeholder values
        placeholders = ["", "na", "n/a", "nan", "null", "none", "-", "unknown"]
        for col in ["Member_number", "Date", "itemDescription"]:
            is_bad = df[col].str.strip().str.lower().isin(placeholders)
            df = df[~is_bad].copy()
        missing_dropped = raw_count - len(df)

        # 2. Keep only positive whole numbers for Member_number
        before = len(df)
        is_valid_member = df["Member_number"].str.strip().str.isdigit()
        df = df[is_valid_member].copy()
        df["member_id"] = df["Member_number"].str.strip().astype(int)
        df = df[df["member_id"] > 0].copy()
        bad_members_dropped = before - len(df)

        # 3. Convert DD-MM-YYYY dates to YYYY-MM-DD
        before = len(df)
        parsed_dates = pd.to_datetime(
            df["Date"].str.strip(),
            format="%d-%m-%Y",
            errors="coerce"
        )
        df = df[parsed_dates.notna()].copy()
        df["transaction_date"] = parsed_dates[parsed_dates.notna()].dt.strftime("%Y-%m-%d")
        bad_dates_dropped = before - len(df)

        # 4. Fix extra spaces and uppercase letters in item names
        no_extra_spaces = df["itemDescription"].str.strip().str.replace(r"\s+", " ", regex=True)
        spaces_fixed = int((no_extra_spaces != df["itemDescription"]).sum())

        lowercase_items = no_extra_spaces.str.lower()
        casing_fixed = int((lowercase_items != no_extra_spaces).sum())
        df["item_name"] = lowercase_items

        # 5. Sort by date and create a basket ID (Member + Date)
        df = df.sort_values(["transaction_date", "member_id", "item_name"])
        df["transaction_id"] = df["member_id"].astype(str) + "_" + df["transaction_date"]

        # 6. Handle duplicate rows (same member, same date, same item)
        duplicates_found = int(df.duplicated(subset=["transaction_id", "item_name"]).sum())

        if self.duplicate_mode == "aggregate":
            clean_df = df.groupby(
                ["transaction_id", "member_id", "transaction_date", "item_name"],
                as_index=False
            ).size()
            clean_df = clean_df.rename(columns={"size": "quantity"})
        else:
            clean_df = df.drop_duplicates(subset=["transaction_id", "item_name"]).copy()
            clean_df["quantity"] = 1
            clean_df = clean_df[
                ["transaction_id", "member_id", "transaction_date", "item_name", "quantity"]
            ]

        # 7. Store a summary dictionary of what was cleaned
        report = {
            "raw_rows": raw_count,
            "missing_dropped": missing_dropped,
            "bad_members_dropped": bad_members_dropped,
            "bad_dates_dropped": bad_dates_dropped,
            "spaces_fixed": spaces_fixed,
            "casing_fixed": casing_fixed,
            "duplicates_found": duplicates_found,
            "clean_rows": len(clean_df),
            "unique_baskets": int(clean_df["transaction_id"].nunique())
        }

        return clean_df, report