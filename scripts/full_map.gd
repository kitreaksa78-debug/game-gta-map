class_name KFullMap
extends Control
## Full-map overview: pre-rendered PNG of the whole 30 x 30 km map (real OSM roads,
## buildings, beaches, coast; baked by tools/generate_fullmap.py) with live markers for
## the player, destination, route and landmarks. Drag to pan, wheel / + - to zoom, tap a
## landmark dot to pick it as the destination.

const BASE_HALF_M := 15600.0
const ZOOM_MIN := 1.0
const ZOOM_MAX := 6.0

var map_data: KMapData
var landmarks: Array = []
var player_pos: Vector2 = Vector2.ZERO
var player_yaw: float = 0.0
var route_points: PackedVector2Array = PackedVector2Array()
var dest_pos: Vector2 = Vector2.INF
var selected_idx: int = 0
var on_pick: Callable = Callable()

var _map_tex: Texture2D
var _zoom: float = 1.0
var _center: Vector2 = Vector2.ZERO
var _font: Font
var _lbl_title: Label
var _lbl_hint: Label
var _btn_close: Button
var _btn_zoom_in: Button
var _btn_zoom_out: Button
var _drag_idx: int = -99
var _drag_start: Vector2 = Vector2.ZERO
var _drag_moved: float = 0.0
var _drag_center: Vector2 = Vector2.ZERO

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	_font = load("res://assets/fonts/NotoSans-Regular.ttf") as FontFile
	var kh := load("res://assets/fonts/NotoSansKhmer.ttf") as Font
	if _font != null and kh != null:
		var fb: Array[Font] = [kh]
		_font.fallbacks = fb
	_lbl_title = _make_label("ផែនទីទាំងមូល · FULL MAP", 24, Color(1.0, 0.86, 0.45, 1.0))
	_lbl_title.position = Vector2(26, 14)
	add_child(_lbl_title)
	_lbl_hint = _make_label("ចុច • លើចំណុចក្រហម ដើម្បីជ្រើសគោលដៅ · អូស = រំកិល · + − = ពង្រីក  |  Tap a landmark dot to pick a destination", 13, Color(0.82, 0.9, 0.96, 0.92))
	_lbl_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(_lbl_hint)
	_btn_close = _make_button("បិទ · CLOSE", 148, 42, Color(0.68, 0.22, 0.16, 0.92))
	_btn_close.pressed.connect(close)
	add_child(_btn_close)
	_btn_zoom_in = _make_button("＋", 46, 42, Color(0.2, 0.34, 0.48, 0.92))
	_btn_zoom_in.pressed.connect(_on_zoom_button.bind(1.45))
	add_child(_btn_zoom_in)
	_btn_zoom_out = _make_button("－", 46, 42, Color(0.2, 0.34, 0.48, 0.92))
	_btn_zoom_out.pressed.connect(_on_zoom_button.bind(1.0 / 1.45))
	add_child(_btn_zoom_out)
	resized.connect(_layout_controls)
	_layout_controls()

func setup(md: KMapData, dests: Array) -> void:
	map_data = md
	landmarks = dests
	_map_tex = load("res://assets/map/full_map.png") as Texture2D
	_center = Vector2((md.min_x + md.max_x) * 0.5, (md.min_z + md.max_z) * 0.5)

func _make_label(text: String, fsize: int, col: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", fsize)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.7))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 2)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

func _make_button(text: String, min_w: float, min_h: float, bg: Color) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(min_w, min_h)
	b.size = Vector2(min_w, min_h)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 15)
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 8
	sb.content_margin_right = 8
	b.add_theme_stylebox_override("normal", sb)
	var sbh := sb.duplicate() as StyleBoxFlat
	sbh.bg_color = bg.lightened(0.18)
	b.add_theme_stylebox_override("hover", sbh)
	b.add_theme_stylebox_override("pressed", sbh)
	b.add_theme_color_override("font_color", Color(1, 1, 1, 0.96))
	return b

func _layout_controls() -> void:
	if _btn_close == null:
		return
	_btn_close.position = Vector2(size.x - 170.0, 16.0)
	_btn_zoom_in.position = Vector2(size.x - 64.0, size.y * 0.5 - 58.0)
	_btn_zoom_out.position = Vector2(size.x - 64.0, size.y * 0.5 - 8.0)
	_lbl_hint.position = Vector2(0.0, size.y - 34.0)
	_lbl_hint.size = Vector2(size.x, 24.0)

func open(p: Vector2, yaw: float, route: PackedVector2Array, dest: Vector2, sel_idx: int) -> void:
	player_pos = p
	player_yaw = yaw
	route_points = route
	dest_pos = dest
	selected_idx = sel_idx
	_zoom = ZOOM_MIN
	if map_data != null:
		_center = Vector2((map_data.min_x + map_data.max_x) * 0.5, (map_data.min_z + map_data.max_z) * 0.5)
	_drag_idx = -99
	visible = true
	_layout_controls()
	queue_redraw()

func close() -> void:
	visible = false
	_drag_idx = -99

func update_player(p: Vector2, yaw: float, route: PackedVector2Array, dest: Vector2, sel_idx: int) -> void:
	if not visible:
		return
	player_pos = p
	player_yaw = yaw
	route_points = route
	dest_pos = dest
	selected_idx = sel_idx
	queue_redraw()

# ------------------------------------------------------------------ projection helpers
func _map_area() -> Rect2:
	var w := maxf(size.x, 100.0)
	var h := maxf(size.y, 100.0)
	var top := 58.0
	var bottom := 46.0
	var avail_h := maxf(h - top - bottom, 80.0)
	var avail_w := maxf(w - 40.0, 80.0)
	if map_data == null:
		return Rect2(20.0, top, avail_w, avail_h)
	var aspect := (map_data.max_x - map_data.min_x) / maxf(map_data.max_z - map_data.min_z, 1.0)
	var mw := avail_w
	var mh := mw / aspect
	if mh > avail_h:
		mh = avail_h
		mw = mh * aspect
	return Rect2((w - mw) * 0.5, top + (avail_h - mh) * 0.5, mw, mh)

func _scale() -> float:
	if map_data == null:
		return 1.0
	var r := _map_area()
	var sx := r.size.x / (map_data.max_x - map_data.min_x)
	var sz := r.size.y / (map_data.max_z - map_data.min_z)
	return minf(sx, sz) * _zoom

func _w2s(w: Vector2) -> Vector2:
	return _map_area().get_center() + (w - _center) * _scale()

func _s2w(s: Vector2) -> Vector2:
	return _center + (s - _map_area().get_center()) / maxf(_scale(), 1e-9)

func _clamp_center() -> void:
	if map_data == null:
		return
	var r := _map_area()
	var half := r.size * 0.5 / maxf(_scale(), 1e-9)
	var cx := (map_data.min_x + map_data.max_x) * 0.5
	var cz := (map_data.min_z + map_data.max_z) * 0.5
	if half.x * 2.0 >= (map_data.max_x - map_data.min_x):
		_center.x = cx
	else:
		_center.x = clampf(_center.x, map_data.min_x + half.x, map_data.max_x - half.x)
	if half.y * 2.0 >= (map_data.max_z - map_data.min_z):
		_center.y = cz
	else:
		_center.y = clampf(_center.y, map_data.min_z + half.y, map_data.max_z - half.y)

# ------------------------------------------------------------------ drawing
func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.018, 0.04, 0.07, 0.965), true)
	if map_data == null:
		return
	var r := _map_area()
	var c := r.get_center()
	if _map_tex != null:
		var sc := _scale()
		var view_half := r.size * 0.5 / maxf(sc, 1e-9)
		var vx0 := _center.x - view_half.x
		var vy0 := _center.y - view_half.y
		var vx1 := _center.x + view_half.x
		var vy1 := _center.y + view_half.y
		var wx0 := clampf(vx0, map_data.min_x, map_data.max_x)
		var wy0 := clampf(vy0, map_data.min_z, map_data.max_z)
		var wx1 := clampf(vx1, map_data.min_x, map_data.max_x)
		var wy1 := clampf(vy1, map_data.min_z, map_data.max_z)
		if wx1 > wx0 and wy1 > wy0:
			var ts := _map_tex.get_size()
			var u0 := (wx0 - map_data.min_x) / (map_data.max_x - map_data.min_x)
			var u1 := (wx1 - map_data.min_x) / (map_data.max_x - map_data.min_x)
			var v0 := (wy0 - map_data.min_z) / (map_data.max_z - map_data.min_z)
			var v1 := (wy1 - map_data.min_z) / (map_data.max_z - map_data.min_z)
			var dst := Rect2(_w2s(Vector2(wx0, wy0)), (_w2s(Vector2(wx1, wy1)) - _w2s(Vector2(wx0, wy0))))
			draw_texture_rect_region(_map_tex, dst, Rect2(u0 * ts.x, v0 * ts.y, (u1 - u0) * ts.x, (v1 - v0) * ts.y))
	# route
	if route_points.size() >= 2:
		var pts := PackedVector2Array()
		for p in route_points:
			var sp := _w2s(p)
			if r.has_point(sp):
				pts.append(sp)
		if pts.size() >= 2:
			draw_polyline(pts, Color(0.12, 0.88, 1.0, 0.95), 3.0, true)

	# landmark dots (destinations)
	var zoomed := _zoom >= 1.8
	for i in range(landmarks.size()):
		var d: Dictionary = landmarks[i]
		var sp := _w2s(d["pos"])
		if not r.grow(8.0).has_point(sp):
			continue
		var sel := i == selected_idx
		if sel:
			draw_circle(sp, 8.0, Color(0.1, 0.75, 1.0, 0.95))
			draw_arc(sp, 11.0, 0.0, TAU, 20, Color(1, 1, 1, 0.95), 2.0, true)
		draw_circle(sp, 5.0, Color(1.0, 0.36, 0.14, 0.96))
		draw_arc(sp, 5.0, 0.0, TAU, 12, Color(1.0, 0.95, 0.7, 0.9), 1.2, true)
		if sel or zoomed:
			var nm := str(d.get("name", ""))
			_text(sp + Vector2(9.0, 4.0), nm, 12, Color(1.0, 0.96, 0.85, 0.96))

	# active destination marker
	if dest_pos != Vector2.INF:
		var dp := _w2s(dest_pos)
		if r.grow(16.0).has_point(dp):
			var pulse := 0.5 + 0.5 * sin(float(Time.get_ticks_msec()) * 0.004)
			draw_arc(dp, 12.0 + pulse * 4.0, 0.0, TAU, 24, Color(1.0, 0.72, 0.2, 0.9), 2.0, true)

	# player arrow
	var pp := _w2s(player_pos)
	if r.grow(14.0).has_point(pp):
		var fwd := Vector2(-sin(player_yaw), -cos(player_yaw))
		var right := Vector2(-fwd.y, fwd.x)
		var tip := pp + fwd * 11.0
		var bl := pp - fwd * 7.0 - right * 6.0
		var br := pp - fwd * 7.0 + right * 6.0
		draw_colored_polygon(PackedVector2Array([tip, bl, br]), Color(1.0, 0.92, 0.2, 1.0))
		draw_polyline(PackedVector2Array([tip, bl, br, tip]), Color(0.05, 0.05, 0.05, 0.95), 1.6, true)

	# frame + north arrow
	draw_rect(r, Color(1.0, 0.84, 0.45, 0.85), false, 2.0)
	draw_rect(r.grow(3.0), Color(0, 0, 0, 0.55), false, 2.0)
	_text(Vector2(r.position.x + r.size.x - 26.0, r.position.y + 20.0), "N", 14, Color(1, 0.92, 0.65, 0.95))
	draw_line(Vector2(r.position.x + r.size.x - 19.0, r.position.y + 26.0), Vector2(r.position.x + r.size.x - 19.0, r.position.y + 42.0), Color(1, 0.92, 0.65, 0.9), 2.0, true)
	# zoom readout
	if _zoom > 1.02:
		_text(Vector2(r.position.x + 12.0, r.position.y + 20.0), "x%.1f" % _zoom, 13, Color(0.9, 0.95, 1.0, 0.9))

func _text(pos: Vector2, txt: String, fsize: int, col: Color) -> void:
	if _font == null:
		return
	draw_string_outline(_font, pos, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, 4, Color(0, 0, 0, 0.85))
	draw_string(_font, pos, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, col)

# ------------------------------------------------------------------ input (mouse + emulated touch)
func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_zoom_at(_zoom * 1.25, mb.position)
			accept_event()
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_zoom_at(_zoom / 1.25, mb.position)
			accept_event()
		elif mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_drag_idx = 0
				_drag_start = mb.position
				_drag_moved = 0.0
				_drag_center = _center
			elif _drag_idx == 0:
				_drag_idx = -99
				if _drag_moved < 12.0:
					_try_pick(mb.position)
			accept_event()
	elif event is InputEventMouseMotion and _drag_idx == 0:
		var mm := event as InputEventMouseMotion
		if mm.button_mask & MOUSE_BUTTON_MASK_LEFT:
			_move_drag(mm.position)
		accept_event()

func _move_drag(cur: Vector2) -> void:
	var d := cur - _drag_start
	_drag_moved = maxf(_drag_moved, d.length())
	if _drag_moved >= 8.0 and _zoom > 1.001:
		_center = _drag_center - d / maxf(_scale(), 1e-9)
		_clamp_center()
		queue_redraw()

func _try_pick(pos: Vector2) -> void:
	if on_pick.is_null() or landmarks.is_empty():
		return
	var best := -1
	var best_d := 24.0
	for i in range(landmarks.size()):
		var sp := _w2s(landmarks[i]["pos"])
		var d := sp.distance_to(pos)
		if d < best_d:
			best_d = d
			best = i
	if best >= 0:
		on_pick.call(best)

func _on_zoom_button(factor: float) -> void:
	var anchor := _map_area().get_center()
	if _zoom <= 1.001 or _center.distance_to(player_pos) > 1500.0:
		# zoom toward the player position
		if _map_area().grow(-10.0).has_point(_w2s(player_pos)):
			anchor = _w2s(player_pos)
	_zoom_at(_zoom * factor, anchor)

func _zoom_at(target: float, anchor_screen: Vector2) -> void:
	var wz := _s2w(anchor_screen)
	_zoom = clampf(target, ZOOM_MIN, ZOOM_MAX)
	if _zoom <= 1.001:
		if map_data != null:
			_center = Vector2((map_data.min_x + map_data.max_x) * 0.5, (map_data.min_z + map_data.max_z) * 0.5)
	else:
		_center = wz - (anchor_screen - _map_area().get_center()) / maxf(_scale(), 1e-9)
		_clamp_center()
	queue_redraw()
