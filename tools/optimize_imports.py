#!/usr/bin/env python3
"""Mobile optimisation of Godot import settings (run after the first `godot --import`).

- 3D textures: VRAM compressed (ETC2/ASTC on Android) + mipmaps, to avoid shimmer and save RAM.
- GLB scenes: auto LOD generation stays enabled (meshes/generate_lods=true).
Re-run `godot --headless --import` afterwards so the new settings are baked.
"""
import re
from pathlib import Path

GODOT = Path(__file__).resolve().parents[1]
TEX = GODOT / "assets/textures"


def patch_tex(path: Path) -> bool:
    txt = path.read_text(encoding="utf-8")
    new = re.sub(r"^compress/mode=\d+", "compress/mode=2", txt, flags=re.M)
    new = re.sub(r"^mipmaps/generate=\w+", "mipmaps/generate=true", new, flags=re.M)
    if new != txt:
        path.write_text(new, encoding="utf-8")
        return True
    return False


def main() -> None:
    count = 0
    for p in sorted(TEX.glob("*.import")):
        if p.name.startswith("coast_mask"):
            # coast mask holds land/shallow/foam weights; keep lossless (no VRAM compression artefacts)
            txt = p.read_text(encoding="utf-8")
            new = re.sub(r"^compress/mode=\d+", "compress/mode=0", txt, flags=re.M)
            new = re.sub(r"^mipmaps/generate=\w+", "mipmaps/generate=true", new, flags=re.M)
            if new != txt:
                p.write_text(new, encoding="utf-8")
                count += 1
            continue
        if patch_tex(p):
            count += 1
    glb = 0
    for p in sorted((GODOT / "assets/models").rglob("*.glb.import")):
        txt = p.read_text(encoding="utf-8")
        new = re.sub(r"^meshes/generate_lods=\w+", "meshes/generate_lods=true", txt, flags=re.M)
        if new != txt:
            p.write_text(new, encoding="utf-8")
            glb += 1
    print(f"[opt] updated {count} textures, {glb} model import files")


if __name__ == "__main__":
    main()
