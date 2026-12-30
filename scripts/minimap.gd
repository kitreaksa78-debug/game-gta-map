class_name KMinimap
extends Control
## GTA-style radar minimap: land/sea raster, real road network, route line, destination, player arrow.

var map_data: KMapData
var player_pos: Vector2 = Vector2.ZERO
var player_yaw: float = 0.0
var route_points: PackedVector2Array = PackedVector2Array()
var dest_pos: Vector2 = Vector2.INF
var view_radius_m: float = 280.0

var _land_tex: ImageTexture
var _roads: Array = []
var _font: Font

func _ready() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_font = load("res://assets/fonts/NotoSans-Regular.ttf")

func setup(md: KMapData) -> void:
	map_data = md
	_build_land_texture()
	_roads.clear()
	for rd in map_data.roads:
		var pts: PackedVector2Array = rd["pts"]
		if pts.size() < 2:
			continue
		var mnx := 1e9
		var mnz := 1e9
		var mxx := -1e9
		var mxz := -1e9
		for p in pts:
			mnx = minf(mnx, p.x)
			mxx = maxf(mxx, p.x)
			mnz = minf(mnz, p.y)
			mxz = maxf(mxz, p.y)
		_roads.append({"pts": pts, "cls": int(rd["cls"]), "minx": mnx, "maxx": mxx, "minz": mnz, "maxz": mxz})

func _build_land_texture() -> void:
	var n := map_data.grid_n
	if n < 2:
		return
	var img := Image.create(n, n, false, Image.FORMAT_RGB8)
	for j in range(n):
		for i in range(n):
			var h := map_data.heights[j * n + i]
			var c := Color(0.07, 0.22, 0.30)
			if h > 0.25:
				if h < 5.0:
					c = Color(0.72, 0.66, 0.48)
				elif h > 95.0:
					c = Color(0.2, 0.3, 0.18)
				elif h > 30.0:
					c = Color(0.15, 0.32, 0.2)
				else:
					c = Color(0.19, 0.38, 0.23)
			img.set_pixel(i, j, c)
	_land_tex = ImageTexture.create_from_image(img)

func _to_map(p: Vector2) -> Vector2:
	var s := minf(size.x, size.y) * 0.5 / view_radius_m
	return Vector2(size.x * 0.5, size.y * 0.5) + (p - player_pos) * s

func _draw() -> void:
	var w := size.x
	var h := size.y
	draw_rect(Rect2(0, 0, w, h), Color(0.04, 0.07, 0.10, 0.88), true)
	if map_data == null or _land_tex == null:
		draw_rect(Rect2(0, 0, w, h), Color(1.0, 0.84, 0.45, 0.8), false, 2.0)
		return
	var s := minf(w, h) * 0.5 / view_radius_m
	var n := map_data.grid_n
	# land/sea background patch around the player
	var wx0 := player_pos.x - view_radius_m
	var wz0 := player_pos.y - view_radius_m
	var wx1 := player_pos.x + view_radius_m
	var wz1 := player_pos.y + view_radius_m
	var u0 := clampf((wx0 - map_data.min_x) / (map_data.max_x - map_data.min_x), 0.0, 1.0)
	var v0 := clampf((wz0 - map_data.min_z) / (map_data.max_z - map_data.min_z), 0.0, 1.0)
	var u1 := clampf((wx1 - map_data.min_x) / (map_data.max_x - map_data.min_x), 0.0, 1.0)
	var v1 := clampf((wz1 - map_data.min_z) / (map_data.max_z - map_data.min_z), 0.0, 1.0)
	var src := Rect2(u0 * float(n), v0 * float(n), maxf((u1 - u0) * float(n), 0.01), maxf((v1 - v0) * float(n), 0.01))
	var dst := Rect2(0, 0, w, h)
	draw_texture_rect_region(_land_tex, dst, src)

	# roads inside view
	var pad := view_radius_m + 30.0
	var vx0 := player_pos.x - pad
	var vx1 := player_pos.x + pad
	var vz0 := player_pos.y - pad
	var vz1 := player_pos.y + pad
	var clip_rect := Rect2(Vector2(-30, -30), Vector2(w + 60, h + 60))
	for rd in _roads:
		if rd["maxx"] < vx0 or rd["minx"] > vx1 or rd["maxz"] < vz0 or rd["minz"] > vz1:
			continue
		var pts: PackedVector2Array = rd["pts"]
		var cls: int = rd["cls"]
		var col := Color(0.66, 0.68, 0.7, 0.5)
		var width := 0.9
		match cls:
			0:
				col = Color(0.98, 0.76, 0.32, 0.96); width = 3.2
			1:
				col = Color(0.98, 0.84, 0.44, 0.92); width = 2.6
			2:
				col = Color(0.9, 0.9, 0.88, 0.88); width = 2.1
			3:
				col = Color(0.84, 0.86, 0.88, 0.82); width = 1.6
			4:
				col = Color(0.76, 0.8, 0.84, 0.7); width = 1.2
			_:
				col = Color(0.72, 0.74, 0.72, 0.5); width = 0.8
		var prev := _to_map(pts[0])
		var prev_near := clip_rect.has_point(prev)
		for i in range(1, pts.size()):
			var cur := _to_map(pts[i])
			var cur_near := clip_rect.has_point(cur)
			if prev_near or cur_near:
				draw_line(prev, cur, col, width, true)
			prev = cur
			prev_near = cur_near

	# route line
	if route_points.size() >= 2:
		var prev_r := _to_map(route_points[0])
		for i in range(1, route_points.size()):
			var cur_r := _to_map(route_points[i])
			draw_line(prev_r, cur_r, Color(0.12, 0.88, 1.0, 0.95), 3.4, true)
			prev_r = cur_r

	# destination marker
	if dest_pos != Vector2.INF:
		var dp := _to_map(dest_pos)
		var cy := clampf(dp.y, 9.0, h - 9.0)
		var cx := clampf(dp.x, 9.0, w - 9.0)
		var mp := Vector2(cx, cy)
		draw_circle(mp, 5.0, Color(1.0, 0.36, 0.14, 0.96))
		draw_arc(mp, 9.0, 0.0, TAU, 20, Color(1.0, 0.95, 0.7, 0.95), 2.0, true)

	# player arrow
	var c := Vector2(w * 0.5, h * 0.5)
	var fwd := Vector2(-sin(player_yaw), -cos(player_yaw))
	var right := Vector2(-fwd.y, fwd.x)
	var tip := c + fwd * 9.5
	var bl := c - fwd * 6.0 - right * 5.5
	var br := c - fwd * 6.0 + right * 5.5
	draw_colored_polygon(PackedVector2Array([tip, bl, br]), Color(1.0, 0.92, 0.2, 1.0))
	draw_polyline(PackedVector2Array([tip, bl, br, tip]), Color(0.05, 0.05, 0.05, 0.9), 1.2, true)

	# border + north
	draw_rect(Rect2(0, 0, w, h), Color(1.0, 0.84, 0.45, 0.85), false, 2.0)
	if _font != null:
		draw_string(_font, Vector2(w - 20, 21), "N", HORIZONTAL_ALIGNMENT_CENTER, 14, 14, Color(1, 0.92, 0.65, 0.95))
		draw_line(Vector2(w - 13, 25), Vector2(w - 13, 37), Color(1, 0.92, 0.65, 0.85), 1.6, true)
