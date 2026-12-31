class_name KVehicle
extends Node3D
## Drivable car for touring the city. Uses the Blender car GLB and simple arcade driving
## (throttle / steering / brake) with terrain following and building / sea collision from
## KMapData. Speed in m/s; positive = forward.

const MAX_SPEED := 27.0        # ~97 km/h
const MAX_REVERSE := 8.0
const ACCEL := 9.5
const BRAKE := 18.0
const TURN_RATE := 1.45        # rad/s at walking pace
const WHEEL_BASE := 4.4

var map_data: KMapData
var body: Node3D
var pos: Vector2 = Vector2.ZERO
var yaw: float = 0.0
var speed: float = 0.0
var steering: float = 0.0
var driving: bool = false
var _pitch: float = 0.0

func setup_model(node: Node3D) -> void:
	body = node
	add_child(node)
	# the Blender cars face -X; rotate the model so its nose points along the node's -Z
	node.rotation.y = -PI * 0.5

func place_at(p: Vector2, face_yaw: float) -> void:
	pos = p
	yaw = face_yaw
	speed = 0.0
	steering = 0.0
	_pitch = 0.0
	_apply_transform(0.0)

func kmh() -> float:
	return absf(speed) * 3.6

func step(delta: float, throttle: float, steer: float, handbrake: bool) -> void:
	throttle = clampf(throttle, -1.0, 1.0)
	steer = clampf(steer, -1.0, 1.0)
	# ---- longitudinal speed
	if throttle > 0.05:
		speed += throttle * ACCEL * delta * (1.0 - clampf(speed / MAX_SPEED, 0.0, 1.0))
	elif throttle < -0.05:
		if speed > 0.6:
			speed += throttle * BRAKE * delta
		else:
			speed += throttle * ACCEL * 0.55 * delta * (1.0 - clampf(-speed / MAX_REVERSE, 0.0, 1.0))
	else:
		var drag := (1.6 + absf(speed) * 0.22) * delta
		speed -= signf(speed) * minf(absf(speed), drag)
	if handbrake:
		speed -= signf(speed) * minf(absf(speed), 24.0 * delta)
	speed = clampf(speed, -MAX_REVERSE, MAX_SPEED)
	if absf(speed) < 0.04 and absf(throttle) < 0.05:
		speed = 0.0

	# ---- steering (needs motion; sharper at low speed, calmer at high speed)
	steering = lerpf(steering, steer, clampf(delta * 7.0, 0.0, 1.0))
	var grip := clampf(absf(speed) / 4.5, 0.0, 1.0) * (1.0 - 0.5 * clampf(absf(speed) / MAX_SPEED, 0.0, 1.0))
	if absf(speed) > 0.05:
		yaw -= steering * TURN_RATE * grip * delta * signf(speed)

	# ---- move + collide with buildings / sea / inland water / map bounds
	var fwd := Vector2(-sin(yaw), -cos(yaw))
	var np := pos + fwd * speed * delta
	if map_data != null and not map_data.can_walk(np.x, np.y):
		if map_data.can_walk(np.x, pos.y):
			np = Vector2(np.x, pos.y)
			speed *= pow(0.2, delta)
		elif map_data.can_walk(pos.x, np.y):
			np = Vector2(pos.x, np.y)
			speed *= pow(0.2, delta)
		else:
			np = pos
			speed *= -0.12
	pos = np
	_apply_transform(delta)

func _apply_transform(delta: float) -> void:
	rotation.y = yaw
	var gy := 0.62
	if map_data != null:
		gy = maxf(0.62, map_data.height_at(pos.x, pos.y))
		var fwd := Vector2(-sin(yaw), -cos(yaw))
		var hf := map_data.height_at(pos.x + fwd.x * 2.2, pos.y + fwd.y * 2.2)
		var hb := map_data.height_at(pos.x - fwd.x * 2.2, pos.y - fwd.y * 2.2)
		var target_pitch := atan2(hf - hb, WHEEL_BASE)
		if delta > 0.0:
			_pitch = lerpf(_pitch, target_pitch, clampf(delta * 6.0, 0.0, 1.0))
		else:
			_pitch = target_pitch
	position = Vector3(pos.x, gy + 0.06, pos.y)
	rotation = Vector3(_pitch, yaw, 0.0)
