class_name KWalker
extends Node3D
## On-foot explorer controller. The character GLB (explorer.glb) has articulated nodes:
## Torso, Head, ArmL, ArmR, LegL, LegR, Backpack.

var map_data: KMapData
var body: Node3D
var yaw: float = 0.0
var walk_speed: float = 4.7
var sprint_speed: float = 8.1
var moving: bool = false
var current_speed: float = 0.0

var _phase: float = 0.0
var _limbs: Dictionary = {}
var _limb_base: Dictionary = {}

func setup_model(node: Node3D) -> void:
	body = node
	add_child(node)
	for nm in ["ArmL", "ArmR", "LegL", "LegR"]:
		var n := node.find_child(nm, true, false)
		if n is Node3D:
			_limbs[nm] = n
			_limb_base[nm] = (n as Node3D).rotation

func place_at(pos: Vector2, face_yaw: float) -> void:
	yaw = face_yaw
	rotation.y = yaw
	var y := 0.0
	if map_data != null:
		y = map_data.ground_y(pos.x, pos.y)
	position = Vector3(pos.x, y, pos.y)

## move: joystick vector, x = strafe right, y = forward is negative (up on stick).
func step_physics(delta: float, move: Vector2, sprint: bool, cam_yaw: float) -> void:
	var vlen := minf(move.length(), 1.0)
	var fwd := Vector3(-sin(cam_yaw), 0.0, -cos(cam_yaw))
	var right := Vector3(cos(cam_yaw), 0.0, -sin(cam_yaw))
	var dir := fwd * (-move.y) + right * move.x
	moving = dir.length() > 0.08
	current_speed = 0.0
	if moving:
		dir = dir.normalized()
		var target_yaw := atan2(-dir.x, -dir.z)
		yaw = lerp_angle(yaw, target_yaw, clampf(delta * 11.0, 0.0, 1.0))
		rotation.y = yaw
		var sp := (sprint_speed if sprint else walk_speed) * clampf(vlen, 0.0, 1.0)
		current_speed = sp
		var step := dir * sp * delta
		var nx := position.x + step.x
		var nz := position.z + step.z
		if map_data == null or map_data.can_walk(nx, nz):
			position.x = nx
			position.z = nz
		elif map_data != null:
			if map_data.can_walk(nx, position.z):
				position.x = nx
			elif map_data.can_walk(position.x, nz):
				position.z = nz
	if map_data != null:
		var target_y := map_data.ground_y(position.x, position.z)
		if absf(position.y - target_y) > 2.5:
			position.y = target_y
		else:
			position.y = lerpf(position.y, target_y, clampf(delta * 16.0, 0.0, 1.0))

	if moving:
		_phase += delta * (5.0 + current_speed * 1.25)
		var amp := clampf(current_speed / 4.7, 0.0, 1.35)
		var s := sin(_phase)
		_pose("LegL", s * 0.62 * amp)
		_pose("LegR", -s * 0.62 * amp)
		_pose("ArmL", -s * 0.5 * amp)
		_pose("ArmR", s * 0.5 * amp)
		if body != null:
			body.position.y = absf(sin(_phase)) * 0.045
	else:
		_phase = 0.0
		for nm in _limbs:
			var n: Node3D = _limbs[nm]
			var base: Vector3 = _limb_base[nm]
			n.rotation = n.rotation.lerp(base, clampf(delta * 9.0, 0.0, 1.0))
		if body != null:
			body.position.y = lerpf(body.position.y, 0.0, clampf(delta * 8.0, 0.0, 1.0))

func _pose(nm: String, angle: float) -> void:
	if not _limbs.has(nm):
		return
	var n: Node3D = _limbs[nm]
	var base: Vector3 = _limb_base[nm]
	n.rotation = Vector3(base.x + angle, base.y, base.z)
