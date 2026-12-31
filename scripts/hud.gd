class_name KHud
extends CanvasLayer
## Khmer / English HUD with destination picker, minimap, day-time and quality buttons,
## message toast and the on-screen touch controls.

var main: Node3D
var map_data: KMapData
var touch: KTouchControls
var minimap: KMinimap
var dest_specs: Array = []
var dest_index: int = 0

var _root: Control
var _font: FontFile
var _lbl_title_km: Label
var _lbl_title_en: Label
var _lbl_info: Label
var _lbl_dest: Label
var _lbl_dest_en: Label
var _lbl_dist: Label
var _lbl_msg: Label
var _btn_prev: Button
var _btn_next: Button
var _btn_go: Button
var _btn_stop: Button
var _btn_time: Button
var _btn_quality: Button
var _btn_map: Button
var _btn_car: Button
var full_map: KFullMap
var _msg_timer: float = 0.0
var _last_dist: String = ""
var _last_info: String = ""

func setup(main_node: Node3D, md: KMapData, dests: Array) -> void:
	main = main_node
	map_data = md
	dest_specs = dests
	dest_index = 0
	layer = 10
	_font = load("res://assets/fonts/NotoSans-Regular.ttf") as FontFile
	var kh := load("res://assets/fonts/NotoSansKhmer.ttf") as Font
	if _font != null and kh != null:
		var fb: Array[Font] = [kh]
		_font.fallbacks = fb

	# soft vignette overlay behind the UI
	var vig := ColorRect.new()
	vig.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	vig.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var vmat := ShaderMaterial.new()
	vmat.shader = load("res://shaders/vignette.gdshader") as Shader
	vig.material = vmat
	add_child(vig)

	_root = Control.new()
	_root.name = "HudRoot"
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var th := Theme.new()
	if _font != null:
		th.default_font = _font
	th.default_font_size = 14
	_root.theme = th
	add_child(_root)

	# ---------------- title panel (top-left)
	var title_panel := _make_panel(Color(0.03, 0.06, 0.10, 0.50))
	title_panel.set_anchors_preset(Control.PRESET_TOP_LEFT)
	title_panel.offset_left = 14
	title_panel.offset_top = 12
	title_panel.offset_right = 14 + 318
	title_panel.offset_bottom = 12 + 70
	_root.add_child(title_panel)
	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 0)
	title_panel.add_child(tv)
	_lbl_title_km = _make_label("កំពង់សោម · ដើរកម្សាន្ត", 19, Color(1.0, 0.86, 0.45, 1.0))
	tv.add_child(_lbl_title_km)
	_lbl_title_en = _make_label("KAMPONG SOM EXPLORER · REAL MAP", 10, Color(0.86, 0.92, 0.98, 0.9))
	tv.add_child(_lbl_title_en)
	_lbl_info = _make_label("FPS -- · គុណភាព ខ្ពស់", 10, Color(0.75, 0.85, 0.9, 0.85))
	tv.add_child(_lbl_info)

	# ---------------- destination panel (top-left, below title)
	var dest_panel := _make_panel(Color(0.03, 0.06, 0.10, 0.52))
	dest_panel.set_anchors_preset(Control.PRESET_TOP_LEFT)
	dest_panel.offset_left = 14
	dest_panel.offset_top = 88
	dest_panel.offset_right = 14 + 344
	dest_panel.offset_bottom = 88 + 150
	_root.add_child(dest_panel)
	var dv := VBoxContainer.new()
	dv.add_theme_constant_override("separation", 2)
	dest_panel.add_child(dv)
	var head := _make_label("គោលដៅ · DESTINATION", 10, Color(0.62, 0.78, 0.88, 0.9))
	dv.add_child(head)
	_lbl_dest = _make_label("...", 18, Color(1.0, 0.98, 0.92, 1.0))
	_lbl_dest.clip_text = true
	dv.add_child(_lbl_dest)
	_lbl_dest_en = _make_label("...", 11, Color(0.82, 0.88, 0.94, 0.85))
	_lbl_dest_en.clip_text = true
	dv.add_child(_lbl_dest_en)
	_lbl_dist = _make_label("ចុច ធ្វើដំណើរ ដើម្បីរកផ្លូវ · Press GO for route", 12, Color(0.45, 0.92, 1.0, 0.95))
	_lbl_dist.clip_text = true
	dv.add_child(_lbl_dist)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 5)
	dv.add_child(row)
	_btn_prev = _make_button("◀", Color(0.2, 0.3, 0.42, 0.88), 38, 36)
	_btn_prev.tooltip_text = "មុន / Prev"
	row.add_child(_btn_prev)
	_btn_next = _make_button("▶", Color(0.2, 0.3, 0.42, 0.88), 38, 36)
	_btn_next.tooltip_text = "បន្ទាប់ / Next"
	row.add_child(_btn_next)
	_btn_go = _make_button("ធ្វើដំណើរ · GO", Color(0.1, 0.58, 0.36, 0.95), 136, 36)
	_btn_go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(_btn_go)
	_btn_stop = _make_button("ឈប់ · STOP", Color(0.68, 0.22, 0.16, 0.92), 104, 36)
	_btn_stop.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(_btn_stop)
	_btn_prev.pressed.connect(_on_prev)
	_btn_next.pressed.connect(_on_next)
	_btn_go.pressed.connect(_on_go)
	_btn_stop.pressed.connect(_on_stop)

	# ---------------- minimap + time / quality buttons (top-right)
	minimap = KMinimap.new()
	minimap.name = "Minimap"
	minimap.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	minimap.offset_left = -14 - 164
	minimap.offset_right = -14
	minimap.offset_top = 12
	minimap.offset_bottom = 12 + 164
	_root.add_child(minimap)
	if map_data != null:
		minimap.setup(map_data)
	minimap.mouse_filter = Control.MOUSE_FILTER_STOP
	minimap.gui_input.connect(_on_minimap_input)

	var rp := _make_panel(Color(0.03, 0.06, 0.10, 0.50))
	rp.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	rp.offset_left = -14 - 336
	rp.offset_right = -14
	rp.offset_top = 186
	rp.offset_bottom = 186 + 42
	_root.add_child(rp)
	var rh := HBoxContainer.new()
	rh.add_theme_constant_override("separation", 5)
	rp.add_child(rh)
	_btn_time = _make_button("ម៉ោង · 15:30", Color(0.24, 0.34, 0.5, 0.90), 110, 34)
	_btn_time.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	rh.add_child(_btn_time)
	_btn_quality = _make_button("គុណភាព · ខ្ពស់ High", Color(0.24, 0.34, 0.5, 0.90), 150, 34)
	_btn_quality.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	rh.add_child(_btn_quality)
	_btn_time.pressed.connect(_on_time)
	_btn_quality.pressed.connect(_on_quality)

	# ---------------- full map + car buttons (top-right, below time/quality)
	var mp := _make_panel(Color(0.03, 0.06, 0.10, 0.50))
	mp.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	mp.offset_left = -14 - 336
	mp.offset_right = -14
	mp.offset_top = 234
	mp.offset_bottom = 234 + 42
	_root.add_child(mp)
	var mh := HBoxContainer.new()
	mh.add_theme_constant_override("separation", 5)
	mp.add_child(mh)
	_btn_map = _make_button("ផែនទី · MAP", Color(0.12, 0.42, 0.56, 0.92), 150, 34)
	_btn_map.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mh.add_child(_btn_map)
	_btn_car = _make_button("ឡាន · DRIVE", Color(0.62, 0.42, 0.10, 0.92), 150, 34)
	_btn_car.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mh.add_child(_btn_car)
	_btn_map.pressed.connect(_on_map)
	_btn_car.pressed.connect(_on_car)

	# ---------------- toast message (bottom centre, above the controls)
	_lbl_msg = _make_label("", 20, Color(1.0, 0.96, 0.82, 1.0))
	_lbl_msg.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_lbl_msg.offset_left = 220
	_lbl_msg.offset_right = -220
	_lbl_msg.offset_top = -150
	_lbl_msg.offset_bottom = -108
	_lbl_msg.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lbl_msg.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_lbl_msg.add_theme_color_override("font_outline_color", Color(0.02, 0.03, 0.05, 0.95))
	_lbl_msg.add_theme_constant_override("outline_size", 8)
	_lbl_msg.modulate.a = 0.0
	_root.add_child(_lbl_msg)

	# ---------------- touch joystick + sprint (on top of panels)
	touch = KTouchControls.new()
	touch.name = "TouchControls"
	_root.add_child(touch)

	# ---------------- full-map overlay (top-most, hidden until MAP is tapped)
	full_map = KFullMap.new()
	full_map.name = "FullMap"
	_root.add_child(full_map)
	full_map.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	if map_data != null:
		full_map.setup(map_data, dest_specs)
	full_map.visible = false

	_refresh_dest()

func _make_panel(bg: Color) -> PanelContainer:
	var pc := PanelContainer.new()
	pc.mouse_filter = Control.MOUSE_FILTER_STOP
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 11
	sb.content_margin_right = 11
	sb.content_margin_top = 7
	sb.content_margin_bottom = 7
	sb.border_color = Color(1.0, 0.84, 0.45, 0.28)
	sb.set_border_width_all(1)
	pc.add_theme_stylebox_override("panel", sb)
	return pc

func _make_label(text: String, fsize: int, col: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", fsize)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.55))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 1)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

func _make_button(text: String, bg: Color, min_w: float = 38.0, min_h: float = 36.0) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(min_w, min_h)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 14)
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 8
	sb.content_margin_right = 8
	sb.content_margin_top = 5
	sb.content_margin_bottom = 5
	b.add_theme_stylebox_override("normal", sb)
	var sbh := sb.duplicate() as StyleBoxFlat
	sbh.bg_color = bg.lightened(0.18)
	b.add_theme_stylebox_override("hover", sbh)
	b.add_theme_stylebox_override("pressed", sbh)
	var sbd := sb.duplicate() as StyleBoxFlat
	sbd.bg_color = bg.darkened(0.3)
	b.add_theme_stylebox_override("disabled", sbd)
	b.add_theme_color_override("font_color", Color(1, 1, 1, 0.96))
	b.add_theme_color_override("font_hover_color", Color(1, 1, 1, 1))
	b.add_theme_color_override("font_pressed_color", Color(1, 1, 0.85, 1))
	return b

func _refresh_dest() -> void:
	if dest_specs.is_empty():
		_lbl_dest.text = "—"
		_lbl_dest_en.text = ""
		return
	dest_index = posmod(dest_index, dest_specs.size())
	var d: Dictionary = dest_specs[dest_index]
	_lbl_dest.text = str(d.get("name_km", d.get("name", "")))
	_lbl_dest_en.text = "%d/%d · %s" % [dest_index + 1, dest_specs.size(), str(d.get("name", ""))]

func current_dest() -> Dictionary:
	if dest_specs.is_empty():
		return {}
	return dest_specs[posmod(dest_index, dest_specs.size())]

func _on_prev() -> void:
	dest_index = posmod(dest_index - 1, maxi(dest_specs.size(), 1))
	_refresh_dest()
	set_dist_text("ចុច ធ្វើដំណើរ ដើម្បីរកផ្លូវ · Press GO for route")
	if main != null and main.has_method("on_dest_changed"):
		main.call("on_dest_changed")

func _on_next() -> void:
	dest_index = posmod(dest_index + 1, maxi(dest_specs.size(), 1))
	_refresh_dest()
	set_dist_text("ចុច ធ្វើដំណើរ ដើម្បីរកផ្លូវ · Press GO for route")
	if main != null and main.has_method("on_dest_changed"):
		main.call("on_dest_changed")

func _on_go() -> void:
	if main != null and main.has_method("start_navigation"):
		main.call("start_navigation", dest_index)

func _on_stop() -> void:
	if main != null and main.has_method("stop_navigation"):
		main.call("stop_navigation")

func _on_time() -> void:
	if main != null and main.has_method("toggle_time"):
		main.call("toggle_time")

func _on_quality() -> void:
	if main != null and main.has_method("toggle_quality"):
		main.call("toggle_quality")

func _on_map() -> void:
	if main != null and main.has_method("toggle_full_map"):
		main.call("toggle_full_map")

func _on_car() -> void:
	if main != null and main.has_method("toggle_vehicle"):
		main.call("toggle_vehicle")

func _on_minimap_input(event: InputEvent) -> void:
	# emulated mouse from touch is on by default, so this fires for taps and clicks alike
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		minimap.accept_event()
		_on_map()

func set_vehicle_label(driving: bool) -> void:
	if _btn_car != null:
		_btn_car.text = "ចុះពីឡាន · EXIT" if driving else "ឡាន · DRIVE"

func select_dest(idx: int) -> void:
	dest_index = posmod(idx, maxi(dest_specs.size(), 1))
	_refresh_dest()
	set_dist_text("ចុច ធ្វើដំណើរ ដើម្បីរកផ្លូវ · Press GO for route")
	if main != null and main.has_method("on_dest_changed"):
		main.call("on_dest_changed")

func set_dist_text(t: String) -> void:
	if t != _last_dist:
		_last_dist = t
		_lbl_dist.text = t

func set_time_label(t: String) -> void:
	_btn_time.text = t

func set_quality_label(t: String) -> void:
	_btn_quality.text = "គុណភាព · " + t

func show_message(text: String, secs: float = 3.0) -> void:
	_lbl_msg.text = text
	_msg_timer = secs
	_lbl_msg.modulate.a = 1.0

func update_hud(player_pos: Vector2, player_yaw: float, route_points: PackedVector2Array,
		dest_pos: Vector2, fps: int, quality_text: String, extra: String = "") -> void:
	if minimap != null:
		minimap.player_pos = player_pos
		minimap.player_yaw = player_yaw
		minimap.route_points = route_points
		minimap.dest_pos = dest_pos
		minimap.queue_redraw()
	if full_map != null and full_map.visible:
		full_map.update_player(player_pos, player_yaw, route_points, dest_pos, dest_index)
	var info := "FPS %d · Quality %s" % [fps, quality_text]
	if extra != "":
		info += " · " + extra
	if info != _last_info:
		_last_info = info
		_lbl_info.text = info

func _process(delta: float) -> void:
	if _msg_timer > 0.0:
		_msg_timer -= delta
		if _msg_timer <= 0.0:
			_lbl_msg.modulate.a = 0.0
		elif _msg_timer < 0.6:
			_lbl_msg.modulate.a = _msg_timer / 0.6
