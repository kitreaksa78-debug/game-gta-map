class_name KMaterialLibrary
extends RefCounted
## Shared PBR materials keyed by the material names written in the GLB files.
## Textures are the procedural PNG set in res://assets/textures.

static var mats: Dictionary = {}
static var built: bool = false
static var unknown_names: Dictionary = {}

static func tex(n: String) -> Texture2D:
	var p := "res://assets/textures/%s.png" % n
	if ResourceLoader.exists(p):
		return load(p) as Texture2D
	return null

static func _std(def: Dictionary) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.vertex_color_use_as_albedo = bool(def.get("vcol", true))
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	var t: String = str(def.get("tex", ""))
	if t != "":
		m.albedo_texture = tex(t)
	m.albedo_color = def.get("color", Color(1, 1, 1, 1))
	m.roughness = float(def.get("rough", 0.86))
	m.metallic = float(def.get("metal", 0.0))
	m.metallic_specular = float(def.get("spec", 0.42))
	var nt: String = str(def.get("normal", ""))
	if nt != "":
		m.normal_enabled = true
		m.normal_texture = tex(nt)
		m.normal_scale = float(def.get("nscale", 1.0))
	if def.has("emission"):
		m.emission_enabled = true
		m.emission = def["emission"]
		m.emission_energy_multiplier = float(def.get("emission_energy", 2.0))
	if bool(def.get("transparent", false)):
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	if bool(def.get("unshaded", false)):
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return m

static func _shader_mat(path: String, params: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(path) as Shader
	for k in params:
		m.set_shader_parameter(k, params[k])
	return m

static func _foliage(tex_name: String, wind: float, tint: Color = Color(1, 1, 1, 1)) -> ShaderMaterial:
	return _shader_mat("res://shaders/foliage.gdshader", {
		"albedo_tex": tex(tex_name), "wind": wind, "alpha_scissor": 0.4,
	})

static func _water(col: Color, rough: float, metal: float, nscale: float = 1.0, emission: float = 0.0) -> StandardMaterial3D:
	var m := _std({"color": col, "rough": rough, "metal": metal, "transparent": true, "vcol": true,
		"normal": "water_normal", "nscale": nscale, "spec": 0.7})
	m.albedo_color = col
	m.normal_texture = tex("water_normal")
	m.normal_enabled = true
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = Color(col.r, col.g, col.b)
		m.emission_energy_multiplier = emission
	return m

static func build() -> void:
	if built:
		return
	built = true
	# ---------------- terrain + ocean + glass shaders
	mats["terrain"] = _shader_mat("res://shaders/terrain.gdshader", {
		"sand_tex": tex("sand"), "grass_tex": tex("grass"), "rock_tex": tex("rock"),
		"forest_tex": tex("forest_floor"), "noise_tex": tex("water_noise"),
		"sand_nrm": tex("sand_normal"),
		"grass_nrm": tex("grass_normal"), "rock_nrm": tex("rock_normal"),
	})
	mats["glass_tower"] = _shader_mat("res://shaders/glass_tower.gdshader", {
		"day_tex": tex("glass_tower"), "night_tex": tex("glass_tower_night"),
		"nrm_tex": tex("glass_tower_normal"), "night": 0.0,
	})

	# ---------------- textured architecture / ground materials
	var textured := {
		"asphalt": ["asphalt", "asphalt_normal", 0.9, 0.0, 1.0],
		"sidewalk": ["sidewalk", "sidewalk_normal", 0.9, 0.0, 1.0],
		"sand": ["sand", "sand_normal", 0.92, 0.0, 1.0],
		"concrete": ["concrete", "concrete_normal", 0.9, 0.0, 1.0],
		"roof_concrete": ["roof_concrete", "roof_concrete_normal", 0.9, 0.0, 1.0],
		"roof_metal": ["roof_metal", "roof_metal_normal", 0.55, 0.25, 0.55],
		"roof_tile": ["roof_tile", "roof_tile_normal", 0.85, 0.0, 1.0],
		"temple_roof": ["temple_roof", "roof_tile_normal", 0.8, 0.0, 1.0],
		"facade_residential": ["facade_residential", "facade_residential_normal", 0.9, 0.0, 1.0],
		"facade_shophouse": ["facade_shophouse", "facade_shophouse_normal", 0.9, 0.0, 1.0],
		"facade_hotel": ["facade_hotel", "facade_hotel_normal", 0.85, 0.05, 1.0],
		"facade_industrial": ["facade_industrial", "facade_industrial_normal", 0.88, 0.1, 1.0],
		"shopfront": ["shopfront", "shopfront_normal", 0.85, 0.0, 1.0],
		"rock": ["rock", "rock_normal", 0.95, 0.0, 1.0],
		"sandstone": ["sandstone", "sandstone_normal", 0.9, 0.0, 1.0],
		"bark": ["bark", "bark_normal", 0.95, 0.0, 1.0],
		"awning_stripes": ["awning_stripes", "", 0.9, 0.0, 1.0],
		"flag": ["flag_cambodia", "", 0.82, 0.0, 1.0],
		"lc_asphalt": ["asphalt", "asphalt_normal", 0.92, 0.0, 1.0],
		"lc_concrete": ["sidewalk", "sidewalk_normal", 0.9, 0.0, 1.0],
	}
	for k in textured:
		var d: Array = textured[k]
		mats[k] = _std({"tex": d[0], "normal": d[1], "rough": d[2], "metal": d[3], "nscale": d[4]})
	# tone the brightest wall textures down a little so sunlight does not wash them out
	for k in ["facade_residential", "facade_shophouse", "facade_hotel", "facade_industrial"]:
		(mats[k] as StandardMaterial3D).albedo_color = Color(0.78, 0.75, 0.70, 1.0)
	(mats["shopfront"] as StandardMaterial3D).albedo_color = Color(0.88, 0.85, 0.80, 1.0)
	(mats["sand"] as StandardMaterial3D).albedo_color = Color(1.05, 1.0, 0.93, 1.0)
	(mats["sand"] as StandardMaterial3D).roughness = 0.94
	(mats["sidewalk"] as StandardMaterial3D).albedo_color = Color(0.76, 0.75, 0.72, 1.0)
	(mats["lc_concrete"] as StandardMaterial3D).albedo_color = Color(0.76, 0.75, 0.72, 1.0)
	(mats["concrete"] as StandardMaterial3D).albedo_color = Color(0.84, 0.83, 0.80, 1.0)

	# ---------------- high-detail building additions (windows, doors, balconies, AC)
	mats["glass_window"] = _std({"color": Color(0.30, 0.42, 0.55, 0.75), "rough": 0.08, "metal": 0.4,
		"transparent": true, "vcol": false, "spec": 0.9})
	mats["glass_window"] .albedo_color = Color(0.32, 0.45, 0.58, 0.7)
	mats["glass_window"].metallic = 0.35
	mats["glass_window"].roughness = 0.06
	mats["window_frame"] = _std({"color": Color(0.22, 0.23, 0.25, 1.0), "rough": 0.45, "metal": 0.65, "vcol": false, "spec": 0.5})
	mats["door_wood"] = _std({"color": Color(0.38, 0.26, 0.16, 1.0), "rough": 0.72, "metal": 0.0, "vcol": false, "spec": 0.35})
	mats["door_metal"] = _std({"color": Color(0.42, 0.44, 0.46, 1.0), "rough": 0.38, "metal": 0.55, "vcol": false, "spec": 0.6})
	mats["balcony_concrete"] = _std({"color": Color(0.72, 0.70, 0.66, 1.0), "rough": 0.85, "metal": 0.0, "vcol": false, "spec": 0.3})
	mats["balcony_rail"] = _std({"color": Color(0.55, 0.56, 0.58, 1.0), "rough": 0.4, "metal": 0.5, "vcol": false, "spec": 0.5})
	mats["ac_unit"] = _std({"color": Color(0.88, 0.89, 0.90, 1.0), "rough": 0.55, "metal": 0.15, "vcol": false, "spec": 0.4})
	mats["window_sill"] = _std({"color": Color(0.62, 0.60, 0.56, 1.0), "rough": 0.8, "metal": 0.0, "vcol": false, "spec": 0.3})
	mats["shop_door_glass"] = _std({"color": Color(0.40, 0.50, 0.60, 0.55), "rough": 0.1, "metal": 0.2, "transparent": true, "vcol": false, "spec": 0.85})
	mats["lc_pitch"] = _std({"tex": "grass", "normal": "grass_normal", "rough": 0.9, "color": Color(0.82, 1.0, 0.74, 1.0)})

	# road paint + painted metal (flat colours, vertex colour still applies)
	mats["road_mark_white"] = _std({"color": Color(0.93, 0.93, 0.9, 1.0), "rough": 0.82, "spec": 0.3})
	mats["road_mark_yellow"] = _std({"color": Color(0.96, 0.77, 0.13, 1.0), "rough": 0.82, "spec": 0.3})
	mats["metal_light"] = _std({"color": Color(0.76, 0.78, 0.8, 1.0), "rough": 0.42, "metal": 0.5})
	mats["metal_grey"] = _std({"color": Color(0.55, 0.57, 0.6, 1.0), "rough": 0.45, "metal": 0.45})
	mats["metal_dark"] = _std({"color": Color(0.22, 0.24, 0.27, 1.0), "rough": 0.45, "metal": 0.4})
	mats["gold"] = _std({"color": Color(1.0, 0.78, 0.26, 1.0), "rough": 0.26, "metal": 0.85, "spec": 0.85})
	mats["gold_dark"] = _std({"color": Color(0.66, 0.46, 0.12, 1.0), "rough": 0.32, "metal": 0.8, "spec": 0.8})
	mats["wood"] = _std({"color": Color(0.48, 0.32, 0.19, 1.0), "rough": 0.85})
	mats["wood_dark"] = _std({"color": Color(0.26, 0.17, 0.11, 1.0), "rough": 0.88})
	mats["bamboo"] = _std({"color": Color(0.72, 0.6, 0.36, 1.0), "rough": 0.8})
	mats["thatch"] = _std({"color": Color(0.68, 0.58, 0.36, 1.0), "rough": 0.95})
	mats["marble"] = _std({"color": Color(0.9, 0.89, 0.85, 1.0), "rough": 0.35, "spec": 0.5})

	# ---------------- vehicles (Blender-authored GLB models: tools/blender/build_vehicles.py)
	var car_mats := {
		"car_paint_white": [Color(0.92, 0.92, 0.90), 0.35, 0.28],
		"car_paint_red": [Color(0.72, 0.07, 0.06), 0.40, 0.26],
		"car_paint_silver": [Color(0.62, 0.64, 0.67), 0.75, 0.30],
		"car_paint_blue": [Color(0.07, 0.21, 0.55), 0.40, 0.26],
		"car_paint_black": [Color(0.035, 0.035, 0.04), 0.45, 0.24],
		"car_paint_yellow": [Color(0.93, 0.70, 0.08), 0.40, 0.28],
		"car_glass": [Color(0.03, 0.05, 0.08), 0.55, 0.06],
		"car_tire": [Color(0.04, 0.04, 0.043), 0.0, 0.92],
		"car_chrome": [Color(0.82, 0.84, 0.87), 0.95, 0.14],
		"car_trim": [Color(0.075, 0.075, 0.08), 0.0, 0.62],
		"plate_white": [Color(0.92, 0.92, 0.88), 0.0, 0.5],
		"tuk_canopy_red": [Color(0.72, 0.10, 0.09), 0.0, 0.75],
		"tuk_canopy_blue": [Color(0.08, 0.28, 0.62), 0.0, 0.75],
		"seat_dark": [Color(0.11, 0.095, 0.08), 0.0, 0.8],
	}
	for k in car_mats:
		var cd: Array = car_mats[k]
		mats[k] = _std({"color": cd[0], "metal": cd[1], "rough": cd[2], "vcol": false, "spec": 0.6})
	mats["car_light_front"] = _std({"color": Color(0.95, 0.94, 0.86), "rough": 0.15, "vcol": false,
		"emission": Color(1.0, 0.95, 0.82), "emission_energy": 1.4})
	mats["car_light_rear"] = _std({"color": Color(0.6, 0.04, 0.03), "rough": 0.2, "vcol": false,
		"emission": Color(1.0, 0.08, 0.05), "emission_energy": 1.6})

	# ---------------- water
	mats["water_inland"] = _water(Color(0.14, 0.4, 0.4, 0.88), 0.06, 0.2)
	mats["water"] = _water(Color(0.1, 0.34, 0.42, 0.9), 0.06, 0.2)
	mats["water_pool"] = _water(Color(0.2, 0.66, 0.74, 0.85), 0.05, 0.15)
	mats["waterfall"] = _water(Color(0.9, 0.95, 0.98, 0.82), 0.2, 0.0, 2.0, 0.35)

	# ---------------- foliage (shader: alpha-tested cards + wind)
	mats["palm_leaf"] = _foliage("palm_frond", 0.07)
	mats["tree_leaf"] = _foliage("tree_leaf", 0.045)
	mats["bush_leaf"] = _foliage("tree_leaf", 0.035)
	mats["banana_leaf"] = _foliage("banana_leaf", 0.09)

static func get_material(name: String, orig: Material = null) -> Material:
	if mats.has(name):
		return mats[name]
	if not unknown_names.has(name):
		unknown_names[name] = true
	# fallback: copy colour / metallic / roughness from the imported GLB material
	var m := StandardMaterial3D.new()
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.vertex_color_use_as_albedo = true
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	m.roughness = 0.78
	m.metallic_specular = 0.42
	if orig is StandardMaterial3D:
		var o := orig as StandardMaterial3D
		m.albedo_color = o.albedo_color
		m.roughness = maxf(o.roughness, 0.3)
		m.metallic = o.metallic
		m.metallic_specular = 0.45
		if o.albedo_texture != null:
			m.albedo_texture = o.albedo_texture
		if o.emission_enabled:
			m.emission_enabled = true
			m.emission = o.emission
			m.emission_energy_multiplier = o.emission_energy_multiplier
	if name.begins_with("emissive"):
		var c := m.albedo_color
		m.emission_enabled = true
		m.emission = Color(c.r, c.g, c.b)
		m.emission_energy_multiplier = 2.6
		m.albedo_color = Color(c.r * 0.75, c.g * 0.75, c.b * 0.75, 1.0)
	mats[name] = m
	return m

static func set_env(night: float, sunset: float, sun_dir: Vector3, sun_color: Color, sky_top: Color, sky_horizon: Color) -> void:
	for k in mats:
		var m: Material = mats[k]
		if m is ShaderMaterial:
			var sm := m as ShaderMaterial
			if sm.shader != null and sm.shader.resource_path.ends_with("glass_tower.gdshader"):
				sm.set_shader_parameter("night", night)
				sm.set_shader_parameter("sunset", sunset)
				sm.set_shader_parameter("sun_dir", sun_dir)
				sm.set_shader_parameter("sun_color", sun_color)
				sm.set_shader_parameter("sky_top", sky_top)
				sm.set_shader_parameter("sky_horizon", sky_horizon)

static func set_night(v: float) -> void:
	set_env(v, 0.0, Vector3(0.32, 0.72, 0.55), Color(1.0, 0.88, 0.72), Color(0.07, 0.27, 0.66), Color(0.78, 0.87, 0.95))
