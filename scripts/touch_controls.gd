class_name KTouchControls
extends Control
## On-screen phone controls: left virtual joystick (walk), right RUN button.
## Touches outside these controls are left for the camera-look handler in main.gd.

var joy: Vector2 = Vector2.ZERO
var sprint_held: bool = false
var _joy_index: int = -99
var _sprint_index: int = -99
var _joy_center: Vector2 = Vector2(130, 590)
var _sprint_center: Vector2 = Vector2(1150, 610)
var _joy_radius: float = 88.0
var _sprint_radius: float = 58.0
var _joy_knob: Vector2 = Vector2.ZERO
var _font: Font

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_font = load("res://assets/fonts/NotoSansKhmer.ttf")
	_layout()
	resized.connect(_layout)

func _layout() -> void:
	var s := size
	if s.x <= 1.0 or s.y <= 1.0:
		return
	_joy_radius = clampf(minf(s.x, s.y) * 0.135, 62.0, 104.0)
	_joy_center = Vector2(_joy_radius + 36.0, s.y - _joy_radius - 38.0)
	_sprint_radius = clampf(minf(s.x, s.y) * 0.088, 44.0, 70.0)
	_sprint_center = Vector2(s.x - _sprint_radius - 38.0, s.y - _sprint_radius - 42.0)
	queue_redraw()

func reset() -> void:
	_joy_index = -99
	_sprint_index = -99
	joy = Vector2.ZERO
	_joy_knob = Vector2.ZERO
	sprint_held = false
	queue_redraw()

func _try_press(p: Vector2, idx: int) -> bool:
	if _joy_index == -99 and p.distance_to(_joy_center) < _joy_radius * 1.65:
		_joy_index = idx
		_update_joy(p)
		return true
	if _sprint_index == -99 and p.distance_to(_sprint_center) < _sprint_radius + 22.0:
		_sprint_index = idx
		sprint_held = true
		queue_redraw()
		return true
	return false

func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var p: Vector2 = event.position
		if event.pressed:
			if _try_press(p, event.index):
				get_viewport().set_input_as_handled()
		else:
			if event.index == _joy_index:
				_joy_index = -99
				joy = Vector2.ZERO
				_joy_knob = Vector2.ZERO
				queue_redraw()
				get_viewport().set_input_as_handled()
			elif event.index == _sprint_index:
				_sprint_index = -99
				sprint_held = false
				queue_redraw()
				get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		if event.index == _joy_index:
			_update_joy(event.position)
			get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				if _try_press(event.position, 0):
					get_viewport().set_input_as_handled()
			else:
				if _joy_index == 0 or _sprint_index == 0:
					reset()
					get_viewport().set_input_as_handled()
	elif event is InputEventMouseMotion:
		if _joy_index == 0:
			_update_joy(event.position)

func _update_joy(p: Vector2) -> void:
	var v := (p - _joy_center) / _joy_radius
	if v.length() > 1.0:
		v = v.normalized()
	joy = v
	_joy_knob = v * _joy_radius * 0.55
	queue_redraw()

func _draw() -> void:
	# joystick base + knob
	draw_circle(_joy_center, _joy_radius, Color(0.04, 0.08, 0.12, 0.34))
	draw_arc(_joy_center, _joy_radius, 0.0, TAU, 48, Color(1, 1, 1, 0.42), 2.0, true)
	draw_circle(_joy_center + _joy_knob, _joy_radius * 0.42, Color(0.98, 0.78, 0.24, 0.72 if _joy_index == -99 else 0.9))
	draw_arc(_joy_center + _joy_knob, _joy_radius * 0.42, 0.0, TAU, 32, Color(1, 1, 1, 0.65), 2.0, true)
	# sprint button
	var col := Color(0.12, 0.62, 0.36, 0.82) if _sprint_index != -99 else Color(0.12, 0.55, 0.34, 0.55)
	draw_circle(_sprint_center, _sprint_radius, col)
	draw_arc(_sprint_center, _sprint_radius, 0.0, TAU, 36, Color(1, 1, 1, 0.6), 2.5, true)
	if _font != null:
		draw_string(_font, _sprint_center + Vector2(-_sprint_radius, 8.0), "រត់", HORIZONTAL_ALIGNMENT_CENTER, _sprint_radius * 2.0, 24, Color(1, 1, 1, 0.95))
