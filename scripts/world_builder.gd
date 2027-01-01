class_name KWorldBuilder
extends Node3D
## Builds the environment: DEM terrain chunks, city GLB chunks (roads + overlays +
## C++-generated buildings), scattered prop MultiMeshes, and the shader ocean.

const PROP_CELL := 1600.0

var map_data: KMapData
var ocean: MeshInstance3D
var ocean_mat: ShaderMaterial
var terrain_nodes: Array = []
var city_nodes: Array = []
var prop_nodes: Array = []
var _city_range := 1500.0
var _prop_range := 1050.0

func build(md: KMapData) -> void:
	map_data = md
	_build_ocean()
	_build_terrain()
	_build_city()
	_build_props()

func _build_ocean() -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2(47000.0, 47000.0)
	plane.subdivide_width = 0
	plane.subdivide_depth = 0
	ocean_mat = ShaderMaterial.new()
	ocean_mat.shader = load("res://shaders/ocean.gdshader") as Shader
	ocean_mat.set_shader_parameter("coast", KMaterialLibrary.tex("coast_mask"))
	ocean_mat.set_shader_parameter("wnormal", KMaterialLibrary.tex("water_normal"))
	ocean_mat.set_shader_parameter("wnoise", KMaterialLibrary.tex("water_noise"))
	ocean_mat.set_shader_parameter("bounds", Vector4(map_data.min_x, map_data.min_z, map_data.max_x, map_data.max_z))
	ocean = MeshInstance3D.new()
	ocean.name = "Ocean"
	ocean.mesh = plane
	ocean.material_override = ocean_mat
	ocean.position = Vector3(0.0, 0.0, 0.0)
	ocean.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ocean.extra_cull_margin = 16384.0
	add_child(ocean)

func _list_glbs(dir_path: String, manifest_key: String) -> Array:
	var out: Array = []
	# Exported builds read the chunk list from world_manifest.json (APK directory listing is
	# not reliable); the editor / dev run falls back to scanning the folder.
	var manifest := _load_manifest()
	if manifest.has(manifest_key):
		for f in manifest[manifest_key]:
			var nm := str(f)
			if nm.ends_with(".glb"):
				out.append(nm)
		out.sort()
		return out
	for f in ResourceLoader.list_directory(dir_path):
		if f.ends_with(".glb"):
			out.append(f)
	out.sort()
	return out

var _manifest_cache: Dictionary = {}

func _load_manifest() -> Dictionary:
	if not _manifest_cache.is_empty():
		return _manifest_cache
	var path := "res://assets/map/world_manifest.json"
	if not FileAccess.file_exists(path):
		return _manifest_cache
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	if parsed is Dictionary:
		_manifest_cache = parsed
	return _manifest_cache

func _build_terrain() -> void:
	var dir_path := "res://assets/models/world"
	for f in _list_glbs(dir_path, "terrain"):
		var node := KModelLib.instantiate(dir_path + "/" + f, true)
		if node == null:
			continue
		node.name = "T_" + f.get_basename()
		KModelLib.set_shadows(node, false)
		KModelLib.set_visibility_range(node, 4600.0, 400.0)
		add_child(node)
		terrain_nodes.append(node)

func _build_city() -> void:
	# Roads + overlays (tools/generate_world.py) and buildings (C++ tools/cpp/ksm_city.cpp).
	for f in _list_glbs("res://assets/models/city", "city"):
		_add_city_chunk("res://assets/models/city", "C_", str(f))
	for f in _list_glbs("res://assets/models/buildings", "buildings"):
		_add_city_chunk("res://assets/models/buildings", "B_", str(f))

func _add_city_chunk(dir_path: String, prefix: String, f: String) -> void:
	var node := KModelLib.instantiate(dir_path + "/" + f, true)
	if node == null:
		return
	node.name = prefix + f.get_basename()
	KModelLib.set_shadows(node, true)
	KModelLib.set_visibility_range(node, _city_range, 160.0)
	add_child(node)
	city_nodes.append(node)

func _build_props() -> void:
	# props.json (scattered props + C++ parked vehicles) and details.json (C++ rooftop
	# objects built by tools/cpp/ksm_objects from the real building footprints).
	var cells: Dictionary = {}
	_add_prop_source("res://assets/map/props.json", cells)
	_add_prop_source("res://assets/map/details.json", cells)
	var keys := cells.keys()
	keys.sort()
	for key in keys:
		var g: Dictionary = cells[key]
		var list: Array = g["list"]
		var mname: String = str((g["models"] as Array)[int(g["mi"])])
		var mesh := KModelLib.prop_mesh("res://assets/models/props/%s.glb" % mname)
		if mesh == null:
			continue
		var cxi := int(g["cx"])
		var czi := int(g["cz"])
		var origin := Vector3((float(cxi) + 0.5) * PROP_CELL, 0.0, (float(czi) + 0.5) * PROP_CELL)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = false
		mm.use_custom_data = false
		mm.mesh = mesh
		mm.instance_count = list.size()
		for i in range(list.size()):
			var it: Array = list[i]
			var x := float(it[1])
			var y := float(it[2])
			var z := float(it[3])
			var yaw := float(it[4])
			var sc := float(it[5])
			var basis := Basis(Vector3.UP, yaw).scaled(Vector3(sc, sc, sc))
			mm.set_instance_transform(i, Transform3D(basis, Vector3(x - origin.x, y, z - origin.z)))
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "P_%s_%d_%d" % [mname, cxi, czi]
		mmi.position = origin
		mmi.multimesh = mm
		mmi.visibility_range_end = _prop_range
		mmi.visibility_range_end_margin = 130.0
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		add_child(mmi)
		prop_nodes.append(mmi)

func _add_prop_source(path: String, cells: Dictionary) -> void:
	if not FileAccess.file_exists(path):
		return
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (parsed is Dictionary):
		return
	var models: Array = parsed.get("models", [])
	# Group instances by (model, 1.6 km cell). Each MultiMesh node is placed at its cell centre
	# so distance culling (visibility_range) works per region; the instances themselves keep
	# their world position relative to that centre.
	for inst in parsed.get("instances", []):
		var mi := int(inst[0])
		if mi < 0 or mi >= models.size():
			continue
		var cx := int(floor(float(inst[1]) / PROP_CELL))
		var cz := int(floor(float(inst[3]) / PROP_CELL))
		var key := "%s|%d:%d:%d" % [str(models[mi]), mi, cx, cz]
		if not cells.has(key):
			cells[key] = {"mi": mi, "cx": cx, "cz": cz, "models": models, "list": []}
		(cells[key]["list"] as Array).append(inst)

func set_quality(low: bool) -> void:
	_city_range = 1100.0 if low else 1800.0
	_prop_range = 760.0 if low else 1300.0
	for n in city_nodes:
		KModelLib.set_visibility_range(n, _city_range, 160.0)
	for n in prop_nodes:
		var gi := n as GeometryInstance3D
		gi.visibility_range_end = _prop_range
		gi.visibility_range_end_margin = 130.0

func set_night(v: float) -> void:
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("night", v)

func set_env(night: float, sunset: float, sun_dir: Vector3, sun_color: Color, sky_top: Color, sky_horizon: Color) -> void:
	if ocean_mat == null:
		return
	ocean_mat.set_shader_parameter("night", night)
	ocean_mat.set_shader_parameter("sunset", sunset)
	ocean_mat.set_shader_parameter("sun_dir", sun_dir)
	ocean_mat.set_shader_parameter("sun_color", sun_color)
	ocean_mat.set_shader_parameter("sky_top", sky_top)
	ocean_mat.set_shader_parameter("sky_horizon", sky_horizon)
