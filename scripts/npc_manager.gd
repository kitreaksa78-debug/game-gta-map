class_name KNpcManager
extends Node3D
## Pedestrian NPCs walking routes that tools/cpp/ksm_npc.cpp picked along the real road
## samples (assets/map/npcs.json). Each NPC ping-pongs along its polyline and animates the
## articulated limbs of its GLB (Torso, Head, ArmL, ArmR, LegL, LegR).

const VISIBLE_DIST := 300.0

var map_data: KMapData
var npcs: Array = []

func build(md: KMapData) -> void:
	map_data = md
	var path := "res://assets/map/npcs.json"
	if not FileAccess.file_exists(path):
		return
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (parsed is Dictionary):
		return
	var models: Array = parsed.get("models", [])
	for nd in parsed.get("npcs", []):
		var mi := int(nd.get("m", 0))
		if mi < 0 or mi >= models.size():
			continue
		var mp := "res://assets/models/character/%s.glb" % str(models[mi])
		var node := KModelLib.instantiate(mp, true)
		if node == null:
			continue
		add_child(node)
		var rec := {"node": node, "limbs": {}, "base": {}}
		var pts := PackedVector2Array()
		var cum := PackedFloat32Array()
		var total := 0.0
		var prev := Vector2.ZERO
		var raw: Array = nd.get("pts", [])
		for i in range(raw.size()):
			var p := Vector2(float(raw[i][0]), float(raw[i][1]))
			if i > 0:
				total += prev.distance_to(p)
			pts.append(p)
			cum.append(total)
			prev = p
		rec["pts"] = pts
		rec["cum"] = cum
		rec["total"] = total
		rec["dir"] = 1
		rec["speed"] = float(nd.get("s", 1.35))
		rec["dist"] = float(nd.get("d", 0.0))
		rec["phase"] = 0.0
		for nm in ["ArmL", "ArmR", "LegL", "LegR"]:
			var n := node.find_child(nm, true, false)
			if n is Node3D:
				(rec["limbs"] as Dictionary)[nm] = n
				(rec["base"] as Dictionary)[nm] = (n as Node3D).rotation
		node.visible = false
		npcs.append(rec)

func update(delta: float, player_pos: Vector3) -> void:
	for rec in npcs:
		var node: Node3D = rec["node"]
		var pts: PackedVector2Array = rec["pts"]
		var total: float = rec["total"]
		if pts.size() < 2 or total < 2.0:
			continue
		var speed: float = rec["speed"]
		var dist: float = float(rec["dist"]) + speed * delta * float(rec["dir"])
		if dist >= total:
			dist = total - (dist - total)
			rec["dir"] = -1
		elif dist <= 0.0:
			dist = -dist
			rec["dir"] = 1
		dist = clampf(dist, 0.0, total)
		rec["dist"] = dist
		var cum: PackedFloat32Array = rec["cum"]
		var idx := 0
		while idx < pts.size() - 2 and cum[idx + 1] < dist:
			idx += 1
		var seg_len := cum[idx + 1] - cum[idx]
		var t := 0.0 if seg_len < 0.001 else clampf((dist - cum[idx]) / seg_len, 0.0, 1.0)
		var a := pts[idx]
		var b := pts[idx + 1]
		var p := a.lerp(b, t)
		var dx := b.x - a.x
		var dz := b.y - a.y
		var ddx := p.x - player_pos.x
		var ddz := p.y - player_pos.z
		if ddx * ddx + ddz * ddz > VISIBLE_DIST * VISIBLE_DIST:
			node.visible = false
			rec["phase"] = 0.0
			continue
		var yaw := node.rotation.y
		if absf(dx) + absf(dz) > 0.0001:
			yaw = atan2(-dx, -dz) if int(rec["dir"]) > 0 else atan2(dx, dz)
		var y := 0.0
		if map_data != null:
			y = map_data.ground_y(p.x, p.y)
		var phase: float = float(rec["phase"]) + delta * (5.0 + speed * 1.25)
		rec["phase"] = phase
		var s := sin(phase)
		node.visible = true
		node.rotation.y = yaw
		node.position = Vector3(p.x, y + absf(s) * 0.035, p.y)
		_pose(rec, "LegL", s * 0.55)
		_pose(rec, "LegR", -s * 0.55)
		_pose(rec, "ArmL", -s * 0.45)
		_pose(rec, "ArmR", s * 0.45)

func _pose(rec: Dictionary, nm: String, angle: float) -> void:
	var limbs: Dictionary = rec["limbs"]
	if not limbs.has(nm):
		return
	var n: Node3D = limbs[nm]
	var base: Vector3 = (rec["base"] as Dictionary)[nm]
	n.rotation = Vector3(base.x + angle, base.y, base.z)
