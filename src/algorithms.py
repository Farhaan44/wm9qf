from database import DatabaseManager, BasketRepository
from analytics import BasketAnalytics

db = DatabaseManager("data/basket_analytics.db", "schema.sql")
repo = BasketRepository(db)
analytics = BasketAnalytics(repo)

print("1. KPIs:", analytics.get_summary_kpis())
print("2. Basket Size Stats:", analytics.get_basket_size_analysis()["stats"])
print("3. Top 5 Item Pairs:", analytics.get_common_item_combinations(top_n=5))
print("4. Customers who bought 'sausage' also bought:", analytics.get_also_bought("sausage", top_n=5))

# Test 4 filter criteria combined: year + month + min basket size + item frequency
filtered_df = analytics.filter_baskets(
    year=2015,
    month=7,
    min_basket_size=4,
    min_item_frequency=500,
    limit=10
)
print("5. Filtered rows (July 2015, basket size >= 4, popular items):")
print(filtered_df)