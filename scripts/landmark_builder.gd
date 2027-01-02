class_name KLandmarkBuilder
extends Node3D
## Places the hero landmark GLB models (Golden Lions, temples, airport, port, hotels ...)
## at their real OSM coordinates.

const YAW_OVERRIDE := {
	"pier": 2.55,
	"hotel_classic": 2.1,
	"resort": 1.9,
	"casino": 2.15,
	"hotel_modern": 1.8,
	"hill_view": 1.55,
	"airport": 0.0,
	"port": 1.57,
}
const NO_SHADOW_TYPES := ["beach"]

var placed: Array = []
var name_labels: Array = []

func build(map_data: KMapData, landmarks: Array) -> void:
	for lm in landmarks:
		var ltype := str(lm.get("type", ""))
		var path := "res://assets/models/landmarks/%s.glb" % ltype
		var node := KModelLib.instantiate(path, true)
		if node == null:
			push_warning("Missing landmark model: " + path)
			continue
		var x := float(lm["x"])
		var z := float(lm["z"])
		var yaw := float(lm.get("yaw", 0.0))
		if YAW_OVERRIDE.has(ltype):
			yaw = float(YAW_OVERRIDE[ltype])
		var y := map_data.ground_y(x, z)
		if ltype == "pier":
			y = maxf(map_data.ground_y(x, z), 0.85)
		if ltype == "stadium":
			# the bowl sits on a platform that must clear the highest terrain point under it
			y = map_data.ground_y(x, z) + 2.0
		node.position = Vector3(x, y, z)
		node.rotation.y = yaw
		node.name = "LM_" + str(lm["name"]).replace(" ", "_").replace("&", "and")
		KModelLib.set_visibility_range(node, 2000.0, 220.0)
		KModelLib.set_shadows(node, not (ltype in NO_SHADOW_TYPES))
		add_child(node)
		placed.append({
			"name": lm["name"], "name_km": lm.get("name_km", ""), "type": ltype,
			"dest": bool(lm.get("dest", false)), "node": node, "x": x, "z": z,
		})
	_add_building_labels(map_data)
	_add_poi_labels(map_data)

func _sign_font() -> FontFile:
	var f := load("res://assets/fonts/NotoSans-Regular.ttf") as FontFile
	var kh := load("res://assets/fonts/NotoSansKhmer.ttf") as Font
	if f != null and kh != null:
		var fb: Array[Font] = [kh]
		f.fallbacks = fb
	return f

## Real named places from OpenStreetMap (hotels, restaurants, banks, shops, markets, temples...)
## with Khmer names where OSM has them. Shown as coloured in-world signs near the player.
func _add_poi_labels(map_data: KMapData) -> void:
	var txt := FileAccess.get_file_as_string("res://assets/map/pois.json")
	var parsed = JSON.parse_string(txt)
	if not (parsed is Array):
		return
	var f := _sign_font()
	var known := {}
	for b in map_data.buildings:
		var bn := str(b.get("name", "")).strip_edges().to_lower()
		if bn != "":
			known[bn] = true
	for p in parsed:
		var nm := str(p.get("name", "")).strip_edges()
		if nm.length() < 2 or _has_cjk(nm) or known.has(nm.to_lower()):
			continue
		var x := float(p["x"])
		var z := float(p["z"])
		var km := str(p.get("name_km", "")).strip_edges()
		var lbl := Label3D.new()
		lbl.text = nm if km == "" else nm + "\n" + km
		if f != null:
			lbl.font = f
		lbl.font_size = 40
		lbl.pixel_size = 0.0135
		lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lbl.outline_size = 12
		lbl.outline_modulate = Color(0.03, 0.04, 0.06, 0.95)
		var col := Color(str(p.get("col", "ffffff")))
		lbl.modulate = col
		var top := map_data.ground_y(x, z) + 2.6 + minf(float(p.get("h", 0.0)), 30.0)
		lbl.position = Vector3(x, top, z)
		lbl.visibility_range_end = 230.0
		lbl.visibility_range_end_margin = 25.0
		lbl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(lbl)
		name_labels.append(lbl)

## Floating name signs above real OSM buildings that carry a name (banks, hotels, shops...).
func _add_building_labels(map_data: KMapData) -> void:
	var f := _sign_font()
	for b in map_data.buildings:
		var nm := str(b.get("name", "")).strip_edges()
		if nm == "" or nm.length() < 2:
			continue
		# the bundled Latin + Khmer fonts have no CJK glyphs; Label3D errors on missing glyphs
		if _has_cjk(nm):
			continue
		var x := float(b["cx"])
		var z := float(b["cz"])
		var lbl := Label3D.new()
		lbl.text = nm
		if f != null:
			lbl.font = f
		lbl.font_size = 56
		lbl.pixel_size = 0.017
		lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lbl.outline_size = 14
		lbl.outline_modulate = Color(0.04, 0.05, 0.08, 0.95)
		lbl.modulate = Color(1.0, 0.93, 0.72, 1.0)
		lbl.position = Vector3(x, map_data.ground_y(x, z) + float(b["height"]) + 1.8, z)
		lbl.visibility_range_end = 340.0
		lbl.visibility_range_end_margin = 40.0
		lbl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(lbl)
		name_labels.append(lbl)

func _has_cjk(s: String) -> bool:
	for i in range(s.length()):
		if s.unicode_at(i) >= 0x2E80:
			return true
	return false

func set_visibility(end: float) -> void:
	for p in placed:
		KModelLib.set_visibility_range(p["node"], end, end * 0.12)
