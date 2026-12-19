import os
import matplotlib.pyplot as plt
import pandas as pd


class VisualisationService:
    """Generates and saves clear analytical charts for the UI and report."""

    def __init__(self, charts_dir="outputs/charts"):
        self.charts_dir = charts_dir
        os.makedirs(self.charts_dir, exist_ok=True)

    def _save_figure(self, fig, save_filename):
        """Save a Matplotlib figure as a high-resolution PNG if a filename is given."""
        if not save_filename:
            return None

        full_path = os.path.join(self.charts_dir, save_filename)
        fig.savefig(full_path, dpi=300, bbox_inches="tight")
        return full_path

    # CHART 1: Most Frequently Purchased Items (Horizontal Bar Chart)
    def plot_top_items(self, items_data, title="Top Most Frequently Purchased Items", save_filename="top_items.png"):
        """Plot horizontal bar chart of top items by total units purchased."""
        if not items_data:
            raise ValueError("No item data available to plot.")

        labels = [row["item_name"].title() for row in items_data]
        values = [row["total_units"] for row in items_data]

        fig, ax = plt.subplots(figsize=(9, 5))
        bars = ax.barh(labels, values, color="#2E86AB")
        ax.invert_yaxis()  # Place the #1 item at the top

        ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Total Units Purchased")
        ax.set_ylabel("Item")
        ax.grid(axis="x", linestyle="--", alpha=0.5)

        # Print exact count next to each bar
        for bar, val in zip(bars, values):
            ax.text(
                val + (max(values) * 0.01),
                bar.get_y() + bar.get_height() / 2,
                f"{val:,}",
                va="center",
                fontsize=9,
            )

        ax.set_xlim(0, max(values) * 1.15)
        fig.tight_layout()
        saved_path = self._save_figure(fig, save_filename)
        return fig, saved_path

    # CHART 2: Monthly Basket Activity Over Time (Line Chart)
    def plot_monthly_trends(self, monthly_data, save_filename="monthly_trends.png"):
        """Plot line chart of monthly shopping baskets across 2014–2015."""
        if not monthly_data:
            raise ValueError("No monthly trend data available to plot.")

        months = [row["year_month"] for row in monthly_data]
        baskets = [row["total_baskets"] for row in monthly_data]

        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.plot(months, baskets, marker="o", linewidth=2, color="#1B998B")
        ax.fill_between(months, baskets, alpha=0.12, color="#1B998B")

        ax.set_title("Monthly Basket Activity Over Time", fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Month (YYYY-MM)")
        ax.set_ylabel("Number of Baskets")
        ax.grid(True, linestyle="--", alpha=0.5)
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")

        fig.tight_layout()
        saved_path = self._save_figure(fig, save_filename)
        return fig, saved_path

    # CHART 3: Basket Size Distribution (Frequency Histogram / Bar Chart)
    def plot_basket_size_distribution(self, distribution_data, save_filename="basket_size_distribution.png"):
        """Plot how many baskets contain 1 item, 2 items, 3 items, etc."""
        if not distribution_data:
            raise ValueError("No basket size data available to plot.")

        sizes = [row["basket_size"] for row in distribution_data]
        counts = [row["basket_count"] for row in distribution_data]

        fig, ax = plt.subplots(figsize=(9, 4.5))
        bars = ax.bar(sizes, counts, color="#F4A261", edgecolor="#333333", linewidth=0.6)

        ax.set_title("Distribution of Basket Sizes (Unique Items per Basket)", fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Unique Items in Basket")
        ax.set_ylabel("Number of Baskets")
        ax.set_xticks(sizes)
        ax.grid(axis="y", linestyle="--", alpha=0.5)

        for bar, count in zip(bars, counts):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                count + (max(counts) * 0.015),
                f"{count:,}",
                ha="center",
                va="bottom",
                fontsize=8,
            )

        ax.set_ylim(0, max(counts) * 1.15)
        fig.tight_layout()
        saved_path = self._save_figure(fig, save_filename)
        return fig, saved_path

    # CHART 4: Most Active Members (Horizontal Bar Chart)
    def plot_top_members(self, members_data, save_filename="top_members.png"):
        """Plot horizontal bar chart of most active members by total baskets."""
        if not members_data:
            raise ValueError("No member data available to plot.")

        # Prefix with 'Member ' so Matplotlib treats IDs as text labels, not numbers
        labels = [f"Member {row['member_id']}" for row in members_data]
        baskets = [row["total_baskets"] for row in members_data]

        fig, ax = plt.subplots(figsize=(9, 5))
        bars = ax.barh(labels, baskets, color="#6A4C93")
        ax.invert_yaxis()

        ax.set_title("Top Most Active Supermarket Members", fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Total Baskets (Shopping Trips)")
        ax.set_ylabel("Member")
        ax.grid(axis="x", linestyle="--", alpha=0.5)

        for bar, val in zip(bars, baskets):
            ax.text(
                val + (max(baskets) * 0.015),
                bar.get_y() + bar.get_height() / 2,
                f"{val} trips",
                va="center",
                fontsize=9,
            )

        ax.set_xlim(0, max(baskets) * 1.18)
        fig.tight_layout()
        saved_path = self._save_figure(fig, save_filename)
        return fig, saved_path

    # CHART 5: Strongest Co-occurring Item Pairs (DSA Graph Output)
    def plot_top_item_pairs(self, pairs_data, save_filename="top_item_pairs.png"):
        """Plot strongest item pairs discovered by the Co-occurrence Graph."""
        if not pairs_data:
            raise ValueError("No item pair data available to plot.")

        labels = [row["pair_label"].title() for row in pairs_data]
        # Works with either AlgorithmService ('edge_weight') or BasketAnalytics ('co_purchase_count')
        weights = [row.get("edge_weight", row.get("co_purchase_count", 0)) for row in pairs_data]

        fig, ax = plt.subplots(figsize=(9.5, 5))
        bars = ax.barh(labels, weights, color="#E76F51")
        ax.invert_yaxis()

        ax.set_title("Top Co-Purchased Item Pairs (Co-occurrence Graph)", fontsize=13, fontweight="bold", pad=12)
        ax.set_xlabel("Number of Baskets Containing Both Items")
        ax.set_ylabel("Item Pair")
        ax.grid(axis="x", linestyle="--", alpha=0.5)

        for bar, val in zip(bars, weights):
            ax.text(
                val + (max(weights) * 0.015),
                bar.get_y() + bar.get_height() / 2,
                f"{val:,}",
                va="center",
                fontsize=9,
            )

        ax.set_xlim(0, max(weights) * 1.15)
        fig.tight_layout()
        saved_path = self._save_figure(fig, save_filename)
        return fig, saved_path


class ReportExporter:
    """Exports filtered datasets and analytical summary reports to CSV or Excel."""

    def __init__(self, exports_dir="outputs/exports"):
        self.exports_dir = exports_dir
        os.makedirs(self.exports_dir, exist_ok=True)

    def _to_dataframe(self, data):
        """Convert a list of dicts, single dict, or DataFrame into a DataFrame."""
        if isinstance(data, pd.DataFrame):
            return data
        if isinstance(data, dict):
            return pd.DataFrame([data])
        return pd.DataFrame(data)

    def export_to_csv(self, data, filename="exported_data.csv"):
        """Export filtered basket records or a summary table to CSV."""
        df = self._to_dataframe(data)
        if not filename.endswith(".csv"):
            filename += ".csv"

        full_path = os.path.join(self.exports_dir, filename)
        df.to_csv(full_path, index=False)
        return full_path

    def export_summary_excel(self, sheets_dict, filename="basket_analytics_report.xlsx"):
        """
        Export multiple analytical tables into one formatted multi-sheet Excel file.
        sheets_dict example: {"KPIs": kpi_dict, "Top Items": top_items_list, ...}
        """
        if not filename.endswith(".xlsx"):
            filename += ".xlsx"

        full_path = os.path.join(self.exports_dir, filename)

        with pd.ExcelWriter(full_path, engine="openpyxl") as writer:
            for sheet_name, data in sheets_dict.items():
                df = self._to_dataframe(data)
                # Excel enforces a strict 31-character limit on sheet tab names
                safe_sheet = str(sheet_name)[:31]
                df.to_excel(writer, sheet_name=safe_sheet, index=False)

        return full_path