class_name KModelLib
extends RefCounted
## Instantiates the procedural GLB models and swaps their placeholder materials
## for the shared PBR / shader library.

static var _aabb_cache: Dictionary = {}
static var _glb_cache: Dictionary = {}

static func apply_materials(node: Node) -> int:
	var swapped := 0
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			var n_surf := mi.mesh.get_surface_count()
			for i in range(n_surf):
				var orig := mi.mesh.surface_get_material(i)
				var mname := "unknown"
				if orig != null:
					mname = orig.resource_name
				mi.set_surface_override_material(i, KMaterialLibrary.get_material(mname, orig))
				swapped += 1
	for c in node.get_children():
		swapped += apply_materials(c)
	return swapped

static func instantiate(path: String, with_materials: bool = true) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var packed := load(path) as PackedScene
	if packed == null:
		return null
	var root := packed.instantiate()
	if not (root is Node3D):
		root.queue_free()
		return null
	if with_materials:
		apply_materials(root)
	return root as Node3D

static func set_shadows(node: Node, enabled: bool) -> void:
	if node is GeometryInstance3D:
		(node as GeometryInstance3D).cast_shadow = (
			GeometryInstance3D.SHADOW_CASTING_SETTING_ON if enabled
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
	for c in node.get_children():
		set_shadows(c, enabled)

static func set_visibility_range(node: Node, end: float, margin: float = 120.0) -> void:
	if node is GeometryInstance3D:
		var gi := node as GeometryInstance3D
		gi.visibility_range_end = end
		gi.visibility_range_end_margin = margin
	for c in node.get_children():
		set_visibility_range(c, end, margin)

static func collect_meshes(node: Node, out: Array) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		out.append(node)
	for c in node.get_children():
		collect_meshes(c, out)

static func _xform_aabb(xf: Transform3D, bb: AABB) -> AABB:
	var p := bb.position
	var e := bb.end
	var corners := [
		Vector3(p.x, p.y, p.z), Vector3(e.x, p.y, p.z), Vector3(p.x, e.y, p.z), Vector3(e.x, e.y, p.z),
		Vector3(p.x, p.y, e.z), Vector3(e.x, p.y, e.z), Vector3(p.x, e.y, e.z), Vector3(e.x, e.y, e.z),
	]
	var q0: Vector3 = xf * corners[0]
	var mn := q0
	var mx := q0
	for i in range(1, 8):
		var q: Vector3 = xf * corners[i]
		mn = mn.min(q)
		mx = mx.max(q)
	return AABB(mn, mx - mn)

static func _collect_aabb(node: Node, xf: Transform3D, out: Array) -> void:
	var local := xf
	if node is Node3D:
		local = xf * (node as Node3D).transform
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			out.append(_xform_aabb(local, mi.get_aabb()))
	for c in node.get_children():
		_collect_aabb(c, local, out)

## Build a MultiMesh source mesh from a prop GLB, with library materials applied to its surfaces.
static func prop_mesh(path: String) -> Mesh:
	if _glb_cache.has(path):
		return _glb_cache[path]
	var root := instantiate(path, true)
	if root == null:
		return null
	var meshes: Array = []
	collect_meshes(root, meshes)
	if meshes.is_empty():
		root.queue_free()
		return null
	var first: MeshInstance3D = meshes[0]
	var src: Mesh = first.mesh
	# duplicate + make sure library materials are on the mesh resource itself (MultiMesh needs mesh materials)
	var mesh: Mesh = src.duplicate()
	for i in range(mesh.get_surface_count()):
		var orig := src.surface_get_material(i)
		var mname := "unknown"
		if orig != null:
			mname = orig.resource_name
		mesh.surface_set_material(i, KMaterialLibrary.get_material(mname, orig))
	_glb_cache[path] = mesh
	root.queue_free()
	return mesh
