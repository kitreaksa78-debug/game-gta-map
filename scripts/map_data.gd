class_name KMapData
extends RefCounted
## Reads the real Kampong Som / Sihanoukville map (KSMAP001): DEM heights, OSM roads,
## buildings, water polygons, beaches and landcover. World units: metres, x east, z south.

const MAGIC := "KSMAP001"
const BLD_CELL := 48.0

var lat0: float = 10.625
var lon0: float = 103.54
var min_x: float = -15317.6
var max_x: float = 15317.6
var min_z: float = -14927.5
var max_z: float = 14927.5
var grid_n: int = 193
var heights: PackedFloat32Array = PackedFloat32Array()

var roads: Array = []       # {name, cls, lanes, flags, pts: PackedVector2Array}
var buildings: Array = []   # {name, kind, style, roof, floors, height, cx, cz, pts, min_x..max_z}
var waters: Array = []      # {kind, pts, min_x..max_z}
var beaches: Array = []     # {pts}
var landcover: Array = []   # {kind, pts}

var _bld_grid: Dictionary = {}

static func road_width(cls: int) -> float:
	match cls:
		0: return 16.5
		1: return 12.0
		2: return 7.6
		3: return 5.2
		4: return 4.2
		5: return 1.9
		_: return 3.0

func load_file(path: String) -> bool:
	if not FileAccess.file_exists(path):
		push_error("Map file not found: " + path)
		return false
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("Cannot open map: " + path)
		return false
	var data := f.get_buffer(f.get_length())
	f.close()
	return load_bytes(data)

func load_bytes(data: PackedByteArray) -> bool:
	roads.clear()
	buildings.clear()
	waters.clear()
	beaches.clear()
	landcover.clear()
	_bld_grid.clear()
	var sp := StreamPeerBuffer.new()
	sp.big_endian = false
	sp.data_array = data
	sp.seek(0)
	var magic := sp.get_utf8_string(8)
	if magic != MAGIC:
		push_error("Bad map magic: " + magic)
		return false
	var version := sp.get_u32()
	if version != 1:
		push_error("Bad map version: %d" % version)
		return false
	lat0 = sp.get_double()
	lon0 = sp.get_double()
	min_x = sp.get_float()
	max_x = sp.get_float()
	min_z = sp.get_float()
	max_z = sp.get_float()
	grid_n = int(sp.get_u32())
	var hn := grid_n * grid_n
	heights.resize(hn)
	for i in range(hn):
		heights[i] = sp.get_float()
	var names_len := int(sp.get_u32())
	var names_res: Array = sp.get_data(names_len)
	if int(names_res[0]) != OK:
		return false
	var names_buf: PackedByteArray = names_res[1]

	# ---------------- roads
	var nr := int(sp.get_u32())
	var nrp := int(sp.get_u32())
	var r_heads: Array = []
	r_heads.resize(nr)
	for i in range(nr):
		var name_off := sp.get_32()
		var cls := sp.get_u8()
		var lanes := sp.get_u8()
		var flags := sp.get_u8()
		sp.get_u8()
		var first := sp.get_u32()
		var cnt := sp.get_u32()
		r_heads[i] = [name_off, cls, lanes, flags, first, cnt]
	var rpts := PackedVector2Array()
	rpts.resize(nrp)
	for i in range(nrp):
		var x := sp.get_float()
		var z := sp.get_float()
		rpts[i] = Vector2(x, z)
	for i in range(nr):
		var h: Array = r_heads[i]
		var first: int = h[4]
		var cnt: int = h[5]
		if cnt < 2 or first < 0 or first + cnt > nrp:
			continue
		roads.append({
			"name": _name(names_buf, h[0]),
			"cls": int(h[1]),
			"lanes": int(h[2]),
			"flags": int(h[3]),
			"pts": rpts.slice(first, first + cnt),
		})

	# ---------------- buildings
	var nb := int(sp.get_u32())
	var nbp := int(sp.get_u32())
	var b_heads: Array = []
	b_heads.resize(nb)
	for i in range(nb):
		var name_off := sp.get_32()
		var kind := sp.get_u8()
		var style := sp.get_u8()
		var roof := sp.get_u8()
		sp.get_u8()
		var floors := sp.get_u16()
		sp.get_u16()
		var height := sp.get_float()
		var cx := sp.get_float()
		var cz := sp.get_float()
		var first := sp.get_u32()
		var cnt := sp.get_u32()
		b_heads[i] = [name_off, kind, style, roof, floors, height, cx, cz, first, cnt]
	var bpts := PackedVector2Array()
	bpts.resize(nbp)
	for i in range(nbp):
		var x := sp.get_float()
		var z := sp.get_float()
		bpts[i] = Vector2(x, z)
	for i in range(nb):
		var h: Array = b_heads[i]
		var first: int = h[8]
		var cnt: int = h[9]
		if cnt < 3 or first < 0 or first + cnt > nbp:
			continue
		var pts := bpts.slice(first, first + cnt)
		var bmin_x := 1e9
		var bmin_z := 1e9
		var bmax_x := -1e9
		var bmax_z := -1e9
		for p in pts:
			bmin_x = minf(bmin_x, p.x)
			bmin_z = minf(bmin_z, p.y)
			bmax_x = maxf(bmax_x, p.x)
			bmax_z = maxf(bmax_z, p.y)
		var entry := {
			"name": _name(names_buf, h[0]), "kind": int(h[1]), "style": int(h[2]), "roof": int(h[3]),
			"floors": int(h[4]), "height": float(h[5]), "cx": float(h[6]), "cz": float(h[7]), "pts": pts,
			"bmin_x": bmin_x, "bmin_z": bmin_z, "bmax_x": bmax_x, "bmax_z": bmax_z,
		}
		var bi := buildings.size()
		buildings.append(entry)
		var gx0 := int(floor(bmin_x / BLD_CELL))
		var gx1 := int(floor(bmax_x / BLD_CELL))
		var gz0 := int(floor(bmin_z / BLD_CELL))
		var gz1 := int(floor(bmax_z / BLD_CELL))
		for gx in range(gx0, gx1 + 1):
			for gz in range(gz0, gz1 + 1):
				var key := Vector2i(gx, gz)
				if not _bld_grid.has(key):
					_bld_grid[key] = PackedInt32Array()
				var arr: PackedInt32Array = _bld_grid[key]
				arr.append(bi)
				_bld_grid[key] = arr

	# ---------------- inland waters
	var nw := int(sp.get_u32())
	var nwp := int(sp.get_u32())
	var w_heads: Array = []
	w_heads.resize(nw)
	for i in range(nw):
		var kind := sp.get_u8()
		sp.get_u8()
		sp.get_u8()
		sp.get_u8()
		var first := sp.get_u32()
		var cnt := sp.get_u32()
		w_heads[i] = [kind, first, cnt]
	var wpts := PackedVector2Array()
	wpts.resize(nwp)
	for i in range(nwp):
		var x := sp.get_float()
		var z := sp.get_float()
		wpts[i] = Vector2(x, z)
	for i in range(nw):
		var h: Array = w_heads[i]
		var first: int = h[1]
		var cnt: int = h[2]
		if cnt < 3 or first < 0 or first + cnt > nwp:
			continue
		var pts := wpts.slice(first, first + cnt)
		var wmin_x := 1e9
		var wmin_z := 1e9
		var wmax_x := -1e9
		var wmax_z := -1e9
		for p in pts:
			wmin_x = minf(wmin_x, p.x)
			wmin_z = minf(wmin_z, p.y)
			wmax_x = maxf(wmax_x, p.x)
			wmax_z = maxf(wmax_z, p.y)
		waters.append({"kind": int(h[0]), "pts": pts, "min_x": wmin_x, "min_z": wmin_z, "max_x": wmax_x, "max_z": wmax_z})

	# ---------------- beaches
	var nbc := int(sp.get_u32())
	var nbcp := int(sp.get_u32())
	var bc_heads: Array = []
	bc_heads.resize(nbc)
	for i in range(nbc):
		var first := sp.get_u32()
		var cnt := sp.get_u32()
		bc_heads[i] = [first, cnt]
	var bcpts := PackedVector2Array()
	bcpts.resize(nbcp)
	for i in range(nbcp):
		var x := sp.get_float()
		var z := sp.get_float()
		bcpts[i] = Vector2(x, z)
	for i in range(nbc):
		var h: Array = bc_heads[i]
		var first: int = h[0]
		var cnt: int = h[1]
		if cnt < 3 or first < 0 or first + cnt > nbcp:
			continue
		beaches.append({"pts": bcpts.slice(first, first + cnt)})

	# ---------------- landcover
	var nlc := int(sp.get_u32())
	var nlcp := int(sp.get_u32())
	var lc_heads: Array = []
	lc_heads.resize(nlc)
	for i in range(nlc):
		var kind := sp.get_u8()
		sp.get_u8()
		sp.get_u8()
		sp.get_u8()
		var first := sp.get_u32()
		var cnt := sp.get_u32()
		lc_heads[i] = [kind, first, cnt]
	var lcpts := PackedVector2Array()
	lcpts.resize(nlcp)
	for i in range(nlcp):
		var x := sp.get_float()
		var z := sp.get_float()
		lcpts[i] = Vector2(x, z)
	for i in range(nlc):
		var h: Array = lc_heads[i]
		var first: int = h[1]
		var cnt: int = h[2]
		if cnt < 3 or first < 0 or first + cnt > nlcp:
			continue
		landcover.append({"kind": int(h[0]), "pts": lcpts.slice(first, first + cnt)})

	return true

func _name(names_buf: PackedByteArray, off: int) -> String:
	if off < 0 or off >= names_buf.size():
		return ""
	var end := off
	var n := names_buf.size()
	while end < n and names_buf[end] != 0:
		end += 1
	return names_buf.slice(off, end).get_string_from_utf8()

# ------------------------------------------------------------------ coordinates
func world_from_lat_lon(lat: float, lon: float) -> Vector2:
	var m_per_deg_lat := 110574.0
	var m_per_deg_lon := 111320.0 * cos(deg_to_rad(lat0))
	return Vector2((lon - lon0) * m_per_deg_lon, (lat0 - lat) * m_per_deg_lat)

func lat_lon_from_world(x: float, z: float) -> Vector2:
	var m_per_deg_lat := 110574.0
	var m_per_deg_lon := 111320.0 * cos(deg_to_rad(lat0))
	return Vector2(lat0 - z / m_per_deg_lat, lon0 + x / m_per_deg_lon)

func height_at(x: float, z: float) -> float:
	var fx := (x - min_x) / (max_x - min_x) * float(grid_n - 1)
	var fz := (z - min_z) / (max_z - min_z) * float(grid_n - 1)
	fx = clampf(fx, 0.0, float(grid_n) - 1.001)
	fz = clampf(fz, 0.0, float(grid_n) - 1.001)
	var i := int(fx)
	var j := int(fz)
	var tx := fx - float(i)
	var tz := fz - float(j)
	var i00 := j * grid_n + i
	var h00 := heights[i00]
	var h10 := heights[i00 + 1]
	var h01 := heights[i00 + grid_n]
	var h11 := heights[i00 + grid_n + 1]
	return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - tz) + (h01 * (1.0 - tx) + h11 * tx) * tz

func ground_y(x: float, z: float) -> float:
	return maxf(0.62, height_at(x, z))

func clamp_to_bounds(x: float, z: float) -> Vector2:
	return Vector2(clampf(x, min_x + 25.0, max_x - 25.0), clampf(z, min_z + 25.0, max_z - 25.0))

# ------------------------------------------------------------------ collision helpers
static func point_in_poly(pts: PackedVector2Array, x: float, z: float) -> bool:
	var inside := false
	var n := pts.size()
	var j := n - 1
	for i in range(n):
		var xi := pts[i].x
		var zi := pts[i].y
		var xj := pts[j].x
		var zj := pts[j].y
		if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / (zj - zi) + xi):
			inside = not inside
		j = i
	return inside

func is_inside_building(x: float, z: float) -> bool:
	var key := Vector2i(int(floor(x / BLD_CELL)), int(floor(z / BLD_CELL)))
	if not _bld_grid.has(key):
		return false
	var arr: PackedInt32Array = _bld_grid[key]
	for bi in arr:
		var b: Dictionary = buildings[bi]
		if x < b["bmin_x"] or x > b["bmax_x"] or z < b["bmin_z"] or z > b["bmax_z"]:
			continue
		if point_in_poly(b["pts"], x, z):
			return true
	return false

func in_water_poly(x: float, z: float) -> bool:
	for w in waters:
		if x < w["min_x"] or x > w["max_x"] or z < w["min_z"] or z > w["max_z"]:
			continue
		if point_in_poly(w["pts"], x, z):
			return true
	return false

func can_walk(x: float, z: float) -> bool:
	if x < min_x + 25.0 or x > max_x - 25.0 or z < min_z + 25.0 or z > max_z - 25.0:
		return false
	if height_at(x, z) < 0.5:
		return false
	if is_inside_building(x, z):
		return false
	if in_water_poly(x, z):
		return false
	return true

func nearest_road_point(x: float, z: float, max_dist: float = 400.0) -> Dictionary:
	var best := {}
	var best_d := max_dist * max_dist
	for ri in range(roads.size()):
		var rd: Dictionary = roads[ri]
		if int(rd["cls"]) > 4:
			continue
		var pts: PackedVector2Array = rd["pts"]
		for k in range(pts.size() - 1):
			var a := pts[k]
			var b := pts[k + 1]
			var ab := b - a
			var l2 := ab.length_squared()
			if l2 < 0.0001:
				continue
			var t := clampf(((x - a.x) * ab.x + (z - a.y) * ab.y) / l2, 0.0, 1.0)
			var p := a + ab * t
			var d2 := (p.x - x) * (p.x - x) + (p.y - z) * (p.y - z)
			if d2 < best_d:
				best_d = d2
				best = {"pos": p, "dir": ab.normalized(), "dist": sqrt(d2), "cls": int(rd["cls"]), "road": ri}
	return best
