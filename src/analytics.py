from collections import Counter
from itertools import combinations
import pandas as pd


class BasketAnalytics:
    def __init__(self, repository):
        # Reuse BasketRepository and its DatabaseManager
        self.repo = repository
        self.db = repository.db

    
    #  OVERALL KPIs (Records, Members, Items, Baskets + Ratios)
    def get_summary_kpis(self):
        """Return core dataset totals plus average basket and member ratios."""
        summary = self.repo.get_overall_summary()

        total_baskets = summary["total_baskets"]
        unique_members = summary["unique_members"]
        total_records = summary["total_records"]
        total_units = summary["total_units"]

        # Guard against division by zero if the database is empty
        summary["avg_unique_items_per_basket"] = (
            round(total_records / total_baskets, 2) if total_baskets > 0 else 0.0
        )
        summary["avg_units_per_basket"] = (
            round(total_units / total_baskets, 2) if total_baskets > 0 else 0.0
        )
        summary["avg_baskets_per_member"] = (
            round(total_baskets / unique_members, 2) if unique_members > 0 else 0.0
        )
        return summary

    #  MOST & LEAST POPULAR ITEMS + MOST ACTIVE MEMBERS
    def get_item_popularity(self, top_n=10):
        """Return both the most popular and least popular items."""
        return {
            "most_popular": self.repo.get_item_frequencies(limit=top_n, least_popular=False),
            "least_popular": self.repo.get_item_frequencies(limit=top_n, least_popular=True),
        }

    def get_most_active_members(self, top_n=10):
        """Return top members ranked by number of baskets and total purchases."""
        return self.repo.get_top_members(limit=top_n)

    # DAILY & MONTHLY BASKET ACTIVITY
    def get_basket_activity(self, period="monthly"):
        """Return basket and unit volume over time ('monthly' or 'daily')."""
        if period == "monthly":
            return self.repo.get_monthly_activity()

        if period == "daily":
            query = """
                SELECT
                    t.transaction_date               AS date,
                    COUNT(DISTINCT t.transaction_id) AS total_baskets,
                    SUM(bi.quantity)                 AS total_units
                FROM transactions t
                JOIN basket_items bi ON t.transaction_id = bi.transaction_id
                GROUP BY t.transaction_date
                ORDER BY t.transaction_date ASC;
            """
            return self.db.fetch_all(query)

        raise ValueError("period must be 'monthly' or 'daily'.")

    # BASKET SIZE ANALYSIS (SQL View + Pandas Statistics)
    def get_basket_size_analysis(self):
        """Calculate min, max, mean, median, std, and distribution of basket sizes."""
        rows = self.db.fetch_all(
            "SELECT unique_items_in_basket, total_units_in_basket FROM vw_basket_summary;"
        )
        if not rows:
            return {"stats": {}, "distribution": []}

        df = pd.DataFrame(rows)
        sizes = df["unique_items_in_basket"]

        stats = {
            "total_baskets": int(len(df)),
            "min_items": int(sizes.min()),
            "max_items": int(sizes.max()),
            "mean_items": round(float(sizes.mean()), 2),
            "median_items": round(float(sizes.median()), 2),
            "std_items": round(float(sizes.std()), 2) if len(sizes) > 1 else 0.0,
            "single_item_baskets": int((sizes == 1).sum()),
        }

        # Count how many baskets have size 1, size 2, size 3, etc.
        dist_series = sizes.value_counts().sort_index()
        distribution = [
            {"basket_size": int(size), "basket_count": int(count)}
            for size, count in dist_series.items()
        ]

        return {"stats": stats, "distribution": distribution}

    # COMMON ITEM COMBINATIONS (AI-Ready Support & Lift Metrics)
    def get_common_item_combinations(self, top_n=10, min_pair_count=2):
        """Find the most frequent 2-item pairs bought together in the same basket."""
        baskets = self.repo.get_all_baskets_as_lists()
        total_baskets = len(baskets)
        if total_baskets == 0:
            return []

        item_counts = Counter()
        pair_counts = Counter()

        for basket in baskets:
            # Deduplicate and sort so ('milk', 'bread') == ('bread', 'milk')
            unique_items = sorted(set(basket))
            item_counts.update(unique_items)

            # Generate every unique 2-item pair inside this basket
            for pair in combinations(unique_items, 2):
                pair_counts[pair] += 1

        results = []
        for (item_a, item_b), count in pair_counts.most_common():
            if count < min_pair_count:
                break

            support_pct = round((count / total_baskets) * 100, 2)
            # Lift > 1 means items are bought together more often than chance
            lift = round(
                (count * total_baskets) / (item_counts[item_a] * item_counts[item_b]),
                2
            )

            results.append({
                "item_a": item_a,
                "item_b": item_b,
                "pair_label": f"{item_a} + {item_b}",
                "co_purchase_count": count,
                "support_pct": support_pct,
                "lift": lift,
            })

            if len(results) >= top_n:
                break

        return results

    # SIMPLE "CUSTOMERS WHO BOUGHT THIS ALSO BOUGHT..." INSIGHTS
    
    def get_also_bought(self, target_item, top_n=5):
        """Recommend items most frequently purchased alongside target_item."""
        clean_target = target_item.strip().lower()
        baskets = self.repo.get_all_baskets_as_lists()

        target_baskets = 0
        co_counts = Counter()

        for basket in baskets:
            unique_items = set(basket)
            if clean_target in unique_items:
                target_baskets += 1
                for other_item in unique_items:
                    if other_item != clean_target:
                        co_counts[other_item] += 1

        if target_baskets == 0:
            return []

        recommendations = []
        for item_name, count in co_counts.most_common(top_n):
            confidence_pct = round((count / target_baskets) * 100, 2)
            recommendations.append({
                "recommended_item": item_name,
                "co_purchase_count": count,
                "confidence_pct": confidence_pct,
            })

        return recommendations

    # MULTI-CRITERIA FILTERING (Supports 8 Criteria — Exceeds Minimum of 3)
    def filter_baskets(
        self,
        member_id=None,
        item_name=None,
        exact_date=None,
        start_date=None,
        end_date=None,
        year=None,
        month=None,
        min_basket_size=None,
        max_basket_size=None,
        min_item_frequency=None,
        limit=500,
    ):
        """Filter basket records using any combination of SQL and Python criteria."""
        # Convert year into an indexed SQL date range if no custom dates were given
        sql_start = start_date
        sql_end = end_date
        if year is not None and not sql_start and not sql_end:
            sql_start = f"{int(year)}-01-01"
            sql_end = f"{int(year)}-12-31"

        # If we need extra filtering in Python, don't cut rows early with SQL LIMIT
        needs_post_filter = (
            (month is not None)
            or (min_item_frequency is not None)
            or (year is not None and (start_date or end_date))
        )

        rows = self.repo.search_records(
            member_id=member_id,
            item_name=item_name,
            exact_date=exact_date,
            start_date=sql_start,
            end_date=sql_end,
            min_basket_size=min_basket_size,
            max_basket_size=max_basket_size,
            limit=None if needs_post_filter else limit,
        )

        columns = [
            "transaction_id", "member_id", "transaction_date",
            "item_name", "quantity", "basket_size"
        ]
        if not rows:
            return pd.DataFrame(columns=columns)

        df = pd.DataFrame(rows)

        # Optional year filter (if user also supplied start_date/end_date)
        if year is not None:
            df = df[df["transaction_date"].str.slice(0, 4) == str(int(year))].copy()

        # Optional month filter (1–12, works across one year or all years)
        if month is not None:
            month_num = int(month)
            if month_num < 1 or month_num > 12:
                raise ValueError("Month must be between 1 and 12.")
            month_str = f"{month_num:02d}"
            df = df[df["transaction_date"].str.slice(5, 7) == month_str].copy()

        # Optional item-frequency filter using SQL HAVING
        if min_item_frequency is not None:
            freq_rows = self.db.fetch_all(
                """
                SELECT i.item_name
                FROM items i
                JOIN basket_items bi ON i.item_id = bi.item_id
                GROUP BY i.item_id
                HAVING SUM(bi.quantity) >= ?;
                """,
                (int(min_item_frequency),)
            )
            allowed_items = {row["item_name"] for row in freq_rows}
            df = df[df["item_name"].isin(allowed_items)].copy()

        if limit is not None:
            df = df.head(int(limit))

        return df.reset_index(drop=True)