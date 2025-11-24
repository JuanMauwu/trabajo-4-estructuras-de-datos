import numpy as np

def is_point_in_polygon(x, y, polygon):
    """
    Algoritmo Ray-Casting para determinar si (x,y) está dentro del polígono.
    polygon: lista de [x, y]
    """
    n = len(polygon)
    inside = False
    p1x, p1y = polygon[0]
    for i in range(n + 1):
        p2x, p2y = polygon[i % n]
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y
    return inside

#QUADTREE
class Node:
    def __init__(self, x, y, w, h, depth=0):
        self.x, self.y, self.w, self.h, self.depth = x, y, w, h, depth
        self.points, self.children = [], []

    def contains(self, point):
        px, py = point['coords']
        return (self.x - self.w/2 <= px < self.x + self.w/2) and \
               (self.y - self.h/2 <= py < self.y + self.h/2)

class QuadTree:
    def __init__(self, boundary, capacity=4):
        self.root = Node(boundary['x'], boundary['y'], boundary['w'], boundary['h'])
        self.capacity = capacity

    def insert(self, point):
        self._insert_recursive(self.root, point)

    def _insert_recursive(self, node, point):
        if not node.contains(point): return False
        if len(node.points) < self.capacity and not node.children:
            node.points.append(point)
            return True
        if not node.children: self._subdivide(node)
        for child in node.children:
            if self._insert_recursive(child, point): return True
        return False

    def _subdivide(self, node):
        x, y, w, h, d = node.x, node.y, node.w, node.h, node.depth
        node.children = [
            Node(x - w/4, y + h/4, w/2, h/2, d + 1),
            Node(x + w/4, y + h/4, w/2, h/2, d + 1),
            Node(x - w/4, y - h/4, w/2, h/2, d + 1),
            Node(x + w/4, y - h/4, w/2, h/2, d + 1)
        ]
        for p in node.points:
            for child in node.children:
                if child.contains(p): child.points.append(p)
        node.points = []

    def get_all_rectangles(self):
        rects = []
        self._collect_rects(self.root, rects)
        return rects

    def _collect_rects(self, node, acc):
        min_x, min_y = node.x - node.w/2, node.y - node.h/2
        max_x, max_y = node.x + node.w/2, node.y + node.h/2
        acc.append({
            "bounds": [[min_y, min_x], [max_y, max_x]],
            "depth": node.depth,
            "is_leaf": not node.children
        })
        for child in node.children: self._collect_rects(child, acc)

    def query_range(self, boundary):
        found_points = []
        search_rect = {'min_x': boundary[0], 'min_y': boundary[1], 'max_x': boundary[2], 'max_y': boundary[3]}
        nodes_visited = self._query_recursive(self.root, search_rect, found_points)
        return found_points, nodes_visited

    def _query_recursive(self, node, rect, found):
        visited_count = 1
        node_min_x, node_max_x = node.x - node.w/2, node.x + node.w/2
        node_min_y, node_max_y = node.y - node.h/2, node.y + node.h/2
        
        if (node_max_x < rect['min_x'] or node_min_x > rect['max_x'] or
            node_max_y < rect['min_y'] or node_min_y > rect['max_y']):
            return visited_count

        if not node.children:
            for p in node.points:
                px, py = p['coords']
                if (rect['min_x'] <= px <= rect['max_x'] and rect['min_y'] <= py <= rect['max_y']):
                    found.append(p['id'])
            return visited_count

        for child in node.children:
            visited_count += self._query_recursive(child, rect, found)
        return visited_count

    def query_polygon(self, polygon_coords):
        lons = [c[0] for c in polygon_coords]
        lats = [c[1] for c in polygon_coords]
        bbox = [min(lons), min(lats), max(lons), max(lats)]
        
        candidates, visited = self.query_range(bbox)
        
        final_points = []
        for pid in candidates:
            pass 
        
        final_points = []
        nodes_visited = self._query_poly_recursive(self.root, bbox, polygon_coords, final_points)
        return final_points, nodes_visited

    def _query_poly_recursive(self, node, bbox, poly, found):
        visited_count = 1
        node_min_x, node_max_x = node.x - node.w/2, node.x + node.w/2
        node_min_y, node_max_y = node.y - node.h/2, node.y + node.h/2
        
        if (node_max_x < bbox[0] or node_min_x > bbox[2] or
            node_max_y < bbox[1] or node_min_y > bbox[3]):
            return visited_count

        if not node.children:
            for p in node.points:
                px, py = p['coords']
                if (bbox[0] <= px <= bbox[2] and bbox[1] <= py <= bbox[3]):
                    if is_point_in_polygon(px, py, poly):
                        found.append(p['id'])
            return visited_count

        for child in node.children:
            visited_count += self._query_poly_recursive(child, bbox, poly, found)
        return visited_count

    # metricas
    def calculate_stats(self):
        stats = {'nodes': 0, 'max_depth': 0, 'fill_sum': 0, 'leaf_count': 0}
        self._collect_stats(self.root, stats)
        avg_fill = (stats['fill_sum'] / stats['leaf_count']) / self.capacity if stats['leaf_count'] > 0 else 0
        return stats['nodes'], stats['max_depth'], avg_fill * 100

    def _collect_stats(self, node, stats):
        stats['nodes'] += 1
        stats['max_depth'] = max(stats['max_depth'], node.depth)
        if not node.children:
            stats['leaf_count'] += 1
            stats['fill_sum'] += len(node.points)
        for child in node.children:
            self._collect_stats(child, stats)


class KDNode:
    def __init__(self, points, axis, bounds, depth=0):
        self.axis, self.bounds, self.depth = axis, bounds, depth
        self.left, self.right, self.location = None, None, None
        self.points = points

class KDTree:
    def __init__(self, points, leaf_size=4):
        self.leaf_size = leaf_size
        if not points: self.root = None; return
        min_x = min(p['coords'][0] for p in points)
        min_y = min(p['coords'][1] for p in points)
        max_x = max(p['coords'][0] for p in points)
        max_y = max(p['coords'][1] for p in points)
        self.bounds = [min_x - 0.001, min_y - 0.001, max_x + 0.001, max_y + 0.001]
        self.root = self._build_tree(points, depth=0, bounds=self.bounds)

    def _build_tree(self, points, depth, bounds):
        if not points: return None
        axis = depth % 2 
        if len(points) <= self.leaf_size: return KDNode(points, axis, bounds, depth)

        points.sort(key=lambda p: p['coords'][axis])
        median_idx = len(points) // 2
        node = KDNode(None, axis, bounds, depth)
        node.location = points[median_idx]
        
        min_x, min_y, max_x, max_y = bounds
        mid_val = node.location['coords'][axis]
        
        if axis == 0:
            bounds_left = [min_x, min_y, mid_val, max_y]
            bounds_right = [mid_val, min_y, max_x, max_y]
        else:
            bounds_left = [min_x, min_y, max_x, mid_val]
            bounds_right = [min_x, mid_val, max_x, max_y]

        node.left = self._build_tree(points[:median_idx], depth + 1, bounds_left)
        node.right = self._build_tree(points[median_idx:], depth + 1, bounds_right)
        return node

    def get_all_rectangles(self):
        rects = []
        if self.root: self._collect_rects(self.root, rects)
        return rects

    def _collect_rects(self, node, acc):
        if node is None: return
        b = node.bounds
        acc.append({
            "bounds": [[b[1], b[0]], [b[3], b[2]]],
            "depth": node.depth,
            "is_leaf": (node.left is None and node.right is None)
        })
        self._collect_rects(node.left, acc)
        self._collect_rects(node.right, acc)

    def query_range(self, boundary):
        found_points = []
        nodes_visited = self._query_recursive(self.root, boundary, found_points)
        return found_points, nodes_visited

    def _query_recursive(self, node, rect, found):
        if node is None: return 0
        visited_count = 1
        min_x, min_y, max_x, max_y = rect
        
        if (node.bounds[2] < min_x or node.bounds[0] > max_x or
            node.bounds[3] < min_y or node.bounds[1] > max_y):
            return visited_count

        if node.left is None and node.right is None:
            if node.points:
                for p in node.points:
                    px, py = p['coords']
                    if min_x <= px <= max_x and min_y <= py <= max_y:
                        found.append(p['id'])
            return visited_count

        visited_count += self._query_recursive(node.left, rect, found)
        visited_count += self._query_recursive(node.right, rect, found)
        return visited_count
    
    def query_polygon(self, polygon_coords):
        lons = [c[0] for c in polygon_coords]
        lats = [c[1] for c in polygon_coords]
        bbox = [min(lons), min(lats), max(lons), max(lats)]
        final_points = []
        nodes_visited = self._query_poly_recursive(self.root, bbox, polygon_coords, final_points)
        return final_points, nodes_visited

    def _query_poly_recursive(self, node, bbox, poly, found):
        if node is None: return 0
        visited_count = 1
        
        if (node.bounds[2] < bbox[0] or node.bounds[0] > bbox[2] or
            node.bounds[3] < bbox[1] or node.bounds[1] > bbox[3]):
            return visited_count

        if node.left is None and node.right is None:
            if node.points:
                for p in node.points:
                    px, py = p['coords']
                    if (bbox[0] <= px <= bbox[2] and bbox[1] <= py <= bbox[3]):
                        if is_point_in_polygon(px, py, poly):
                            found.append(p['id'])
            return visited_count

        visited_count += self._query_poly_recursive(node.left, bbox, poly, found)
        visited_count += self._query_poly_recursive(node.right, bbox, poly, found)
        return visited_count

    def calculate_stats(self):
        stats = {'nodes': 0, 'max_depth': 0}
        self._collect_stats(self.root, stats)
        return stats['nodes'], stats['max_depth'], 100.0

    def _collect_stats(self, node, stats):
        if node is None: return
        stats['nodes'] += 1
        stats['max_depth'] = max(stats['max_depth'], node.depth)
        self._collect_stats(node.left, stats)
        self._collect_stats(node.right, stats)

class RNode:
    def __init__(self, is_leaf=False):
        self.is_leaf = is_leaf
        self.entries = [] 
        self.parent = None
        self.mbr = None

    def update_mbr(self):
        if not self.entries: return
        min_x = min(e[0][0] for e in self.entries)
        min_y = min(e[0][1] for e in self.entries)
        max_x = max(e[0][2] for e in self.entries)
        max_y = max(e[0][3] for e in self.entries)
        self.mbr = [min_x, min_y, max_x, max_y]

class RTree:
    def __init__(self, capacity=4):
        self.capacity = capacity
        self.root = RNode(is_leaf=True)
        self.root.mbr = [-180, -90, 180, 90]

    def insert(self, point):
        px, py = point['coords']
        point_mbr = [px, py, px, py]
        leaf = self._choose_leaf(self.root, point_mbr)
        leaf.entries.append([point_mbr, point])
        leaf.update_mbr()
        if len(leaf.entries) > self.capacity:
            self._split_node(leaf)
        else:
            self._adjust_tree(leaf)

    def _choose_leaf(self, node, rect):
        if node.is_leaf: return node
        best_child = None
        min_enlargement = float('inf')
        for i, entry in enumerate(node.entries):
            child_mbr, child_node = entry
            enlarged_area = self._calc_union_area(child_mbr, rect)
            current_area = self._calc_area(child_mbr)
            enlargement = enlarged_area - current_area
            if enlargement < min_enlargement:
                min_enlargement = enlargement
                best_child = child_node
        return self._choose_leaf(best_child, rect)

    def _split_node(self, node):
        node.entries.sort(key=lambda e: e[0][0])
        mid = len(node.entries) // 2
        split_entries = node.entries[mid:]
        node.entries = node.entries[:mid]
        node.update_mbr()
        
        new_node = RNode(is_leaf=node.is_leaf)
        new_node.entries = split_entries
        new_node.update_mbr()
        new_node.parent = node.parent
        
        if node == self.root:
            new_root = RNode(is_leaf=False)
            new_root.entries.append([node.mbr, node])
            new_root.entries.append([new_node.mbr, new_node])
            new_root.update_mbr()
            node.parent = new_root
            new_node.parent = new_root
            self.root = new_root
        else:
            parent = node.parent
            parent.entries.append([new_node.mbr, new_node])
            parent.update_mbr()
            if len(parent.entries) > self.capacity:
                self._split_node(parent)
            else:
                self._adjust_tree(parent)

    def _adjust_tree(self, node):
        if node is None: return
        node.update_mbr()
        if node.parent:
            for entry in node.parent.entries:
                if entry[1] == node:
                    entry[0] = node.mbr
                    break
            self._adjust_tree(node.parent)

    def _calc_area(self, rect):
        return (rect[2] - rect[0]) * (rect[3] - rect[1])

    def _calc_union_area(self, r1, r2):
        min_x, min_y = min(r1[0], r2[0]), min(r1[1], r2[1])
        max_x, max_y = max(r1[2], r2[2]), max(r1[3], r2[3])
        return (max_x - min_x) * (max_y - min_y)

    def get_all_rectangles(self):
        rects = []
        self._collect_rects(self.root, rects, depth=0)
        return rects

    def _collect_rects(self, node, acc, depth):
        if node.mbr:
             b = node.mbr
             acc.append({
                "bounds": [[b[1], b[0]], [b[3], b[2]]],
                "depth": depth,
                "is_leaf": node.is_leaf
            })
        if not node.is_leaf:
            for entry in node.entries:
                self._collect_rects(entry[1], acc, depth + 1)

    def query_range(self, boundary):
        found_points = []
        nodes_visited = self._query_recursive(self.root, boundary, found_points)
        return found_points, nodes_visited

    def _query_recursive(self, node, rect, found):
        visited_count = 1
        if (node.mbr[2] < rect[0] or node.mbr[0] > rect[2] or
            node.mbr[3] < rect[1] or node.mbr[1] > rect[3]):
            return visited_count
        if node.is_leaf:
            for entry in node.entries:
                point_coords = entry[1]['coords']
                if (rect[0] <= point_coords[0] <= rect[2] and rect[1] <= point_coords[1] <= rect[3]):
                    found.append(entry[1]['id'])
        else:
            for entry in node.entries:
                visited_count += self._query_recursive(entry[1], rect, found)
        return visited_count

    def query_polygon(self, polygon_coords):
        lons = [c[0] for c in polygon_coords]
        lats = [c[1] for c in polygon_coords]
        bbox = [min(lons), min(lats), max(lons), max(lats)]
        final_points = []
        nodes_visited = self._query_poly_recursive(self.root, bbox, polygon_coords, final_points)
        return final_points, nodes_visited

    def _query_poly_recursive(self, node, bbox, poly, found):
        visited_count = 1
        if (node.mbr[2] < bbox[0] or node.mbr[0] > bbox[2] or
            node.mbr[3] < bbox[1] or node.mbr[1] > bbox[3]):
            return visited_count
        if node.is_leaf:
            for entry in node.entries:
                point_coords = entry[1]['coords']
                if (bbox[0] <= point_coords[0] <= bbox[2] and bbox[1] <= point_coords[1] <= bbox[3]):
                    if is_point_in_polygon(point_coords[0], point_coords[1], poly):
                        found.append(entry[1]['id'])
        else:
            for entry in node.entries:
                visited_count += self._query_poly_recursive(entry[1], bbox, poly, found)
        return visited_count

    def calculate_stats(self):
        stats = {'nodes': 0, 'max_depth': 0, 'occupancy_sum': 0}
        self._collect_stats(self.root, stats, depth=0)
        avg_occupancy = 0
        if stats['nodes'] > 0:
            avg_occupancy = (stats['occupancy_sum'] / stats['nodes']) / self.capacity
        return stats['nodes'], stats['max_depth'], avg_occupancy * 100

    def _collect_stats(self, node, stats, depth):
        stats['nodes'] += 1
        stats['max_depth'] = max(stats['max_depth'], depth)
        stats['occupancy_sum'] += len(node.entries)
        if not node.is_leaf:
            for entry in node.entries:
                self._collect_stats(entry[1], stats, depth + 1)