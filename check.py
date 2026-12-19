import matplotlib.pyplot as plt
from src.data_pipeline import DataLoader, DataCleaner
from src.database import DatabaseManager, BasketRepository
from src.analytics import BasketAnalytics
from src.algorithms import AlgorithmService
from src.visualiser import VisualisationService, ReportExporter

# 1. Load and clean the raw CSV
loader = DataLoader()
cleaner = DataCleaner(duplicate_mode="aggregate")
raw_df = loader.load_csv("data/Supermarket_dataset_PAI.csv")
clean_df, report = cleaner.clean(raw_df)
clean_df.to_csv("data/cleaned_baskets.csv", index=False)
print("Cleaning Report:", report)

# 2. Create the tables from schema.sql and populate the database
db = DatabaseManager("data/basket_analytics.db", "schema.sql")
db.initialise_database()

repo = BasketRepository(db)
load_stats = repo.load_cleaned_dataframe(clean_df)
print("Database Load Stats:", load_stats)

# 3. Now run analytics, algorithms, charts, and Excel export
analytics = BasketAnalytics(repo)
algo = AlgorithmService(repo)
vis = VisualisationService("outputs/charts")
exporter = ReportExporter("outputs/exports")

top_items = analytics.get_item_popularity(10)["most_popular"]
monthly = analytics.get_basket_activity("monthly")
basket_dist = analytics.get_basket_size_analysis()["distribution"]
top_members = analytics.get_most_active_members(10)
top_pairs = algo.get_top_item_pairs(10)

for fig, path in [
    vis.plot_top_items(top_items),
    vis.plot_monthly_trends(monthly),
    vis.plot_basket_size_distribution(basket_dist),
    vis.plot_top_members(top_members),
    vis.plot_top_item_pairs(top_pairs),
]:
    print("Saved chart:", path)
    plt.close(fig)

excel_path = exporter.export_summary_excel({
    "KPIs": analytics.get_summary_kpis(),
    "Top Items": top_items,
    "Top Members": top_members,
    "Monthly Trends": monthly,
    "Top Item Pairs": top_pairs,
})
print("Saved Excel report:", excel_path)