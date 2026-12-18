from collections import deque
import heapq
from itertools import combinations


class TopKPriorityQueue:
    """
    Fixed-size Min-Heap Priority Queue (Option B).
    Keeps only the highest K items by priority in O(N log K) time and O(K) space.
    """

    def __init__(self, k):
        if int(k) <= 0:
            raise ValueError("k must be a positive integer.")
        self.k = int(k)
        self._heap = []

    def push(self, priority, item):
        """Insert (priority, item) and evict the smallest element if size exceeds k."""
        entry = (priority, item)
        if len(self._heap) < self.k:
            heapq.heappush(self._heap, entry)
        elif entry > self._heap[0]:
            # Replace the smallest element at the root of the min-heap
            heapq.heapreplace(self._heap, entry)

    def get_top_k(self):
        """Return stored (priority, item) pairs sorted from highest priority to lowest."""
        return sorted(self._heap, key=lambda x: x[0], reverse=True)


class CoOccurrenceGraph:
    """
    Undirected Weighted Item Co-occurrence Graph (Option A).
    - Nodes: unique standardised item names
    - Edge weight: number of baskets where both items were bought together
    """

    def __init__(self):
        self.adjacency = {}
        self.item_basket_counts = {}
        self.total_baskets = 0

    def add_node(self, item):
        """Register an item node (ensures single-item baskets stay degree-0 nodes)."""
        if item not in self.adjacency:
            self.adjacency[item] = {}
        if item not in self.item_basket_counts:
            self.item_basket_counts[item] = 0

    def add_edge(self, item_a, item_b, weight=1):
        """Add or increment an undirected weighted edge between two distinct items."""
        if item_a == item_b:
            return  # Prevent self-loops

        self.add_node(item_a)
        self.add_node(item_b)

        self.adjacency[item_a][item_b] = self.adjacency[item_a].get(item_b, 0) + weight
        self.adjacency[item_b][item_a] = self.adjacency[item_b].get(item_a, 0) + weight

    def build_from_baskets(self, baskets):
        """Populate the graph from a list of baskets (each basket is a list of items)."""
        self.adjacency = {}
        self.item_basket_counts = {}
        self.total_baskets = len(baskets)

        for basket in baskets:
            # Deduplicate per basket so repeated units never create self-loops
            unique_items = sorted(set(basket))

            for item in unique_items:
                self.add_node(item)
                self.item_basket_counts[item] += 1

            for item_a, item_b in combinations(unique_items, 2):
                self.add_edge(item_a, item_b, weight=1)

    def get_neighbors(self, item):
        """Return {neighbour_item: co_purchase_weight} for a given item."""
        return self.adjacency.get(item, {})

    def get_graph_stats(self):
        """Return structural metrics about the graph."""
        num_nodes = len(self.adjacency)
        # Every undirected edge appears twice in the adjacency map, so divide by 2
        num_edges = sum(len(neighbors) for neighbors in self.adjacency.values()) // 2
        isolated_nodes = sum(1 for neighbors in self.adjacency.values() if len(neighbors) == 0)

        max_possible_edges = num_nodes * (num_nodes - 1) // 2
        density = round(num_edges / max_possible_edges, 4) if max_possible_edges > 0 else 0.0

        return {
            "total_baskets_indexed": self.total_baskets,
            "num_nodes": num_nodes,
            "num_edges": num_edges,
            "isolated_nodes": isolated_nodes,
            "graph_density": density,
        }

    def bfs_traversal(self, start_item, max_depth=2, min_weight=1):
        """
        Breadth-First Search (BFS) from start_item up to max_depth hops.
        Only crosses edges with weight >= min_weight to focus on strong associations.
        """
        if start_item not in self.adjacency:
            return []

        visited = {start_item}
        queue = deque([(start_item, 0, None, 0)])  # (node, depth, via_item, edge_weight)
        discovered = []

        while queue:
            current_node, depth, via_item, edge_weight = queue.popleft()

            if depth > 0:
                discovered.append({
                    "item_name": current_node,
                    "hop_distance": depth,
                    "connected_via": via_item,
                    "link_weight": edge_weight,
                })

            if depth >= max_depth:
                continue

            # Visit strongest neighbours first for cleaner traversal order
            neighbors = sorted(
                self.adjacency[current_node].items(),
                key=lambda x: x[1],
                reverse=True
            )
            for neighbor, weight in neighbors:
                if weight >= min_weight and neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, depth + 1, current_node, weight))

        return discovered


class AlgorithmService:
    """
    Service layer connecting BasketRepository with CoOccurrenceGraph and TopKPriorityQueue.
    """

    def __init__(self, repository):
        self.repo = repository
        self.graph = CoOccurrenceGraph()
        self._is_built = False

    def build_graph(self):
        """Fetch latest clean baskets from SQLite and rebuild the co-occurrence graph."""
        baskets = self.repo.get_all_baskets_as_lists()
        self.graph.build_from_baskets(baskets)
        self._is_built = True
        return self.graph.get_graph_stats()

    def _ensure_built(self):
        """Automatically build the graph on first use if not built yet."""
        if not self._is_built:
            self.build_graph()

    def recommend_related_items(self, target_item, top_k=5):
        """
        'Customers who bought this also bought...' powered by Graph + Min-Heap.
        """
        self._ensure_built()
        clean_target = target_item.strip().lower()

        if clean_target not in self.graph.adjacency:
            return []

        neighbors = self.graph.get_neighbors(clean_target)
        target_count = self.graph.item_basket_counts.get(clean_target, 0)

        # Use our Priority Queue (Min-Heap) to extract Top-K neighbours efficiently
        pq = TopKPriorityQueue(top_k)
        for neighbor_item, weight in neighbors.items():
            pq.push(weight, neighbor_item)

        recommendations = []
        for weight, item_name in pq.get_top_k():
            confidence_pct = round((weight / target_count) * 100, 2) if target_count > 0 else 0.0
            recommendations.append({
                "recommended_item": item_name,
                "co_purchase_weight": weight,
                "confidence_pct": confidence_pct,
            })

        return recommendations

    def get_hub_items(self, top_k=10):
        """
        Find the most connected 'gateway' items using Degree Centrality + Min-Heap.
        """
        self._ensure_built()
        pq = TopKPriorityQueue(top_k)

        for item_name, neighbors in self.graph.adjacency.items():
            degree = len(neighbors)
            weighted_degree = sum(neighbors.values())
            # Rank by total weighted connections, breaking ties by distinct connections
            pq.push((weighted_degree, degree), item_name)

        hubs = []
        total_other_nodes = max(len(self.graph.adjacency) - 1, 1)

        for (weighted_degree, degree), item_name in pq.get_top_k():
            hubs.append({
                "item_name": item_name,
                "connected_items_count": degree,
                "total_co_occurrences": weighted_degree,
                "degree_centrality": round(degree / total_other_nodes, 3),
            })

        return hubs

    def get_top_item_pairs(self, top_k=10):
        """
        Extract the K strongest co-purchased pairs across the entire graph using Min-Heap.
        """
        self._ensure_built()
        pq = TopKPriorityQueue(top_k)

        for item_a, neighbors in self.graph.adjacency.items():
            for item_b, weight in neighbors.items():
                # Check item_a < item_b so each undirected edge is visited only once
                if item_a < item_b:
                    pq.push(weight, (item_a, item_b))

        top_pairs = []
        for weight, (item_a, item_b) in pq.get_top_k():
            support_pct = (
                round((weight / self.graph.total_baskets) * 100, 2)
                if self.graph.total_baskets > 0
                else 0.0
            )
            top_pairs.append({
                "item_a": item_a,
                "item_b": item_b,
                "pair_label": f"{item_a} + {item_b}",
                "edge_weight": weight,
                "support_pct": support_pct,
            })

        return top_pairs

    def explore_item_bfs(self, target_item, max_depth=2, min_weight=20, limit=15):
        """
        Run BFS traversal from target_item to uncover 1-hop (direct) and 2-hop (indirect) links.
        """
        self._ensure_built()
        clean_target = target_item.strip().lower()
        results = self.graph.bfs_traversal(
            start_item=clean_target,
            max_depth=max_depth,
            min_weight=min_weight,
        )
        return results[:int(limit)]