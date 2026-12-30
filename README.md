# កំពង់សោម · Kampong Som Explorer (Godot 4)

ហ្គេមដើរទស្សនាផែនទីពិតនៃក្រុងព្រះសីហនុ / ខេត្តកំពង់សោម បង្កើតដោយ **Godot 4.8**។
ផ្លូវ អគារ ឆ្នេរ ភ្នំ និងចម្ងាយគិតជាម៉ែត្រពិត មកពី OpenStreetMap និងទិន្នន័យ DEM។
គ្មានឡាន និងគ្មានចរាចរណ៍នៅជំហាននេះទេ — អ្នកដើរ (ឬរត់) តាមផ្លូវពិត ទៅដល់គោលដៅ ២៩ កន្លែង។

A real-map on-foot exploration game of Kampong Som / Sihanoukville in Godot 4.8: real OSM roads,
buildings, beaches and DEM terrain, 31 hero landmarks, 29 destinations, A* road routing, touch
controls, minimap, day/night cycle and Khmer/English HUD. No cars or traffic in this first step.

## គោលដៅដែលអាចទៅបាន · Destinations (29)
Two Golden Lions Roundabout · Serendipity / Ochheuteal / Otres / Otres 2 / Sokha / Independence /
Hawaii / Victory / Ratanak / Prek Treng beaches · Kbal Chhay Waterfall · Ream National Park ·
Wat Leu · Wat Krom · Wat Otres · Wat Ream · Phsar Leu Market · Sihanoukville Railway Station ·
Sihanoukville International Airport · Sihanoukville Autonomous Port · Independence Hotel ·
Sokha Beach Resort · Queenco Hotel & Casino · Novotel Sihanoukville · Cambodia-Vietnam Friendship
Monument · Victory Hill · Serendipity Pier · Downtown Sihanoukville

## ការបញ្ជា · Controls
| ទូរស័ព្ទ · Phone | កុំព្យូទ័រ · Desktop |
|---|---|
| Joystick ខាងឆ្វេង = ដើរ (តាមទិសកាមេរ៉ា) | WASD / សញ្ញាព្រួញ = ដើរ |
| ប៊ូតុង **រត់** ខាងស្ដាំ = រត់លឿន | Shift = រត់លឿន |
| អូសម្រាមដៃលើអេក្រង់ = បង្វិល/ងាកមើលកាមេរ៉ា | អូសកណ្ដុរឆ្វេង = មើលជុំវិញ · Wheel = Zoom |
| ◀ ▶ = ប្ដូរគោលដៅ · **ធ្វើដំណើរ GO** = រកផ្លូវ · **ឈប់ STOP** | ដូចគ្នា + T = ប្ដូរម៉ោង · Q = គុណភាព · R = ត្រឡប់ចំណុចចាប់ផ្ដើម · 1–4 = ម៉ោង |
| **ម៉ោង** = 15:30 / 18:06 / 21:00 / 08:00 · **គុណភាព** = ខ្ពស់/ទាប | ដូចគ្នា |

ពេលចុច GO ហ្គេមគូរផ្លូវពណ៌ខៀវតាមផ្លូវពិត ដាក់បង្គោលពន្លឺនៅគោលដៅ និងបង្ហាញចម្ងាយលើ HUD និង
minimap។ ពេល FPS ធ្លាក់ក្រោម ២២ ហ្គេមបញ្ចុះគុណភាពស្វ័យប្រវត្តិ (បិទស្រមោល បន្ថយចម្ងាយមើល)។

## ទាញ APK សម្រាប់ទូរស័ព្ទ Android · Install the Android APK
**ឯកសារ៖ [`build/KampongSomExplorer.apk`](build/KampongSomExplorer.apk)** (57 MB, arm64-v8a, Android 7.0+, landscape)
- ទាញយកលើទូរស័ព្ទ realme ដោយបើក link នេះ៖
  `https://github.com/kitreaksa78-debug/game-gta-map/raw/main/build/KampongSomExplorer.apk`
- បន្ទាប់មកបើក File Manager → Downloads → ចុចលើ `KampongSomExplorer.apk` → **Install**។
  បើទូរស័ព្ទសួរ "Allow from this source / អនុញ្ញាតការដំឡើងពីប្រភពនេះ" សូមបើក (Settings → Apps → Special access →
  Install unknown apps → Browser/File Manager → Allow)។
- បើ Google Play Protect សួរ សូមជ្រើស **Install anyway** (APK ចុះហត្ថលេខាដោយ key ផ្ទាល់ខ្លួន មិនមែន Play Store)។
- ឬតាម USB៖ បើក USB debugging រួច `adb install -r build/KampongSomExplorer.apk`។
- App ឈ្មោះ **Kampong Som Explorer** ក្នុង launcher; មិនត្រូវការ Internet ទេ (ផែនទីនៅក្នុង APK)។
- Package `com.kitreaksa.kampongsom`, version 1.0.0 (versionCode 1); signature schemes v2 + v3។
- ពេលលេងលើកដំបូង សូមចាំបន្តិចឱ្យផ្ទុកផែនទី និងអគារ (128 chunks)។ បើ FPS ទាប ហ្គេមនឹងបញ្ចុះគុណភាពដោយខ្លួនឯង។

### សាង APK ឡើងវិញ · Re-export APK
```bash
export JAVA_HOME=.../tc/jdk ANDROID_HOME=.../tc/sdk
export PATH="$JAVA_HOME/bin:$PATH"
export GODOT_ANDROID_KEYSTORE_RELEASE_PATH=.../tc/android/release.keystore
export GODOT_ANDROID_KEYSTORE_RELEASE_USER=kampongsom
export GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD=...   # មានក្នុង tc/android/release_pass.txt (ក្រៅ repo)
godot --headless --path . --export-release "Android" build/KampongSomExplorer.apk
```
ត្រូវដំឡើង Godot export templates 4.8 (`~/.local/share/godot/export_templates/4.8.stable/`)
និង Android SDK build-tools 36.1.0 + platform android-36។ Release keystore មិននៅក្នុង repo
(បើបាត់ key នេះ ការដំឡើង update លើ app ចាស់ត្រូវលុប app ចាស់មុន)។

## សាកលេងលើកុំព្យូទ័រ · Run in Godot
1. ដំឡើង Godot **4.8** (GL Compatibility renderer)។
2. បើក `project.godot` ហើយចុច Run (F5) ឬពី command line:
   ```bash
   godot --path . --import      # លើកទីមួយ (បង្កើត .godot/imported)
   godot --path .
   ```
3. ពិនិត្យឆាប់រហ័សដោយមិនបើកផ្ទាំងហ្គេម:
   ```bash
   godot --headless --path . -- --smoke-test   # បញ្ចប់ដោយ "SMOKE_TEST_PASS"
   ```
4. Android (ទូរស័ព្ទ realme 6GB RAM): ត្រូវដំឡើង Android Export Templates ក្នុង Godot
   (Editor → Manage Export Templates) បន្ទាប់មក Editor → Project → Export → Android។
   Project កំណត់ `gl_compatibility` + `import_etc2_astc=true` រួចជាស្រេច។

## អ្វីដែលមានក្នុងហ្គេម · What is inside
- **ផែនទីពិត**: `assets/map/kampong_som.bin` (KSMAP001) — DEM 193×193 (30×30 គ.ម, y 0–270 ម),
  5,501 ផ្លូវ (36,294 ចំណុច), 2,699 អគារ (footprint ពិត), 37 ឆ្នេរ, 51 ទឹកសាប, 164 landcover,
  31 landmark។
- **GLB ទាំងអស់បង្កើតដោយ Python** (គ្មាន AI image generation, គ្មាន texture បញ្ចូលក្នុង GLB):
  - `assets/models/world/` — 26 terrain chunks (34.5k tris, ពណ៌ vertex weight សម្រាប់ shader)
  - `assets/models/city/` — 128 chunks (2,000 ម): ផ្លូវ asphalt + markings + sidewalk,
    អគារ 2,699 (facade/roof តាម style ពិត + បន្ទប់ទឹក/antenna លើដំបូង), ឆ្នេរ/ស្រះ/ទីលាន
  - `assets/models/landmarks/` — 19 ម៉ូដែល (31 ទីតាំង): តោពីរ, តោមួយ, ក្បាលនាគ, វត្ត, ផ្សារ,
    ស្ថានីយរថភ្លើង, ព្រលានយន្តហោះ, កំពង់ផែ, សណ្ឋាគារ, រមណីយដ្ឋាន, ទឹកធ្លាក់, ឆ្នេរ, ច្រកចូលទីក្រុង…
  - `assets/models/props/` — 32 ម៉ូដែល (ដើមឈើ/ដូង/ចេក/កោះ, ឆ័ត្រឆ្នេរ, គ្រែ, ទូក, ចង្កៀងផ្លូវ, តូបលក់ដូរ…)
  - `assets/models/character/explorer.glb` — តួអង្គមានឆ្អឹង (Torso/Head/ArmL/ArmR/LegL/LegR/Backpack)
    ដើរ/រត់មានចលនាដៃជើង
  - `assets/map/props.json` — 1,731 prop instances ដាក់តាមឆ្នេរ/ផ្លូវ/សួន/សមុទ្រ (MultiMesh)។
- **រូបភាព**: 44 texture PNG procedural + normal maps (`assets/textures/`), 6 shaders:
  sky (ថ្ងៃ/យប់ + ផ្កាយ), ocean (រលក/ពពុះឆ្នេរតាម coast mask), terrain (sand/grass/rock/forest blend),
  glass tower (ភ្លឺពេលយប់), foliage (ស្លឹក alpha + ខ្យល់), vignette។
- **ប្រព័ន្ធ**: A* លើក្រាហ្វ 28,172 nodes / 30,817 edges (ផ្លូវគ្រប់ class រួម footpath),
  walker ដើរតាមកម្ពស់ដី + ហាមសមុទ្រ/អគារ/ទឹក, កាមេរ៉ា 3rd person, minimap radar,
  HUD ខ្មែរ/អង់គ្លេស, ប៊ូតុងម៉ោង និងគុណភាព, auto low-FPS mode។

## រចនាសម្ព័ន្ធ · Layout
```
project.godot, main.tscn, icon.svg
scripts/    main, map_data, material_library, model_lib, world_builder, landmark_builder,
            navigation, walker, touch_controls, minimap, hud
shaders/    sky, ocean, terrain, glass_tower, foliage, vignette
assets/     map/, textures/, models/{world,city,landmarks,props,character}/, fonts/
tools/      extract_map.py, generate_textures.py, glb_writer.py, generate_props.py,
            generate_character.py, generate_landmarks.py, generate_world.py, optimize_imports.py
```

## សាងសង់ឡើងវិញ · Rebuild pipeline (Python 3 + numpy, Pillow, scipy, shapely, osmium)
```bash
python3 tools/extract_map.py /tmp/cambodia.osm.pbf   # OSM PBF + /tmp/dem/*.png → assets/map/*
python3 tools/generate_textures.py                   # 44 PNG textures + coast mask
python3 tools/generate_props.py                      # 32 prop GLBs
python3 tools/generate_character.py                  # explorer.glb
python3 tools/generate_landmarks.py                  # 19 hero landmark GLBs
python3 tools/generate_world.py                      # terrain + 128 city chunks + props.json
python3 tools/optimize_imports.py                    # after first `godot --import`
godot --headless --path . --import                   # re-import with mobile VRAM textures + LODs
godot --headless --path . -- --smoke-test
```
`extract_map.py` ត្រូវការ PBF របស់កម្ពុជា (Geofabrik) និង DEM tiles (terrarium z12) ដែលបាន cache
ក្នុង `/tmp/dem/`។ ទិន្នន័យផែនទីនិង GLB ទាំងអស់មាននៅក្នុង repo រួចហើយ។

## អាជ្ញាបណ្ណ និងការទទួលស្គាល់ · License & credits
- កូដ និងទ្រព្យសម្បត្តិបង្កើតដោយខ្លួនឯង (GLB, texture, shader, scripts): **MIT** (សូមមើល `LICENSE`)។
- **Map data © OpenStreetMap contributors**, អាជ្ញាបណ្ណ **ODbL 1.0** (https://www.openstreetmap.org/copyright)។
- **Terrain elevation**: AWS Terrain Tiles / Mapzen Terrarium (https://registry.opendata.aws/terrain-tiles/),
  ប្រភពដើម SRTM, NASA/USGS។
- **Fonts**: Noto Sans & Noto Sans Khmer, SIL Open Font License 1.1 (Google Fonts)។

## ដែនកំណត់ · Known limitations
- ជំហាននេះគ្មានឡាន/ម៉ូតូ/ចរាចរណ៍ទេ (តាមសំណើ) — អ្នកលេងដើរតែម្នាក់ឯង។
- ផ្លូវ/អគារជាទិន្នន័យ OSM ពិត ប៉ុន្តែទម្រង់អគារជា procedural (កម្ពស់/ប្លង់ប៉ាន់ស្មាន)។
- ត្រូវបានពិនិត្យដោយ `--headless -- --smoke-test` និងការចាប់ផ្ដើម headless ប៉ុណ្ណោះ;
  shader/render 3D និង FPS លើទូរស័ព្ទ realme មិនទាន់បានសាកល្បងក្នុងបរិស្ថានគ្មាន GPU នេះទេ។
- Terrain grid ~155 ម ដូច្នេះឆ្នេរមានភាពទន់ល្អិតតិច; ផ្លូវលំ (footpath) ខ្លះអាចដើរឆ្លងកាត់ចន្លោះតូចៗ។
