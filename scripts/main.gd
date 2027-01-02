extends Node3D
## Kampong Som Explorer - Godot 4 entry scene.
## Real OSM + DEM map of Kampong Som / Sihanoukville, on-foot exploration with A* routing,
## procedural GLB landmarks, city chunks, props, PBR/shaders, day-night cycle and mobile HUD.

const START_LANDMARK := "Two Golden Lions Roundabout"
var TIME_PRESETS := [
	{"hour": 16.6, "label": "ម៉ោង · 16:36"},
	{"hour": 17.8, "label": "ម៉ោង · 17:48"},
	{"hour": 21.0, "label": "ម៉ោង · 21:00"},
	{"hour": 8.5, "label": "ម៉ោង · 08:30"},
]

var map_data: KMapData
var world: KWorldBuilder
var landmark_builder: KLandmarkBuilder
var npc_manager: KNpcManager
var navigation: KNavigation
var landmarks: Array = []
var dest_specs: Array = []

var walker: KWalker
var vehicle: KVehicle
var hud: KHud
var camera: Camera3D
var sun: DirectionalLight3D
var world_env: WorldEnvironment
var env: Environment
var sky_mat: ShaderMaterial
var route_line: MeshInstance3D
var route_mat: StandardMaterial3D
var beacon: MeshInstance3D

var active_dest: Vector2 = Vector2.INF
var active_dest_name: String = ""
var route_points: PackedVector2Array = PackedVector2Array()
var _arrived: bool = false
var cam_yaw_offset: float = 0.0
var cam_pitch: float = 0.14
var cam_distance: float = 5.4
var _sun_sy: float = 0.4
var _start_face: float = 1e9
var _look_index: int = -99
var _look_last: Vector2 = Vector2.ZERO
var _night: float = 0.0
var _time_index: int = 0
var _quality_low: bool = false
var _quality_manual: bool = false
var _quality_grace: float = 9.0
var _auto_restores_left: int = 1
var _strikes_low_fps: int = 0
var _strikes_high_fps: int = 0
var _fps_timer: float = 0.0
var _fps_frames: int = 0
var _fps: float = 60.0
var _smoke_running: bool = false

func _ready() -> void:
	KMaterialLibrary.build()
	map_data = KMapData.new()
	if not map_data.load_file("res://assets/map/kampong_som.bin"):
		push_error("Failed to load res://assets/map/kampong_som.bin")
		_show_fatal_error("រកឯកសារផែនទីមិនឃើញ · Map data missing\nres://assets/map/kampong_som.bin")
		return
	var lm_text := FileAccess.get_file_as_string("res://assets/map/landmarks.json")
	var parsed = JSON.parse_string(lm_text)
	if parsed is Array:
		landmarks = parsed
	for lm in landmarks:
		if bool(lm.get("dest", false)):
			dest_specs.append({
				"name": str(lm["name"]),
				"name_km": str(lm.get("name_km", "")),
				"type": str(lm.get("type", "")),
				"pos": Vector2(float(lm["x"]), float(lm["z"])),
			})

	_setup_environment()

	world = KWorldBuilder.new()
	world.name = "World"
	add_child(world)
	world.build(map_data)

	landmark_builder = KLandmarkBuilder.new()
	landmark_builder.name = "Landmarks"
	add_child(landmark_builder)
	landmark_builder.build(map_data, landmarks)

	npc_manager = KNpcManager.new()
	npc_manager.name = "Npcs"
	add_child(npc_manager)
	npc_manager.build(map_data)

	navigation = KNavigation.new()
	navigation.build(map_data)

	_setup_camera()
	_setup_player()
	_setup_vehicle()
	_setup_route_visuals()

	hud = KHud.new()
	hud.name = "HUD"
	add_child(hud)
	hud.setup(self, map_data, dest_specs)
	_load_settings()
	_set_quality(_quality_low)
	set_time(TIME_PRESETS[_time_index]["hour"] as float)
	hud.set_time_label(TIME_PRESETS[_time_index]["label"] as String)
	hud.set_quality_label(_quality_text())
	_update_camera(1.0 / 60.0, true)

	var args := OS.get_cmdline_user_args()
	if "--smoke-test" in args:
		_smoke_running = true
		_run_smoke_test.call_deferred()

func _show_fatal_error(text: String) -> void:
	# Keep the app open with a readable message instead of closing silently.
	var layer := CanvasLayer.new()
	layer.name = "FatalError"
	add_child(layer)
	var bg := ColorRect.new()
	bg.color = Color(0.04, 0.06, 0.1, 1.0)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(bg)
	var lbl := Label.new()
	lbl.text = text
	lbl.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	lbl.add_theme_font_size_override("font_size", 26)
	lbl.add_theme_color_override("font_color", Color(1.0, 0.88, 0.6, 1.0))
	layer.add_child(lbl)

# ------------------------------------------------------------------ environment
func _setup_environment() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	sky_mat = ShaderMaterial.new()
	sky_mat.shader = load("res://shaders/sky.gdshader") as Shader
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.56, 0.68, 0.88)
	env.ambient_light_energy = 0.55
	env.ambient_light_sky_contribution = 0.0
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.5
	env.tonemap_white = 1.0
	# soft bloom on sun glints, lamps and lit windows
	env.glow_enabled = true
	env.glow_intensity = 0.42
	env.glow_strength = 1.0
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.0
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	env.fog_enabled = true
	env.fog_light_color = Color(0.74, 0.83, 0.93)
	env.fog_density = 0.00034
	env.fog_sky_affect = 0.12
	env.fog_sun_scatter = 0.14
	env.fog_aerial_perspective = 0.35
	env.adjustment_enabled = true
	env.adjustment_brightness = 1.0
	env.adjustment_contrast = 1.1
	env.adjustment_saturation = 1.16

	world_env = WorldEnvironment.new()
	world_env.name = "WorldEnvironment"
	world_env.environment = env
	add_child(world_env)

	sun = DirectionalLight3D.new()
	sun.name = "Sun"
	sun.light_color = Color(1.0, 0.93, 0.82)
	sun.light_energy = 1.5
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 130.0
	sun.directional_shadow_split_1 = 0.18
	sun.directional_shadow_fade_start = 0.85
	sun.directional_shadow_blend_splits = true
	sun.shadow_bias = 0.05
	sun.shadow_normal_bias = 1.4
	sun.shadow_opacity = 0.88
	add_child(sun)

func set_time(hour: float) -> void:
	# Sun path: rises in the east (+x) at 06:00, passes south (+z) at noon, sets in the west (-x) at 18:00.
	var t := (hour - 6.0) / 12.0
	var sun_up := t > -0.02 and t < 1.0
	var day_elev := deg_to_rad(66.0) * sin(clampf(t, 0.0, 1.0) * PI)
	var az := clampf(t, 0.0, 1.0) * PI
	var moon_dir := Vector3(0.42, 0.62, -0.66).normalized()
	var toward_sun := Vector3(cos(day_elev) * cos(az), sin(day_elev), cos(day_elev) * sin(az)).normalized()
	if not sun_up:
		toward_sun = moon_dir
	_sun_sy = sin(day_elev) if sun_up else -1.0
	var sy: float = _sun_sy if sun_up else -1.0
	var nf := clampf((0.05 - sy) * 4.2, 0.0, 1.0)
	_night = nf
	var sunset := clampf(1.0 - absf(sy - 0.16) / 0.28, 0.0, 1.0) * (1.0 - nf * 0.5)
	var warm := clampf((0.5 - sy) / 0.45, 0.0, 1.0)

	# ---- sky palette
	var top_day := Color(0.06, 0.25, 0.62)
	var top_gold := Color(0.15, 0.29, 0.60)
	var mid_day := Color(0.27, 0.55, 0.88)
	var mid_gold := Color(0.60, 0.54, 0.70)
	var hor_day := Color(0.78, 0.87, 0.95)
	var hor_gold := Color(1.0, 0.72, 0.46)
	var sky_top := top_day.lerp(top_gold, sunset).lerp(Color(0.012, 0.02, 0.06), nf)
	var sky_mid := mid_day.lerp(mid_gold, sunset).lerp(Color(0.03, 0.05, 0.11), nf)
	var sky_hor := hor_day.lerp(hor_gold, sunset).lerp(Color(0.06, 0.085, 0.15), nf)
	var haze := Color(1.0, 0.62, 0.34).lerp(Color(0.06, 0.08, 0.14), nf)
	var sun_col := Color(1.0, 0.88, 0.70).lerp(Color(1.0, 0.55, 0.30), warm).lerp(Color(0.72, 0.82, 1.0), nf)

	# ---- sun / moon light
	var light_dir := -toward_sun
	if not sun_up:
		sun.light_color = Color(0.56, 0.70, 1.0)
		sun.light_energy = 0.55
	elif sy < 0.12:
		sun.light_color = Color(1.0, 0.42, 0.22).lerp(Color(1.0, 0.66, 0.42), clampf(sy / 0.12, 0.0, 1.0))
		sun.light_energy = 0.55 + sy * 4.0
	else:
		sun.light_color = Color(1.0, 0.66, 0.42).lerp(Color(1.0, 0.94, 0.84), clampf((sy - 0.12) / 0.36, 0.0, 1.0))
		sun.light_energy = lerpf(1.03, 1.55, clampf((sy - 0.12) / 0.40, 0.0, 1.0))
	sun.transform.basis = Basis.looking_at(light_dir, Vector3.UP)
	sun.shadow_enabled = (not _quality_low) and sy > 0.03

	# ---- ambient, fog, exposure
	env.ambient_light_color = Color(0.56, 0.68, 0.88).lerp(Color(0.68, 0.52, 0.50), sunset * 0.55).lerp(Color(0.22, 0.29, 0.52), nf)
	env.ambient_light_energy = lerpf(0.56, 0.8, nf) + 0.10 * sunset
	env.fog_light_color = sky_hor.lerp(Color(0.74, 0.83, 0.93), 0.25 * (1.0 - nf))
	env.fog_density = lerpf(0.00032, 0.00046, nf) + 0.00006 * sunset
	env.fog_sun_scatter = 0.12 + 0.35 * sunset
	env.tonemap_exposure = lerpf(1.5, 1.62, nf) + 0.04 * sunset
	env.glow_intensity = lerpf(0.42, 0.62, nf)

	if sky_mat != null:
		sky_mat.set_shader_parameter("night", nf)
		sky_mat.set_shader_parameter("sunset", sunset)
		sky_mat.set_shader_parameter("sun_dir", toward_sun)
		sky_mat.set_shader_parameter("sky_top", sky_top)
		sky_mat.set_shader_parameter("sky_mid", sky_mid)
		sky_mat.set_shader_parameter("sky_horizon", sky_hor)
		sky_mat.set_shader_parameter("horizon_haze", haze)
		sky_mat.set_shader_parameter("sun_color", sun_col)
		sky_mat.set_shader_parameter("cloud_light", Color(1.0, 0.96, 0.9).lerp(Color(0.16, 0.19, 0.28), nf))
		sky_mat.set_shader_parameter("cloud_shadow", Color(0.42, 0.48, 0.6).lerp(Color(0.05, 0.06, 0.1), nf))
	KMaterialLibrary.set_env(nf, sunset, toward_sun, sun_col, sky_top, sky_hor)
	if world != null:
		world.set_env(nf, sunset, toward_sun, sun_col, sky_top, sky_hor)

func is_night() -> bool:
	return _night > 0.45

func toggle_time() -> void:
	_time_index = (_time_index + 1) % TIME_PRESETS.size()
	var p: Dictionary = TIME_PRESETS[_time_index]
	set_time(float(p["hour"]))
	hud.set_time_label(str(p["label"]))
	hud.show_message(str(p["label"]), 2.0)

func _quality_text() -> String:
	return "ទាប Low" if _quality_low else "ខ្ពស់ High"

func toggle_quality() -> void:
	_quality_manual = true
	_auto_restores_left = 1
	_strikes_low_fps = 0
	_strikes_high_fps = 0
	_set_quality(not _quality_low)
	_save_settings()
	hud.set_quality_label(_quality_text())
	hud.show_message("គុណភាព · " + _quality_text(), 2.0)

func _settings_path() -> String:
	return "user://ksm_settings.cfg"

func _load_settings() -> void:
	var cf := ConfigFile.new()
	if cf.load(_settings_path()) == OK:
		_quality_low = bool(cf.get_value("video", "quality_low", false))
		_quality_manual = bool(cf.get_value("video", "quality_manual", false))

func _save_settings() -> void:
	var cf := ConfigFile.new()
	cf.set_value("video", "quality_low", _quality_low)
	cf.set_value("video", "quality_manual", _quality_manual)
	cf.save(_settings_path())

func _set_quality(low: bool) -> void:
	_quality_low = low
	if world != null:
		world.set_quality(low)
	if landmark_builder != null:
		landmark_builder.set_visibility(1400.0 if low else 2400.0)
	if camera != null:
		camera.far = 2800.0 if low else 5600.0
	if sun != null:
		sun.shadow_enabled = (not low) and _sun_sy > 0.03
		sun.directional_shadow_max_distance = 95.0 if low else 175.0
	RenderingServer.directional_shadow_atlas_set_size(1024 if low else 2048, true)
	var vp := get_viewport()
	if vp != null:
		# GL Compatibility has no screen-space AA (FXAA warned and did nothing); use MSAA 2x on High
		vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
		vp.msaa_3d = Viewport.MSAA_DISABLED if low else Viewport.MSAA_2X
	if hud != null:
		hud.set_quality_label(_quality_text())

func _auto_adjust_quality() -> void:
	# Only a clear, sustained frame-rate drop may lower the quality. High stays the default and
	# the game never flip-flops between the two levels.
	if _quality_manual or _quality_grace > 0.0:
		return
	if not _quality_low:
		if _fps < 20.0:
			_strikes_low_fps += 1
		else:
			_strikes_low_fps = 0
		if _strikes_low_fps >= 2:
			_strikes_low_fps = 0
			_strikes_high_fps = 0
			_set_quality(true)
			_quality_grace = 4.0
			hud.show_message("FPS ទាប · បញ្ចុះគុណភាព / Low FPS: quality reduced", 3.0)
	else:
		if _fps > 44.0 and _auto_restores_left > 0:
			_strikes_high_fps += 1
		else:
			_strikes_high_fps = 0
		if _strikes_high_fps >= 3:
			_strikes_high_fps = 0
			_strikes_low_fps = 0
			_auto_restores_left -= 1
			_quality_grace = 6.0
			_set_quality(false)
			hud.show_message("FPS ល្អ · បង្កើនគុណភាព / Quality restored", 2.5)

# ------------------------------------------------------------------ camera + player + route visuals
func _setup_camera() -> void:
	camera = Camera3D.new()
	camera.name = "Camera"
	camera.fov = 64.0
	camera.near = 0.15
	camera.far = 5200.0
	camera.current = true
	add_child(camera)

func _setup_player() -> void:
	var start_lm := {}
	for lm in landmarks:
		if str(lm.get("name", "")) == START_LANDMARK:
			start_lm = lm
	var lx := float(start_lm.get("x", -1790.0))
	var lz := float(start_lm.get("z", 1588.0))
	var info := map_data.nearest_road_point(lx, lz, 90.0)
	var start_pos := Vector2(lx, lz)
	var start_dir := Vector2(0.0, -1.0)
	if not info.is_empty():
		start_pos = info["pos"]
		start_dir = info["dir"]
	var start_yaw := atan2(-start_dir.x, -start_dir.y)
	if map_data.is_inside_building(start_pos.x + start_dir.x * 2.0, start_pos.y + start_dir.y * 2.0) or not map_data.can_walk(start_pos.x + start_dir.x * 2.0, start_pos.y + start_dir.y * 2.0):
		start_dir = -start_dir
		start_yaw = atan2(-start_dir.x, -start_dir.y)

	# dev options: --spawn=<destination name> and --hour=<0..24> (also ?spawn=..&hour=.. on Web)
	for arg in _dev_args():
		if arg.begins_with("--spawn="):
			var sp := _dest_pos_by_name(arg.substr(8))
			if sp != Vector2.INF:
				var sinfo := map_data.nearest_road_point(sp.x, sp.y, 120.0)
				if not sinfo.is_empty():
					start_pos = sinfo["pos"]
					start_dir = sinfo["dir"]
					start_yaw = atan2(-start_dir.x, -start_dir.y)
		elif arg.begins_with("--at="):
			var parts := arg.substr(5).split(",")
			if parts.size() == 2:
				start_pos = Vector2(float(parts[0]), float(parts[1]))
				var sinfo2 := map_data.nearest_road_point(start_pos.x, start_pos.y, 60.0)
				if not sinfo2.is_empty():
					start_dir = sinfo2["dir"]
					start_yaw = atan2(-start_dir.x, -start_dir.y)
		elif arg.begins_with("--hour="):
			var hh := clampf(float(arg.substr(7)), 0.0, 24.0)
			TIME_PRESETS[0]["hour"] = hh
			TIME_PRESETS[0]["label"] = "ម៉ោង · %02d:%02d" % [int(hh), int(round(fmod(hh, 1.0) * 60.0))]
		elif arg.begins_with("--yaw="):
			cam_yaw_offset = deg_to_rad(float(arg.substr(6)))
		elif arg.begins_with("--pitch="):
			cam_pitch = deg_to_rad(clampf(float(arg.substr(8)), -5.0, 75.0))
		elif arg.begins_with("--dist="):
			cam_distance = clampf(float(arg.substr(7)), 4.2, 120.0)
		elif arg.begins_with("--face="):
			_start_face = deg_to_rad(float(arg.substr(7)))

	walker = KWalker.new()
	walker.name = "Walker"
	walker.map_data = map_data
	add_child(walker)
	var ch := KModelLib.instantiate("res://assets/models/character/explorer.glb", true)
	if ch != null:
		walker.setup_model(ch)
	else:
		push_warning("Could not load explorer.glb")
	if _start_face < 1e8:
		start_yaw = _start_face
	else:
		# face the roundabout lions so the landmark is in the opening view
		var to_lm := Vector2(lx, lz) - start_pos
		if to_lm.length() > 3.0:
			start_yaw = atan2(-to_lm.x, -to_lm.y)
	walker.place_at(start_pos, start_yaw)

func _dev_args() -> PackedStringArray:
	var out := PackedStringArray()
	if OS.has_feature("web"):
		var js := "(() => { const p = new URLSearchParams(location.search); let a = []; for (const [k, v] of p) a.push('--' + k + '=' + v); return a.join('\\n'); })()"
		var s = JavaScriptBridge.eval(js)
		if s is String:
			for line in (s as String).split("\n"):
				if line != "":
					out.append(line)
	for arg in OS.get_cmdline_user_args():
		out.append(arg)
	return out

# ------------------------------------------------------------------ drivable car + full map
func _setup_vehicle() -> void:
	vehicle = KVehicle.new()
	vehicle.name = "Vehicle"
	vehicle.map_data = map_data
	add_child(vehicle)
	var car := KModelLib.instantiate("res://assets/models/props/car_sedan_red.glb", true)
	if car != null:
		vehicle.setup_model(car)
	else:
		push_warning("Could not load car_sedan_red.glb")
	var p := Vector2(walker.position.x, walker.position.z)
	vehicle.place_at(_find_vehicle_spot(p, walker.yaw), walker.yaw)

func _find_vehicle_spot(p: Vector2, yaw: float) -> Vector2:
	var fwd := Vector2(-sin(yaw), -cos(yaw))
	var right := Vector2(cos(yaw), -sin(yaw))
	for cand in [p + right * 3.0, p - right * 3.0, p - fwd * 4.5, p + fwd * 5.0, p]:
		if map_data.can_walk(cand.x, cand.y):
			return cand
	return p

func _player_pos_2d() -> Vector2:
	if vehicle != null and vehicle.driving:
		return vehicle.pos
	return Vector2(walker.position.x, walker.position.z)

func _player_yaw() -> float:
	if vehicle != null and vehicle.driving:
		return vehicle.yaw
	return walker.yaw

func toggle_vehicle() -> void:
	if vehicle == null or walker == null:
		return
	if not vehicle.driving:
		var p := Vector2(walker.position.x, walker.position.z)
		vehicle.place_at(_find_vehicle_spot(p, walker.yaw), walker.yaw)
		vehicle.driving = true
		if walker.body != null:
			walker.body.visible = false
		cam_yaw_offset = 0.0
		cam_pitch = 0.24
		if hud != null:
			hud.set_vehicle_label(true)
			hud.show_message("បើកឡាន · Driving — joystick = ចង្កូត/បន្ត", 2.5)
	else:
		_leave_vehicle()
		if hud != null:
			hud.show_message("ចុះពីឡាន · On foot", 2.0)

func _leave_vehicle() -> void:
	if vehicle == null or not vehicle.driving:
		return
	vehicle.driving = false
	vehicle.speed = 0.0
	var fwd := Vector2(-sin(vehicle.yaw), -cos(vehicle.yaw))
	var right := Vector2(cos(vehicle.yaw), -sin(vehicle.yaw))
	var exitp := vehicle.pos
	for cand in [vehicle.pos + right * 2.2, vehicle.pos - right * 2.2, vehicle.pos - fwd * 3.4, vehicle.pos + fwd * 3.4]:
		if map_data.can_walk(cand.x, cand.y):
			exitp = cand
			break
	walker.place_at(exitp, vehicle.yaw)
	if walker.body != null:
		walker.body.visible = true
	cam_pitch = 0.14
	cam_yaw_offset = 0.0
	if hud != null:
		hud.set_vehicle_label(false)

func toggle_full_map() -> void:
	if hud == null or hud.full_map == null:
		return
	if hud.full_map.visible:
		hud.full_map.close()
		return
	if hud.touch != null:
		hud.touch.reset()
	hud.full_map.on_pick = _on_full_map_pick
	hud.full_map.open(_player_pos_2d(), _player_yaw(), route_points, active_dest, hud.dest_index)

func _on_full_map_pick(idx: int) -> void:
	if hud == null or hud.full_map == null:
		return
	hud.select_dest(idx)
	var d: Dictionary = hud.current_dest()
	hud.full_map.close()
	if not d.is_empty():
		hud.show_message("គោលដៅ · " + str(d.get("name", "")), 2.5)

func _setup_route_visuals() -> void:
	route_mat = StandardMaterial3D.new()
	route_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	route_mat.albedo_color = Color(0.14, 0.88, 1.0, 0.86)
	route_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	route_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	route_mat.no_depth_test = false
	route_mat.render_priority = 3
	route_line = MeshInstance3D.new()
	route_line.name = "RouteLine"
	route_line.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	route_line.extra_cull_margin = 120.0
	route_line.material_override = route_mat
	route_line.visible = false
	add_child(route_line)

	var cm := CylinderMesh.new()
	cm.top_radius = 1.6
	cm.bottom_radius = 1.6
	cm.height = 110.0
	cm.radial_segments = 12
	cm.rings = 1
	var bmat := StandardMaterial3D.new()
	bmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bmat.albedo_color = Color(1.0, 0.58, 0.16, 0.34)
	bmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	bmat.no_depth_test = false
	beacon = MeshInstance3D.new()
	beacon.name = "DestBeacon"
	beacon.mesh = cm
	beacon.material_override = bmat
	beacon.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	beacon.visible = false
	add_child(beacon)

func _clear_route_mesh() -> void:
	if route_line != null:
		route_line.mesh = null
		route_line.visible = false

func _build_route_mesh(pts: PackedVector2Array) -> void:
	_clear_route_mesh()
	if pts.size() < 2 or route_line == null:
		return
	var samples: Array = []
	for i in range(pts.size() - 1):
		var a := pts[i]
		var b := pts[i + 1]
		var seg := a.distance_to(b)
		if seg < 0.01:
			continue
		var n := maxi(1, int(ceil(seg / 9.0)))
		for k in range(n):
			samples.append(a.lerp(b, float(k) / float(n)))
	samples.append(pts[pts.size() - 1])
	if samples.size() < 2:
		return
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var hw := 0.9
	for i in range(samples.size() - 1):
		var a2: Vector2 = samples[i]
		var b2: Vector2 = samples[i + 1]
		var d := b2 - a2
		if d.length() < 0.01:
			continue
		var side := Vector2(-d.y, d.x).normalized() * hw
		var p0 := Vector2(a2.x - side.x, a2.y - side.y)
		var p1 := Vector2(a2.x + side.x, a2.y + side.y)
		var p2 := Vector2(b2.x + side.x, b2.y + side.y)
		var p3 := Vector2(b2.x - side.x, b2.y - side.y)
		var v0 := Vector3(p0.x, map_data.ground_y(p0.x, p0.y) + 0.55, p0.y)
		var v1 := Vector3(p1.x, map_data.ground_y(p1.x, p1.y) + 0.55, p1.y)
		var v2 := Vector3(p2.x, map_data.ground_y(p2.x, p2.y) + 0.55, p2.y)
		var v3 := Vector3(p3.x, map_data.ground_y(p3.x, p3.y) + 0.55, p3.y)
		for tri in [[v0, v1, v2], [v0, v2, v3]]:
			for v in tri:
				verts.append(v)
				norms.append(Vector3.UP)
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	route_line.mesh = mesh
	route_line.visible = true

# ------------------------------------------------------------------ navigation
func _dest_pos_by_name(nm: String) -> Vector2:
	for d in dest_specs:
		if str(d["name"]) == nm:
			return d["pos"]
	return Vector2.INF

func start_navigation(dest_idx: int = -1) -> void:
	if dest_idx < 0 and hud != null:
		dest_idx = hud.dest_index
	if dest_idx < 0 or dest_idx >= dest_specs.size():
		return
	var d: Dictionary = dest_specs[dest_idx]
	var to_pos: Vector2 = d["pos"]
	var from_pos := _player_pos_2d()
	var path := navigation.find_path(from_pos, to_pos, 520.0)
	if path.is_empty():
		stop_navigation()
		hud.show_message("រកផ្លូវមិនបាន · No road route found", 3.5)
		return
	active_dest = to_pos
	active_dest_name = str(d.get("name", ""))
	_arrived = false
	route_points = PackedVector2Array()
	route_points.append(from_pos)
	for p in path:
		route_points.append(p)
	if route_points[route_points.size() - 1].distance_to(to_pos) > 2.0:
		route_points.append(to_pos)
	_build_route_mesh(route_points)
	if beacon != null:
		beacon.position = Vector3(to_pos.x, map_data.ground_y(to_pos.x, to_pos.y) + 55.0, to_pos.y)
		beacon.visible = true
	hud.show_message("ចាប់ផ្តើមដំណើរ · Route ready (%s)" % _fmt_dist(KNavigation.path_length(path)), 2.8)

func stop_navigation() -> void:
	active_dest = Vector2.INF
	active_dest_name = ""
	route_points = PackedVector2Array()
	_clear_route_mesh()
	if beacon != null:
		beacon.visible = false

func on_dest_changed() -> void:
	stop_navigation()

func _fmt_dist(m: float) -> String:
	if m >= 1000.0:
		return "%.1f km" % (m / 1000.0)
	return "%d m" % int(round(m))

# ------------------------------------------------------------------ per-frame
func _process(delta: float) -> void:
	if _smoke_running:
		return
	if walker == null or hud == null:
		return
	var map_open := hud.full_map != null and hud.full_map.visible
	var t: KTouchControls = hud.touch
	var mv := Vector2.ZERO
	if not map_open:
		mv = t.joy if t != null else Vector2.ZERO
		if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
			mv.y -= 1.0
		if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
			mv.y += 1.0
		if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
			mv.x -= 1.0
		if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
			mv.x += 1.0
	mv = mv.limit_length(1.0)
	var sprint := (not map_open) and ((t != null and t.sprint_held) or Input.is_key_pressed(KEY_SHIFT))
	var driving := vehicle != null and vehicle.driving
	if driving:
		vehicle.step(delta, -mv.y, mv.x, sprint)
		walker.position = vehicle.position
		walker.yaw = vehicle.yaw
		walker.rotation.y = vehicle.yaw
		walker.moving = false
		walker.current_speed = 0.0
		if walker.body != null:
			walker.body.visible = false
	else:
		var cam_yaw := walker.yaw + cam_yaw_offset
		walker.step_physics(delta, mv, sprint, cam_yaw)
	if npc_manager != null:
		npc_manager.update(delta, walker.position)
	if _look_index == -99:
		var rate := 1.9 if (walker.moving or (driving and absf(vehicle.speed) > 2.0)) else 0.18
		cam_yaw_offset = lerp_angle(cam_yaw_offset, 0.0, clampf(delta * rate, 0.0, 1.0))
	_update_camera(delta)

	if active_dest != Vector2.INF:
		var wp := _player_pos_2d()
		var dist := wp.distance_to(active_dest)
		if dist < 28.0:
			hud.set_dist_text("ដល់ហើយ! · Arrived")
			if not _arrived:
				_arrived = true
				hud.show_message("ដល់ហើយ! Arrived: " + active_dest_name, 4.0)
				route_points = PackedVector2Array()
				_clear_route_mesh()
				if beacon != null:
					beacon.visible = false
				active_dest = Vector2.INF
		else:
			hud.set_dist_text("ឆ្ពោះទៅ · ចម្ងាយ %s" % _fmt_dist(dist))
	if beacon != null and beacon.visible:
		var sc := 1.0 + 0.12 * sin(float(Time.get_ticks_msec()) * 0.004)
		beacon.scale = Vector3(sc, 1.0, sc)

	if _quality_grace > 0.0:
		_quality_grace -= delta
	_fps_timer += delta
	_fps_frames += 1
	if _fps_timer >= 2.0:
		_fps = float(_fps_frames) / _fps_timer
		_fps_timer = 0.0
		_fps_frames = 0
		_auto_adjust_quality()

	var speed_txt := ""
	if driving:
		speed_txt = "%d km/h" % int(round(vehicle.kmh()))
	hud.update_hud(_player_pos_2d(), _player_yaw(), route_points, active_dest,
		int(round(_fps)), _quality_text(), speed_txt)

func _update_camera(delta: float, snap: bool = false) -> void:
	if walker == null or camera == null:
		return
	var driving := vehicle != null and vehicle.driving
	var focus := vehicle.position if driving else walker.position
	var cy := _player_yaw() + cam_yaw_offset
	var cp := cos(cam_pitch)
	var dist := cam_distance
	if driving:
		dist = 11.5 + 1.5 * clampf(absf(vehicle.speed) / KVehicle.MAX_SPEED, 0.0, 1.0)
	var offset := Vector3(sin(cy) * cp, sin(cam_pitch), cos(cy) * cp) * dist
	# slight over-the-shoulder framing: the explorer sits left of screen centre
	var right := Vector3(cos(cy), 0.0, -sin(cy))
	var fwd := Vector3(-sin(cy), 0.0, -cos(cy))
	var shoulder := right * (0.0 if driving else 0.75)
	var target := focus + offset + Vector3(0.0, 1.9 if driving else 1.6, 0.0) + shoulder
	var gy := map_data.ground_y(target.x, target.z) + 0.45
	if target.y < gy:
		target.y = gy
	if snap or camera.position.distance_squared_to(target) > 2500000.0:
		camera.position = target
	else:
		camera.position = camera.position.lerp(target, 1.0 - exp(-delta * 7.0))
	var look := focus + Vector3(0.0, 1.3 if driving else 1.42, 0.0) + shoulder + fwd * (4.0 if driving else 2.4)
	camera.look_at(look, Vector3.UP)

func _unhandled_input(event: InputEvent) -> void:
	if _smoke_running:
		return
	if event is InputEventScreenTouch:
		if event.pressed:
			if _look_index == -99:
				_look_index = event.index
				_look_last = event.position
		elif event.index == _look_index:
			_look_index = -99
	elif event is InputEventScreenDrag:
		if event.index == _look_index:
			var d: Vector2 = event.position - _look_last
			_look_last = event.position
			cam_yaw_offset -= d.x * 0.006
			cam_pitch = clampf(cam_pitch + d.y * 0.004, -0.05, 0.95)
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				if _look_index == -99:
					_look_index = 0
					_look_last = event.position
			elif _look_index == 0:
				_look_index = -99
		elif event.button_index == MOUSE_BUTTON_WHEEL_UP and event.pressed:
			cam_distance = clampf(cam_distance - 0.7, 4.2, 14.0)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and event.pressed:
			cam_distance = clampf(cam_distance + 0.7, 4.2, 14.0)
	elif event is InputEventMouseMotion:
		if _look_index == 0:
			var d2: Vector2 = event.position - _look_last
			_look_last = event.position
			cam_yaw_offset -= d2.x * 0.006
			cam_pitch = clampf(cam_pitch + d2.y * 0.004, -0.05, 0.95)
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_T:
				toggle_time()
			KEY_Q:
				toggle_quality()
			KEY_M:
				toggle_full_map()
			KEY_E, KEY_F:
				toggle_vehicle()
			KEY_ESCAPE:
				if hud != null and hud.full_map != null and hud.full_map.visible:
					hud.full_map.close()
			KEY_R:
				_reset_player()
			KEY_1, KEY_2, KEY_3, KEY_4:
				_time_index = int(event.keycode - KEY_1) % TIME_PRESETS.size()
				var p: Dictionary = TIME_PRESETS[_time_index]
				set_time(float(p["hour"]))
				hud.set_time_label(str(p["label"]))

func _reset_player() -> void:
	if vehicle != null and vehicle.driving:
		_leave_vehicle()
	_setup_player_position_only()
	stop_navigation()
	hud.show_message("ត្រឡប់ទៅចំណុចចាប់ផ្តើម · Back to start", 2.2)

func _setup_player_position_only() -> void:
	var lx := -1790.0
	var lz := 1588.0
	for lm in landmarks:
		if str(lm.get("name", "")) == START_LANDMARK:
			lx = float(lm["x"])
			lz = float(lm["z"])
	var info := map_data.nearest_road_point(lx, lz, 90.0)
	var pos := Vector2(lx, lz)
	var dir := Vector2(0.0, -1.0)
	if not info.is_empty():
		pos = info["pos"]
		dir = info["dir"]
	walker.place_at(pos, atan2(-dir.x, -dir.y))
	cam_yaw_offset = 0.0
	_update_camera(1.0 / 60.0, true)

# ------------------------------------------------------------------ smoke test (headless CI check)
func _run_smoke_test() -> void:
	var fails: Array = []
	var notes: Array = []
	var tree := get_tree()
	tree.create_timer(30.0).timeout.connect(func() -> void:
		print("SMOKE_TEST_TIMEOUT")
		tree.quit(2))
	# --- map data
	_check(map_data.roads.size() > 5000, "roads count %d" % map_data.roads.size(), fails, notes)
	_check(map_data.buildings.size() > 2500, "buildings count %d" % map_data.buildings.size(), fails, notes)
	_check(map_data.grid_n == 193 and map_data.heights.size() == 193 * 193, "DEM grid %d" % map_data.grid_n, fails, notes)
	_check(map_data.beaches.size() >= 30 and map_data.waters.size() >= 40, "beaches %d waters %d" % [map_data.beaches.size(), map_data.waters.size()], fails, notes)
	var lions := Vector2(-1789.97, 1587.84)
	var h_gl := map_data.ground_y(lions.x, lions.y)
	_check(h_gl > 9.0 and h_gl < 18.0, "Golden Lions ground %.1f m" % h_gl, fails, notes)
	var wat_leu := Vector2(-1855.0, -1083.0)
	var h_wl := map_data.height_at(wat_leu.x, wat_leu.y)
	_check(h_wl > 50.0, "Wat Leu hill height %.1f m" % h_wl, fails, notes)
	_check(map_data.height_at(-13140.0, 2764.0) < 0.5, "sea point height %.2f" % map_data.height_at(-13140.0, 2764.0), fails, notes)
	var sea_blocked := not map_data.can_walk(-13140.0, 2764.0)
	_check(sea_blocked, "walker blocked in sea", fails, notes)
	if map_data.buildings.size() > 0:
		var b0: Dictionary = map_data.buildings[0]
		_check(map_data.is_inside_building(b0["cx"], b0["cz"]), "building collision works", fails, notes)

	# --- world nodes
	_check(world.terrain_nodes.size() == 26, "terrain chunks %d" % world.terrain_nodes.size(), fails, notes)
	_check(world.city_nodes.size() >= 128, "city chunks %d" % world.city_nodes.size(), fails, notes)
	_check(world.prop_nodes.size() >= 20, "prop multimeshes %d" % world.prop_nodes.size(), fails, notes)
	var prop_total := 0
	for pn in world.prop_nodes:
		prop_total += (pn as MultiMeshInstance3D).multimesh.instance_count
	_check(prop_total >= 1500, "prop instances %d" % prop_total, fails, notes)
	_check(world.ocean != null and world.ocean_mat != null, "ocean plane + shader", fails, notes)
	notes.append("props %d models, ocean mat shader=%s" % [prop_total, str(world.ocean_mat.shader != null)])

	# --- landmarks + destinations
	_check(landmark_builder.placed.size() == 32, "landmarks placed %d" % landmark_builder.placed.size(), fails, notes)
	_check(dest_specs.size() == 30, "destinations %d" % dest_specs.size(), fails, notes)
	_check(landmark_builder.name_labels.size() >= 30, "real OSM building name labels %d" % landmark_builder.name_labels.size(), fails, notes)

	# --- NPC pedestrians (C++ road-sample routes) + C++ detail models
	_check(npc_manager != null and npc_manager.npcs.size() >= 24, "npc pedestrians %d" % (npc_manager.npcs.size() if npc_manager != null else 0), fails, notes)
	if npc_manager != null and npc_manager.npcs.size() > 0:
		npc_manager.update(0.5, walker.position)
		var npc_finite := true
		var npc_limb_ok := false
		for rec in npc_manager.npcs:
			var nn: Node3D = rec["node"]
			if not is_finite(nn.position.x) or not is_finite(nn.position.y) or not is_finite(nn.position.z):
				npc_finite = false
			if (rec["limbs"] as Dictionary).size() >= 4:
				npc_limb_ok = true
		_check(npc_finite, "npc positions finite", fails, notes)
		_check(npc_limb_ok, "npc limbs articulated", fails, notes)
	for pth in ["res://assets/models/character/npc_a.glb", "res://assets/models/props/weapon_pistol.glb",
			"res://assets/models/props/weapon_rifle.glb", "res://assets/models/props/shop_awning.glb",
			"res://assets/models/props/shop_sign.glb", "res://assets/models/props/roof_ac_unit.glb"]:
		_check(ResourceLoader.exists(pth), "resource exists " + pth, fails, notes)

	# --- materials / shaders
	_check(KMaterialLibrary.mats.size() >= 40, "library materials %d" % KMaterialLibrary.mats.size(), fails, notes)
	_check(KMaterialLibrary.mats.get("terrain") is ShaderMaterial, "terrain shader material", fails, notes)
	_check(KMaterialLibrary.mats.get("glass_tower") is ShaderMaterial, "glass tower shader material", fails, notes)
	_check(KMaterialLibrary.mats.get("palm_leaf") is ShaderMaterial, "foliage shader material", fails, notes)
	_check(KMaterialLibrary.mats.get("asphalt") is StandardMaterial3D, "asphalt material", fails, notes)
	notes.append("unknown material names: " + str(KMaterialLibrary.unknown_names.keys()))

	# --- navigation routes
	_check(navigation.nodes.size() > 5000, "nav nodes %d" % navigation.nodes.size(), fails, notes)
	_check(navigation.edge_count > 5000, "nav edges %d" % navigation.edge_count, fails, notes)
	var from_pos := Vector2(walker.position.x, walker.position.z)
	var route_names: Array = [
		"Kbal Chhay Waterfall", "Ream National Park", "Sihanoukville International Airport",
		"Otres Beach", "Wat Leu", "Phsar Leu Market", "Sihanoukville Railway Station",
		"Sokha Beach", "Serendipity Beach", "Victory Hill", "Sihanoukville Autonomous Port",
	]
	var ok_routes := 0
	var route_report: Array = []
	for rn in route_names:
		var to_pos := _dest_pos_by_name(str(rn))
		if to_pos == Vector2.INF:
			continue
		var path := navigation.find_path(from_pos, to_pos, 520.0)
		var plen := KNavigation.path_length(path)
		var straight := from_pos.distance_to(to_pos)
		var ok := path.size() >= 2 and plen >= straight * 0.85 and plen < 90000.0
		if ok:
			ok_routes += 1
		route_report.append("%s: %s pts=%d len=%.0fm straight=%.0fm" % [str(rn), "OK" if ok else "FAIL", path.size(), plen, straight])
	_check(ok_routes >= route_names.size() - 1, "routes reachable %d/%d" % [ok_routes, route_names.size()], fails, notes)
	for rr in route_report:
		notes.append("route " + str(rr))

	# --- route visuals / navigation flow
	var kc_idx := -1
	for i in range(dest_specs.size()):
		if str(dest_specs[i]["name"]) == "Kbal Chhay Waterfall":
			kc_idx = i
	if kc_idx >= 0:
		start_navigation(kc_idx)
		_check(active_dest != Vector2.INF and route_points.size() >= 2 and route_line != null and route_line.mesh != null,
			"start_navigation builds route line", fails, notes)
		_check(beacon != null and beacon.visible, "destination beacon visible", fails, notes)
		stop_navigation()
		_check(active_dest == Vector2.INF and route_points.size() == 0, "stop_navigation clears route", fails, notes)

	# --- walker movement
	walker.place_at(from_pos, walker.yaw)
	var p_before := Vector2(walker.position.x, walker.position.z)
	for i in range(45):
		walker.step_physics(1.0 / 30.0, Vector2(0.0, -1.0), false, walker.yaw)
	var p_after := Vector2(walker.position.x, walker.position.z)
	var moved := p_before.distance_to(p_after)
	_check(moved > 1.2, "walker moved %.2f m in 1.5 s" % moved, fails, notes)
	_check(absf(walker.position.y - map_data.ground_y(walker.position.x, walker.position.z)) < 0.35, "walker follows terrain y=%.2f" % walker.position.y, fails, notes)
	var limb_moved := false
	for nm in ["LegL", "LegR", "ArmL", "ArmR"]:
		if walker._limbs.has(nm):
			var ln: Node3D = walker._limbs[nm]
			if absf(ln.rotation.x) > 0.001:
				limb_moved = true
	_check(limb_moved, "walk animation drives limb nodes", fails, notes)
	walker.place_at(p_before, walker.yaw)
	_update_camera(1.0 / 30.0, true)

	# --- camera
	var cp := camera.position
	_check(is_finite(cp.x) and is_finite(cp.y) and is_finite(cp.z), "camera position finite", fails, notes)
	var cd := Vector2(cp.x, cp.z).distance_to(p_after)
	_check(cd > 2.0 and cd < 20.0, "camera follow distance %.1f m" % cd, fails, notes)

	# --- drivable car
	_check(vehicle != null and vehicle.body != null, "drivable car model loaded", fails, notes)
	if vehicle != null and vehicle.body != null:
		var start_info := map_data.nearest_road_point(-1789.97, 1587.84, 90.0)
		var start_pt: Vector2 = start_info["pos"]
		var start_d: Vector2 = start_info["dir"]
		var car_yaw := atan2(-start_d.x, -start_d.y)
		vehicle.driving = true
		vehicle.place_at(start_pt, car_yaw)
		for i in range(60):
			vehicle.step(1.0 / 30.0, 1.0, 0.0, false)
		var car_pos := vehicle.pos
		_check(start_pt.distance_to(car_pos) > 8.0, "car drives %.1f m in 2 s (%.0f km/h)" % [start_pt.distance_to(car_pos), vehicle.kmh()], fails, notes)
		_check(is_finite(car_pos.x) and is_finite(car_pos.y) and is_finite(vehicle.position.y), "car position finite", fails, notes)
		_check(absf(vehicle.position.y - map_data.ground_y(car_pos.x, car_pos.y)) < 1.2, "car follows terrain (y=%.2f)" % vehicle.position.y, fails, notes)
		var yaw_before := vehicle.yaw
		for i in range(40):
			vehicle.step(1.0 / 30.0, 1.0, 1.0, false)
		_check(absf(angle_difference(yaw_before, vehicle.yaw)) > 0.05, "car steering turns %.2f rad" % absf(angle_difference(yaw_before, vehicle.yaw)), fails, notes)
		var sea_pt := Vector2(-13140.0, 2764.0)
		vehicle.place_at(sea_pt, 0.0)
		for i in range(20):
			vehicle.step(1.0 / 30.0, 1.0, 0.0, false)
		_check(vehicle.pos.distance_to(sea_pt) < 0.05, "car blocked in sea", fails, notes)
		# enter / exit flow through main
		vehicle.driving = false
		walker.place_at(p_before, walker.yaw)
		toggle_vehicle()
		_check(vehicle.driving and not walker.body.visible, "toggle_vehicle enters car", fails, notes)
		_check(vehicle.pos.distance_to(p_before) < 8.0, "car appears next to the player (%.1f m)" % vehicle.pos.distance_to(p_before), fails, notes)
		var vp_before := vehicle.position
		for i in range(30):
			vehicle.step(1.0 / 30.0, 1.0, 0.0, false)
		_check(vehicle.position.distance_to(vp_before) > 2.0, "car moves while driving", fails, notes)
		toggle_vehicle()
		_check(not vehicle.driving and walker.body.visible, "toggle_vehicle exits car", fails, notes)
		_check(map_data.can_walk(walker.position.x, walker.position.z), "walker exits on walkable ground", fails, notes)
		walker.place_at(p_before, walker.yaw)
		vehicle.place_at(start_pt, car_yaw)
		_update_camera(1.0 / 30.0, true)

	# --- full map overlay
	_check(hud.full_map != null and hud.full_map._map_tex != null, "full map overview texture loaded", fails, notes)
	toggle_full_map()
	_check(hud.full_map.visible, "tap MAP opens full map", fails, notes)
	var fm_area := hud.full_map._map_area()
	_check(fm_area.size.x > 100.0 and fm_area.size.y > 100.0, "full map area %.0f x %.0f" % [fm_area.size.x, fm_area.size.y], fails, notes)
	hud.full_map._zoom_at(2.0, fm_area.get_center())
	_check(hud.full_map._zoom > 1.9, "full map zoom works (x%.1f)" % hud.full_map._zoom, fails, notes)
	_on_full_map_pick(3)
	_check(hud.dest_index == 3 and not hud.full_map.visible, "tapping a destination dot picks it and closes the map", fails, notes)
	toggle_full_map()
	_check(hud.full_map.visible, "full map reopens", fails, notes)
	toggle_full_map()
	_check(not hud.full_map.visible, "MAP toggles the full map closed", fails, notes)

	# --- day / night
	set_time(21.0)
	_check(is_night(), "night mode active at 21:00", fails, notes)
	set_time(15.5)
	_check(not is_night(), "day mode active at 15:30", fails, notes)

	# --- quality switching
	_check(not _quality_low and _quality_text() == "ខ្ពស់ High", "default quality is High (%s)" % _quality_text(), fails, notes)
	_set_quality(true)
	_check(world._city_range < 1300.0, "low quality culls city range %.0f" % world._city_range, fails, notes)
	_check(get_viewport().msaa_3d == Viewport.MSAA_DISABLED, "low quality disables MSAA", fails, notes)
	_set_quality(false)
	_check(world._city_range > 1400.0, "high quality restores city range %.0f" % world._city_range, fails, notes)
	_check(get_viewport().msaa_3d == Viewport.MSAA_2X, "high quality enables MSAA 2x", fails, notes)
	_check(sun.shadow_enabled and sun.directional_shadow_max_distance > 150.0, "high quality sun shadows %.0f m" % sun.directional_shadow_max_distance, fails, notes)
	# auto-quality must not flip-flop: High -> Low only after 2 slow windows, one automatic
	# retry when Low is fast, and if High is slow again Low stays for good
	_quality_manual = false
	_auto_restores_left = 1
	_strikes_low_fps = 0
	_strikes_high_fps = 0
	_quality_grace = 0.0
	_set_quality(false)
	_fps = 51.0
	_auto_adjust_quality()
	_auto_adjust_quality()
	_auto_adjust_quality()
	_check(not _quality_low, "healthy 51 FPS keeps High", fails, notes)
	_fps = 12.0
	_auto_adjust_quality()
	_auto_adjust_quality()
	_check(_quality_low, "auto quality drops to Low after 2 slow windows", fails, notes)
	_quality_grace = 0.0
	_fps = 51.0
	_auto_adjust_quality()
	_auto_adjust_quality()
	_auto_adjust_quality()
	_check(not _quality_low and _auto_restores_left == 0, "auto quality restores High once when Low is fast", fails, notes)
	_quality_grace = 0.0
	_fps = 12.0
	_auto_adjust_quality()
	_auto_adjust_quality()
	_check(_quality_low, "auto quality returns to Low when High is slow again", fails, notes)
	_quality_grace = 0.0
	_fps = 55.0
	_strikes_high_fps = 0
	_auto_adjust_quality()
	_auto_adjust_quality()
	_auto_adjust_quality()
	_auto_adjust_quality()
	_check(_quality_low, "auto quality stops restoring after failed retry (no flip-flop)", fails, notes)
	toggle_quality()
	_check(not _quality_low and _quality_manual, "manual toggle selects High and locks auto", fails, notes)
	toggle_quality()
	_check(_quality_low and _quality_manual, "manual toggle selects Low and locks auto", fails, notes)
	toggle_quality()
	_check(not _quality_low, "manual toggle back to High", fails, notes)
	_quality_manual = false
	_quality_grace = 0.0
	_strikes_low_fps = 0
	_strikes_high_fps = 0

	# --- model resources loadable
	for pth in ["res://assets/models/character/explorer.glb", "res://assets/models/landmarks/golden_lions.glb",
			"res://assets/models/landmarks/airport.glb", "res://assets/models/props/palm_coconut_a.glb"]:
		_check(ResourceLoader.exists(pth), "resource exists " + pth, fails, notes)

	for n in notes:
		print("SMOKE: " + str(n))
	if fails.is_empty():
		print("SMOKE_TEST_PASS")
		get_tree().quit(0)
	else:
		for f in fails:
			push_error("SMOKE_FAIL: " + str(f))
			print("SMOKE_FAIL: " + str(f))
		print("SMOKE_TEST_FAIL")
		get_tree().quit(1)

func _check(cond: bool, msg: String, fails: Array, notes: Array) -> void:
	if cond:
		notes.append("ok  " + msg)
	else:
		fails.append(msg)
