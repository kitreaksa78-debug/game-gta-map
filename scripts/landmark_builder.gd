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

func set_visibility(end: float) -> void:
	for p in placed:
		KModelLib.set_visibility_range(p["node"], end, end * 0.12)
