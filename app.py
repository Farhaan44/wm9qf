import os
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.algorithms import AlgorithmService
from src.analytics import BasketAnalytics
from src.data_pipeline import DataCleaner, DataLoader
from src.database import BasketRepository, DatabaseManager
from src.utils import ActivityLogger, ConfigLoader, InputValidator
from src.visualiser import ReportExporter, VisualisationService


class UserInterface:
    """Streamlit presentation layer wired to the modular OOP backend."""

    def __init__(self):
        self.config = ConfigLoader("config.json").load()
        self.logger = ActivityLogger(self.config["log_path"])
        self.db = DatabaseManager(self.config["db_path"], self.config["schema_path"])
        self.db.initialise_database()

        self.repo = BasketRepository(self.db)
        self.analytics = BasketAnalytics(self.repo)
        self.algo = AlgorithmService(self.repo)
        self.visualiser = VisualisationService(self.config["charts_dir"])
        self.exporter = ReportExporter(self.config["exports_dir"])

    def _has_data(self):
        summary = self.repo.get_overall_summary()
        return summary["total_baskets"] > 0

    def _get_item_names(self):
        rows = self.db.fetch_all("SELECT item_name FROM items ORDER BY item_name ASC;")
        return [row["item_name"] for row in rows]

    def run(self):
        st.set_page_config(
            page_title="Supermarket Basket Analytics",
            layout="wide",
        )

        st.sidebar.title("Basket Analytics System")
        st.sidebar.caption("WM9QF-15 | SQLite & Python")

        page = st.sidebar.radio(
            "Navigation",
            [
                "Overview & Charts",
                "Filter & Search",
                "Manage Records (CRUD)",
                "Item Graph & Algorithms",
                "SQL Query Explorer",
                "Data Pipeline & Logs",
            ],
        )

        # Show database status in the sidebar
        summary = self.repo.get_overall_summary()
        st.sidebar.divider()
        st.sidebar.caption(
            f"Database status: {summary['total_baskets']:,} baskets | "
            f"{summary['unique_items']:,} items | "
            f"{summary['unique_members']:,} members"
        )

        if page == "Overview & Charts":
            self.render_overview_page()
        elif page == "Filter & Search":
            self.render_filter_page()
        elif page == "Manage Records (CRUD)":
            self.render_crud_page()
        elif page == "Item Graph & Algorithms":
            self.render_algorithms_page()
        elif page == "SQL Query Explorer":
            self.render_sql_page()
        elif page == "Data Pipeline & Logs":
            self.render_pipeline_page()

    # PAGE 1: Overview, KPIs, Charts, and Full Report Export
    def render_overview_page(self):
        st.header("Supermarket Basket Overview")
        st.caption(
            "Behavioural summary based on Member_number, Date, and itemDescription "
            "(volume and co-occurrence metrics only; no pricing fields in source data)."
        )

        if not self._has_data():
            st.warning("The database is empty. Open 'Data Pipeline & Logs' to load the CSV.")
            return

        kpis = self.analytics.get_summary_kpis()
        size_analysis = self.analytics.get_basket_size_analysis()
        size_stats = size_analysis["stats"]

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Basket-Item Records", f"{kpis['total_records']:,}")
        col2.metric("Total Units Bought", f"{kpis['total_units']:,}")
        col3.metric("Unique Baskets", f"{kpis['total_baskets']:,}")
        col4.metric("Unique Members", f"{kpis['unique_members']:,}")
        col5.metric("Unique Items", f"{kpis['unique_items']:,}")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Mean Basket Size", f"{size_stats['mean_items']} items")
        c2.metric("Median Basket Size", f"{size_stats['median_items']} items")
        c3.metric("Largest Basket", f"{size_stats['max_items']} items")
        c4.metric("Avg Baskets / Member", f"{kpis['avg_baskets_per_member']}")

        st.divider()

        top_n = st.slider("Number of ranked items / members to display", 5, 20, 10)

        popularity = self.analytics.get_item_popularity(top_n=top_n)
        top_items = popularity["most_popular"]
        least_items = popularity["least_popular"]
        top_members = self.analytics.get_most_active_members(top_n=top_n)
        monthly = self.analytics.get_basket_activity("monthly")
        top_pairs = self.algo.get_top_item_pairs(top_k=top_n)

        tab_charts, tab_tables, tab_export = st.tabs(
            ["Visualisations", "Summary Tables", "Export Full Report"]
        )

        with tab_charts:
            left, right = st.columns(2)
            with left:
                fig, _ = self.visualiser.plot_top_items(top_items)
                st.pyplot(fig)
                plt.close(fig)

                fig, _ = self.visualiser.plot_basket_size_distribution(
                    size_analysis["distribution"]
                )
                st.pyplot(fig)
                plt.close(fig)

            with right:
                fig, _ = self.visualiser.plot_top_members(top_members)
                st.pyplot(fig)
                plt.close(fig)

                fig, _ = self.visualiser.plot_top_item_pairs(top_pairs)
                st.pyplot(fig)
                plt.close(fig)

            fig, _ = self.visualiser.plot_monthly_trends(monthly)
            st.pyplot(fig)
            plt.close(fig)
            st.caption(f"Charts saved automatically to '{self.config['charts_dir']}'.")

        with tab_tables:
            t1, t2 = st.columns(2)
            with t1:
                st.subheader(f"Top {top_n} Most Popular Items")
                st.dataframe(pd.DataFrame(top_items), hide_index=True)

                st.subheader(f"Top {top_n} Most Active Members")
                st.dataframe(pd.DataFrame(top_members), hide_index=True)

            with t2:
                st.subheader(f"Bottom {top_n} Least Popular Items")
                st.dataframe(pd.DataFrame(least_items), hide_index=True)

                st.subheader("Monthly Basket Activity")
                st.dataframe(pd.DataFrame(monthly), hide_index=True)

        with tab_export:
            st.write("Generate a multi-sheet Excel summary or CSV tables in outputs/exports/.")
            if st.button("Generate Excel Summary Report"):
                report_sheets = {
                    "KPIs": kpis,
                    "Basket Size Stats": size_stats,
                    "Top Items": top_items,
                    "Least Popular Items": least_items,
                    "Top Members": top_members,
                    "Monthly Trends": monthly,
                    "Top Item Pairs": top_pairs,
                }
                saved_path = self.exporter.export_summary_excel(report_sheets)
                self.logger.log_action(f"Exported summary report to {saved_path}")
                st.success(f"Report saved to {saved_path}")

                with open(saved_path, "rb") as f:
                    st.download_button(
                        label="Download Excel Report (.xlsx)",
                        data=f.read(),
                        file_name="basket_analytics_report.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )

    # PAGE 2: Multi-Criteria Filtering & CSV Export
    def render_filter_page(self):
        st.header("Filter & Search Basket Records")

        if not self._has_data():
            st.warning("Load the dataset first from 'Data Pipeline & Logs'.")
            return

        with st.form("filter_form"):
            r1c1, r1c2, r1c3, r1c4 = st.columns(4)
            member_input = r1c1.text_input("Member ID (optional)", placeholder="e.g. 1994")
            item_input = r1c2.text_input("Item contains (optional)", placeholder="e.g. milk")
            start_input = r1c3.text_input("Start date (YYYY-MM-DD)", placeholder="2015-01-01")
            end_input = r1c4.text_input("End date (YYYY-MM-DD)", placeholder="2015-12-31")

            r2c1, r2c2, r2c3, r2c4 = st.columns(4)
            year_choice = r2c1.selectbox("Year", ["All", 2014, 2015])
            month_choice = r2c2.selectbox("Month", ["All"] + list(range(1, 13)))
            min_size = r2c3.number_input("Min basket size", min_value=0, max_value=20, value=0)
            min_freq = r2c4.number_input(
                "Min item frequency (units)", min_value=0, max_value=3000, value=0, step=50
            )

            limit = st.number_input("Max rows to display", min_value=10, max_value=5000, value=250)
            submitted = st.form_submit_button("Apply Filters")

        if submitted:
            try:
                member_id = (
                    InputValidator.validate_positive_int(member_input, "Member ID")
                    if member_input.strip()
                    else None
                )
                item_name = item_input.strip() or None

                start_date = None
                end_date = None
                if start_input.strip() and end_input.strip():
                    start_date, end_date = InputValidator.validate_date_range(
                        start_input, end_input
                    )
                elif start_input.strip():
                    start_date = InputValidator.validate_iso_date(start_input, "Start date")
                elif end_input.strip():
                    end_date = InputValidator.validate_iso_date(end_input, "End date")

                filtered_df = self.analytics.filter_baskets(
                    member_id=member_id,
                    item_name=item_name,
                    start_date=start_date,
                    end_date=end_date,
                    year=None if year_choice == "All" else int(year_choice),
                    month=None if month_choice == "All" else int(month_choice),
                    min_basket_size=None if min_size == 0 else int(min_size),
                    min_item_frequency=None if min_freq == 0 else int(min_freq),
                    limit=int(limit),
                )

                self.logger.log_action(
                    f"Filtered records (member={member_id}, item={item_name}, "
                    f"year={year_choice}, month={month_choice}) -> {len(filtered_df)} rows"
                )
                st.session_state["last_filtered_df"] = filtered_df

            except ValueError as err:
                self.logger.log_warning(f"Filter validation error: {err}")
                st.error(str(err))

        if "last_filtered_df" in st.session_state:
            result_df = st.session_state["last_filtered_df"]
            st.subheader(f"Matching Records ({len(result_df)} rows shown)")
            st.dataframe(result_df, hide_index=True)

            if not result_df.empty:
                c1, c2 = st.columns([1, 3])
                if c1.button("Save Filtered Data to CSV"):
                    csv_path = self.exporter.export_to_csv(result_df, "filtered_baskets.csv")
                    self.logger.log_action(f"Exported filtered data to {csv_path}")
                    st.success(f"Saved to {csv_path}")

                c2.download_button(
                    label="Download Filtered CSV",
                    data=result_df.to_csv(index=False).encode("utf-8"),
                    file_name="filtered_baskets.csv",
                    mime="text/csv",
                )

    # PAGE 3: CRUD Operations (Create, Update, Delete)
    def render_crud_page(self):
        st.header("Manage Basket Records (CRUD)")

        tab_add, tab_update, tab_delete = st.tabs(
            ["Add Purchase", "Update Quantity / Rename Item", "Delete Record"]
        )

        # CREATE
        with tab_add:
            st.subheader("Add an Item to a Basket")
            with st.form("add_form"):
                c1, c2, c3, c4 = st.columns(4)
                member_str = c1.text_input("Member ID", placeholder="e.g. 1808")
                date_str = c2.text_input("Date (YYYY-MM-DD)", placeholder="e.g. 2015-07-21")
                item_str = c3.text_input("Item Description", placeholder="e.g. whole milk")
                qty = c4.number_input("Quantity", min_value=1, max_value=100, value=1)
                add_btn = st.form_submit_button("Add Record")

            if add_btn:
                try:
                    member_id = InputValidator.validate_positive_int(member_str, "Member ID")
                    clean_date = InputValidator.validate_iso_date(date_str, "Transaction date")
                    clean_item = InputValidator.validate_item_name(item_str)
                    tx_id = self.repo.add_basket_item(member_id, clean_date, clean_item, qty)
                    self.logger.log_action(
                        f"CRUD CREATE: added {qty}x '{clean_item}' to basket {tx_id}"
                    )
                    st.success(f"Record saved under basket '{tx_id}'.")
                except Exception as err:
                    self.logger.log_warning(f"CRUD CREATE failed: {err}")
                    st.error(f"Could not add record: {err}")

        # UPDATE
        with tab_update:
            st.subheader("Update Item Quantity in a Basket")
            with st.form("update_qty_form"):
                u1, u2, u3 = st.columns(3)
                tx_id = u1.text_input("Transaction ID", placeholder="e.g. 1994_2015-03-11")
                item_name = u2.text_input("Item Name", placeholder="e.g. whole milk")
                new_qty = u3.number_input("New Quantity", min_value=1, max_value=100, value=1)
                upd_btn = st.form_submit_button("Update Quantity")

            if upd_btn:
                try:
                    clean_item = InputValidator.validate_item_name(item_name)
                    updated = self.repo.update_item_quantity(tx_id, clean_item, new_qty)
                    if updated:
                        self.logger.log_action(
                            f"CRUD UPDATE: set '{clean_item}' in {tx_id} to qty={new_qty}"
                        )
                        st.success("Quantity updated.")
                    else:
                        st.warning("No matching basket/item record found.")
                except Exception as err:
                    self.logger.log_warning(f"CRUD UPDATE failed: {err}")
                    st.error(str(err))

            st.divider()
            st.subheader("Rename Item Across Catalogue (3NF Update)")
            existing_items = self._get_item_names()
            if existing_items:
                with st.form("rename_form"):
                    r1, r2 = st.columns(2)
                    old_item = r1.selectbox("Existing Item", existing_items)
                    new_item = r2.text_input("New Item Name")
                    ren_btn = st.form_submit_button("Rename Item")

                if ren_btn:
                    try:
                        clean_new = InputValidator.validate_item_name(new_item)
                        changed = self.repo.rename_item(old_item, clean_new)
                        if changed:
                            self.logger.log_action(
                                f"CRUD UPDATE: renamed item '{old_item}' -> '{clean_new}'"
                            )
                            st.success(f"Renamed '{old_item}' to '{clean_new}'.")
                        else:
                            st.warning("Item not found.")
                    except Exception as err:
                        self.logger.log_warning(f"CRUD RENAME failed: {err}")
                        st.error(f"Rename failed: {err}")

        # DELETE
        with tab_delete:
            st.subheader("Remove One Item from a Basket")
            with st.form("del_item_form"):
                d1, d2 = st.columns(2)
                del_tx = d1.text_input("Transaction ID", placeholder="e.g. 1994_2015-03-11")
                del_item = d2.text_input("Item Name", placeholder="e.g. whole milk")
                del_item_btn = st.form_submit_button("Delete Item from Basket")

            if del_item_btn:
                try:
                    clean_item = InputValidator.validate_item_name(del_item)
                    removed = self.repo.delete_basket_item(del_tx, clean_item)
                    if removed:
                        self.logger.log_action(
                            f"CRUD DELETE: removed '{clean_item}' from basket {del_tx}"
                        )
                        st.success("Item removed from basket.")
                    else:
                        st.warning("No matching basket item found.")
                except Exception as err:
                    st.error(str(err))

            st.divider()
            st.subheader("Delete Entire Basket (Cascade)")
            with st.form("del_tx_form"):
                del_whole_tx = st.text_input(
                    "Transaction ID to delete", placeholder="e.g. 9999_2015-12-31"
                )
                del_tx_btn = st.form_submit_button("Delete Entire Basket")

            if del_tx_btn:
                if not del_whole_tx.strip():
                    st.error("Enter a Transaction ID.")
                else:
                    removed = self.repo.delete_transaction(del_whole_tx)
                    if removed:
                        self.logger.log_action(f"CRUD DELETE: deleted basket {del_whole_tx}")
                        st.success(f"Deleted basket '{del_whole_tx}' and its item lines.")
                    else:
                        st.warning("Transaction ID not found.")

    # PAGE 4: Data Structures & Algorithms (Co-occurrence Graph + Min-Heap)
    def render_algorithms_page(self):
        st.header("Item Co-occurrence Graph & Priority Queue")
        st.caption(
            "Uses a custom adjacency-map graph (CoOccurrenceGraph) paired with a "
            "fixed-size min-heap (TopKPriorityQueue) and thresholded BFS traversal."
        )

        if not self._has_data():
            st.warning("Load the dataset first from 'Data Pipeline & Logs'.")
            return

        stats = self.algo.build_graph()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Graph Nodes (Items)", stats["num_nodes"])
        c2.metric("Graph Edges (Pairs)", f"{stats['num_edges']:,}")
        c3.metric("Graph Density", stats["graph_density"])
        c4.metric("Isolated Nodes", stats["isolated_nodes"])

        st.divider()
        item_names = self._get_item_names()

        tab_rec, tab_hubs, tab_bfs = st.tabs(
            ["Also-Bought Recommendations", "Hub Items & Top Pairs", "BFS Traversal"]
        )

        with tab_rec:
            default_idx = item_names.index("sausage") if "sausage" in item_names else 0
            c1, c2 = st.columns([2, 1])
            chosen_item = c1.selectbox("Select an item", item_names, index=default_idx)
            top_k = c2.slider("Top-K recommendations", 3, 15, 5)

            recs = self.algo.recommend_related_items(chosen_item, top_k=top_k)
            st.subheader(f"Customers who bought '{chosen_item}' also bought:")
            if recs:
                st.dataframe(pd.DataFrame(recs), hide_index=True)
            else:
                st.info("No co-occurring items found for this product.")

        with tab_hubs:
            k_hubs = st.slider("Top-K items / pairs", 5, 20, 10, key="hub_k")
            left, right = st.columns(2)
            with left:
                st.subheader("Most Connected Hub Items (Degree Centrality)")
                st.dataframe(pd.DataFrame(self.algo.get_hub_items(top_k=k_hubs)), hide_index=True)
            with right:
                st.subheader("Strongest Co-occurring Item Pairs")
                st.dataframe(
                    pd.DataFrame(self.algo.get_top_item_pairs(top_k=k_hubs)), hide_index=True
                )

        with tab_bfs:
            st.write(
                "Explore 1-hop (direct) and 2-hop (indirect) relationships using Breadth-First Search."
            )
            b1, b2, b3 = st.columns(3)
            bfs_item = b1.selectbox("Start node", item_names, key="bfs_item")
            max_depth = b2.selectbox("Max hop depth", [1, 2], index=1)
            min_weight = b3.slider("Minimum edge weight", 1, 150, 30)

            bfs_results = self.algo.explore_item_bfs(
                bfs_item, max_depth=max_depth, min_weight=min_weight, limit=25
            )
            if bfs_results:
                st.dataframe(pd.DataFrame(bfs_results), hide_index=True)
            else:
                st.info("No connected items meet that minimum edge weight. Try lowering the threshold.")

    # PAGE 5: SQL Query Explorer (Preset Showcase Queries + Safe SELECT Runner)
    def render_sql_page(self):
        st.header("SQL Query Explorer")
        st.caption("Run read-only SELECT queries directly against the normalised SQLite database.")

        presets = {
            "Top 10 Most Active Members (View)": (
                "SELECT * FROM vw_member_summary\n"
                "ORDER BY total_baskets DESC, total_purchases DESC\n"
                "LIMIT 10;"
            ),
            "Largest Baskets (View)": (
                "SELECT * FROM vw_basket_summary\n"
                "ORDER BY unique_items_in_basket DESC, total_units_in_basket DESC\n"
                "LIMIT 15;"
            ),
            "Items Bought Multiple Units in One Trip": (
                "SELECT t.transaction_id, t.member_id, t.transaction_date, i.item_name, bi.quantity\n"
                "FROM basket_items bi\n"
                "JOIN transactions t ON bi.transaction_id = t.transaction_id\n"
                "JOIN items i ON bi.item_id = i.item_id\n"
                "WHERE bi.quantity > 1\n"
                "ORDER BY bi.quantity DESC, t.transaction_date ASC\n"
                "LIMIT 20;"
            ),
            "Monthly Basket Volume": (
                "SELECT substr(transaction_date, 1, 7) AS year_month, COUNT(*) AS baskets\n"
                "FROM transactions\n"
                "GROUP BY year_month\n"
                "ORDER BY year_month ASC;"
            ),
            "Check SQLite Indexes": (
                "SELECT name, tbl_name, sql\n"
                "FROM sqlite_master\n"
                "WHERE type = 'index' AND sql IS NOT NULL;"
            ),
        }

        selected_preset = st.selectbox("Preset queries", list(presets.keys()))
        sql_text = st.text_area("SQL Query (SELECT / WITH only)", value=presets[selected_preset], height=140)

        if st.button("Run SQL Query"):
            cleaned_sql = sql_text.strip()
            lower_sql = cleaned_sql.lower()

            if not lower_sql.startswith(("select", "with")):
                st.error("Only read-only SELECT or WITH queries are permitted here.")
                return
            if ";" in cleaned_sql.rstrip(";"):
                st.error("Run one SQL statement at a time.")
                return

            try:
                rows = self.db.fetch_all(cleaned_sql)
                self.logger.log_action(f"Executed SQL explorer query -> {len(rows)} rows")
                st.write(f"Returned {len(rows)} row(s).")
                if rows:
                    st.dataframe(pd.DataFrame(rows), hide_index=True)
            except Exception as err:
                self.logger.log_warning(f"SQL explorer error: {err}")
                st.error(f"SQL Error: {err}")

    # PAGE 6: Data Loading, Cleaning Audit, Preview, and Activity Logs
    def render_pipeline_page(self):
        st.header("Data Pipeline, Cleaned Preview & Activity Log")

        st.subheader("Load or Refresh Supermarket CSV")
        col1, col2 = st.columns([2, 1])
        csv_path = col1.text_input("CSV path", value=self.config["raw_csv_path"])
        dup_mode = col2.selectbox(
            "Duplicate row policy",
            ["aggregate", "drop"],
            index=0 if self.config.get("duplicate_strategy") == "aggregate" else 1,
        )

        if st.button("Load, Clean & Rebuild Database"):
            try:
                loader = DataLoader()
                cleaner = DataCleaner(duplicate_mode=dup_mode)

                raw_df = loader.load_csv(csv_path)
                clean_df, clean_report = cleaner.clean(raw_df)

                os.makedirs(os.path.dirname(self.config["cleaned_csv_path"]), exist_ok=True)
                clean_df.to_csv(self.config["cleaned_csv_path"], index=False)

                load_stats = self.repo.load_cleaned_dataframe(clean_df, reset_first=True)
                self.logger.log_action(
                    f"Pipeline run ({dup_mode}): {clean_report['raw_rows']} raw -> "
                    f"{clean_report['clean_rows']} clean rows loaded into SQLite."
                )

                st.success("Dataset cleaned, saved to CSV, and loaded into SQLite.")
                st.session_state["last_clean_report"] = clean_report
                st.session_state["last_load_stats"] = load_stats

            except Exception as err:
                self.logger.log_error(f"Pipeline failed: {err}")
                st.error(f"Pipeline error: {err}")

        if "last_clean_report" in st.session_state:
            r1, r2 = st.columns(2)
            with r1:
                st.subheader("Cleaning Audit Summary")
                report_df = pd.DataFrame(
                    list(st.session_state["last_clean_report"].items()),
                    columns=["Metric", "Count"],
                )
                st.dataframe(report_df, hide_index=True)
            with r2:
                st.subheader("Database Load Summary")
                load_df = pd.DataFrame(
                    list(st.session_state["last_load_stats"].items()),
                    columns=["Table Metric", "Count"],
                )
                st.dataframe(load_df, hide_index=True)

        st.divider()
        st.subheader("Preview Cleaned Records in Database")
        preview_rows = self.repo.search_records(limit=50)
        if preview_rows:
            st.dataframe(pd.DataFrame(preview_rows), hide_index=True)
        else:
            st.info("No records loaded yet.")

        st.divider()
        st.subheader("Recent Activity Log")
        recent_logs = self.logger.read_recent_logs(max_lines=25)
        if recent_logs:
            st.code("\n".join(recent_logs), language="text")
        else:
            st.info("No activity logged yet.")


if __name__ == "__main__":
    app = UserInterface()
    app.run()