class_name KNavigation
extends RefCounted
## Road graph (all road classes incl. footpaths / tracks) with A* routing over real OSM ways.

const CELL := 16.0

var astar: AStar3D = AStar3D.new()
var nodes: Array = []          # Vector2 world x,z
var _grid: Dictionary = {}     # Vector2i cell -> PackedInt32Array node ids
var edge_count: int = 0

func build(map_data: KMapData) -> void:
	astar.clear()
	nodes.clear()
	_grid.clear()
	edge_count = 0
	var key_to_id: Dictionary = {}
	for rd in map_data.roads:
		var cls := int(rd["cls"])
		var pts: PackedVector2Array = rd["pts"]
		if pts.size() < 2:
			continue
		var ids: Array = []
		for p in pts:
			var k := Vector2i(int(round(p.x / 2.0)), int(round(p.y / 2.0)))
			var id := -1
			if key_to_id.has(k):
				id = int(key_to_id[k])
			else:
				id = nodes.size()
				key_to_id[k] = id
				nodes.append(p)
				astar.add_point(id, Vector3(p.x, 0.0, p.y))
				var ck := Vector2i(int(floor(p.x / CELL)), int(floor(p.y / CELL)))
				if not _grid.has(ck):
					_grid[ck] = PackedInt32Array()
				var arr: PackedInt32Array = _grid[ck]
				arr.append(id)
				_grid[ck] = arr
			ids.append(id)
		for i in range(ids.size() - 1):
			var a: int = ids[i]
			var b: int = ids[i + 1]
			if a == b:
				continue
			if not astar.are_points_connected(a, b):
				astar.connect_points(a, b, true)
				edge_count += 1
	# join near-touching junctions (< 4 m) so footpaths / service lanes connect to streets
	for id in range(nodes.size()):
		var p: Vector2 = nodes[id]
		var ck := Vector2i(int(floor(p.x / CELL)), int(floor(p.y / CELL)))
		for dx in range(-1, 2):
			for dz in range(-1, 2):
				var c2 := Vector2i(ck.x + dx, ck.y + dz)
				if not _grid.has(c2):
					continue
				var arr2: PackedInt32Array = _grid[c2]
				for oid in arr2:
					if oid > id and nodes[oid].distance_squared_to(p) < 16.0:
						if not astar.are_points_connected(id, oid):
							astar.connect_points(id, oid, true)
							edge_count += 1

func nearest_node(pos: Vector2, max_radius: float = 240.0) -> int:
	var r_cells := int(ceil(max_radius / CELL))
	var c0 := Vector2i(int(floor(pos.x / CELL)), int(floor(pos.y / CELL)))
	var best := -1
	var best_d := max_radius * max_radius
	for dx in range(-r_cells, r_cells + 1):
		for dz in range(-r_cells, r_cells + 1):
			var ck := Vector2i(c0.x + dx, c0.y + dz)
			if not _grid.has(ck):
				continue
			var arr: PackedInt32Array = _grid[ck]
			for id in arr:
				var d2: float = nodes[id].distance_squared_to(pos)
				if d2 < best_d:
					best_d = d2
					best = id
	return best

## Returns a world-space route (PackedVector2Array). Empty if no road connection is found.
func find_path(from: Vector2, to: Vector2, snap_max: float = 320.0) -> PackedVector2Array:
	var out := PackedVector2Array()
	var a := nearest_node(from, snap_max)
	var b := nearest_node(to, snap_max)
	if a < 0 or b < 0:
		return out
	if a == b:
		out.append(nodes[a])
		return out
	var ids = astar.get_id_path(a, b)
	if ids == null or ids.size() < 2:
		return out
	for id in ids:
		out.append(nodes[int(id)])
	return out

static func path_length(pts: PackedVector2Array) -> float:
	var total := 0.0
	for i in range(pts.size() - 1):
		total += pts[i].distance_to(pts[i + 1])
	return total
