# កំពង់សោម · Kampong Som Explorer (Godot 4)

ហ្គេមដើរទស្សនាផែនទីពិតនៃក្រុងព្រះសីហនុ / ខេត្តកំពង់សោម បង្កើតដោយ **Godot 4.8**។
ផ្លូវ អគារ ឆ្នេរ ភ្នំ និងចម្ងាយគិតជាម៉ែត្រពិត មកពី OpenStreetMap និងទិន្នន័យ DEM។
គ្មានឡាន និងគ្មានចរាចរណ៍នៅជំហាននេះទេ — អ្នកដើរ (ឬរត់) តាមផ្លូវពិត ទៅដល់គោលដៅ ៣០ កន្លែង។

A real-map on-foot exploration game of Kampong Som / Sihanoukville in Godot 4.8: real OSM roads,
buildings, beaches and DEM terrain, 32 hero landmarks, 30 destinations, A* road routing, touch
controls, minimap, day/night cycle and Khmer/English HUD. No cars or traffic in this first step.

## គោលដៅដែលអាចទៅបាន · Destinations (30)
Two Golden Lions Roundabout · Serendipity / Ochheuteal / Otres / Otres 2 / Sokha / Independence /
Hawaii / Victory / Ratanak / Prek Treng beaches · Kbal Chhay Waterfall · Ream National Park ·
Wat Leu · Wat Krom · Wat Otres · Wat Ream · Phsar Leu Market · Sihanoukville Railway Station ·
Sihanoukville International Airport · Sihanoukville Autonomous Port · Independence Hotel ·
Sokha Beach Resort · Queenco Hotel & Casino · Novotel Sihanoukville · Cambodia-Vietnam Friendship
Monument · Victory Hill · Serendipity Pier · Downtown Sihanoukville · Preah Sihanouk Provincial Stadium

## ការបញ្ជា · Controls
| ទូរស័ព្ទ · Phone | កុំព្យូទ័រ · Desktop |
|---|---|
| Joystick ខាងឆ្វេង = ដើរ (តាមទិសកាមេរ៉ា) | WASD / សញ្ញាព្រួញ = ដើរ |
| ប៊ូតុង **រត់** ខាងស្ដាំ = រត់លឿន | Shift = រត់លឿន |
| អូសម្រាមដៃលើអេក្រង់ = បង្វិល/ងាកមើលកាមេរ៉ា | អូសកណ្ដុរឆ្វេង = មើលជុំវិញ · Wheel = Zoom |
| ◀ ▶ = ប្ដូរគោលដៅ · **ធ្វើដំណើរ GO** = រកផ្លូវ · **ឈប់ STOP** | ដូចគ្នា + T = ប្ដូរម៉ោង · Q = គុណភាព · R = ត្រឡប់ចំណុចចាប់ផ្ដើម · 1–4 = ម៉ោង |
| ចុច **minimap** ឬ **ផែនទី · MAP** = ផែនទីទាំងមូល (អូស = រំកិល · ＋ − = ពង្រីក · ចុចចំណុចក្រហម = ជ្រើសគោលដៅ) | M = ផែនទីទាំងមូល · Esc = បិទ |
| **ឡាន · DRIVE** = ឡានមកជិតហើយបើក (joystick = ចង្កូត/ថយក្រោយ · រត់ = ហ្វ្រាំ) · ចុចម្ដងទៀត = ចុះ | E ឬ F = ឡាន · W/S/A/D = បើក · Shift = ហ្វ្រាំ |
| **ម៉ោង** = 16:36 / 17:48 / 21:00 / 08:30 · **គុណភាព** = ខ្ពស់/ទាប | ដូចគ្នា |

ពេលចុច GO ហ្គេមគូរផ្លូវពណ៌ខៀវតាមផ្លូវពិត ដាក់បង្គោលពន្លឺនៅគោលដៅ និងបង្ហាញចម្ងាយលើ HUD និង
minimap។ គុណភាព **ខ្ពស់ High** ជាលំនាំដើម (ស្រមោលថ្ងៃ FXAA ចម្ងាយមើល ១.៨ គ.ម)។ ហ្គេមបញ្ចុះទៅ **ទាប Low** តែពេល FPS ធ្លាក់ក្រោម ២០ ជាប់គ្នា ២ ដងប៉ុណ្ណោះ ហើយបង្កើនត្រឡប់មកខ្ពស់វិញបានតែ ១ ដងប៉ុណ្ណោះ (មិនលោតទៅមក)។ បើចុចប៊ូតុងគុណភាពដោយដៃ ជម្រើសនោះត្រូវបានរក្សាទុក។

## ទាញ APK សម្រាប់ទូរស័ព្ទ Android · Install the Android APK
**ឯកសារ៖ [`build/KampongSomExplorer.apk`](build/KampongSomExplorer.apk)** (63.5 MB, arm64-v8a, Android 7.0+, landscape)
- ទាញយកលើទូរស័ព្ទ realme ដោយបើក link នេះ៖
  `https://github.com/kitreaksa78-debug/game-gta-map/raw/main/build/KampongSomExplorer.apk`
- បន្ទាប់មកបើក File Manager → Downloads → ចុចលើ `KampongSomExplorer.apk` → **Install**។
  បើទូរស័ព្ទសួរ "Allow from this source / អនុញ្ញាតការដំឡើងពីប្រភពនេះ" សូមបើក (Settings → Apps → Special access →
  Install unknown apps → Browser/File Manager → Allow)។
- បើ Google Play Protect សួរ សូមជ្រើស **Install anyway** (APK ចុះហត្ថលេខាដោយ key ផ្ទាល់ខ្លួន មិនមែន Play Store)។
- ឬតាម USB៖ បើក USB debugging រួច `adb install -r build/KampongSomExplorer.apk`។
- App ឈ្មោះ **Kampong Som Explorer** ក្នុង launcher; មិនត្រូវការ Internet ទេ (ផែនទីនៅក្នុង APK)។
- Package `com.kitreaksa.kampongsom`, version 1.0.14 (versionCode 15); signature schemes v2 + v3។
- ពេលលេងលើកដំបូង សូមចាំបន្តិចឱ្យផ្ទុកផែនទី និងអគារ (129 chunks)។ បើ FPS ទាប ហ្គេមនឹងបញ្ចុះគុណភាពដោយខ្លួនឯង។

### អ្វីថ្មីក្នុង 1.0.14 · What's new in 1.0.14 (high-resolution ground + foliage textures)
- **រូបភាពដី ភ្នំ ផ្លូវ ដើមឈើ កម្រិតខ្ពស់** (procedural ទាំងអស់ក្នុង `tools/generate_textures.py` — គ្មានរូបក្រៅ):
  - `grass` `rock` `asphalt` `sidewalk` `sand` `forest_floor` ៥១២ → **១០២៤ px**; `bark` ២៥៦ → ៥១២; `tree_leaf` ៥១២ → **១០២៤**; `palm_frond`/`banana_leaf` ៥១២×២៥៦ → **១០២៤×៥១២**។
    (ផ្លូវ ១ tile = ៦ ម, ដី ១ tile = ១០ ម → ស្រួចជាងមុន ២ ដង)
  - Grass: ៣ កម្រិតពណ៌ (ស្រមោល → បៃតង → កំពូលស្មៅភ្លឺ), ស្នាមស្មៅបញ្ឈរ និងចន្លោះងងឹតរវាងគុម្ព។
  - Rock (ភ្នំ): ថ្មប្រផេះ-ត្នោត ស្រទាប់ ស្នាមប្រេះ និងស្លែបៃតងបន្តិច។
  - Asphalt (ផ្លូវ): ខ្សាច់ថ្ម ២ ទំហំ + ស្នាមប្រេះ + បំណែកថ្មភ្លឺ។ Sidewalk: ក្បឿង ៤×៤ មាន bevel និងស្លែតាមថ្នេរ។
  - ដើមឈើ: `tree_leaf` ១៣ គុម្ព ស្លឹក ២ ពណ៌ (ថ្ងៃ/ស្រមោល), `palm_frond` ៤៦ គូស្លឹក, `banana_leaf` ស្លឹកធំ ១០២៤ px; `forest_floor` មានស្លឹកជ្រុះ/ចន្លោះងងឹត។
  - `shaders/terrain.gdshader`: ព្រៃស្រទាប់ ២ scale (macro patch) ដើម្បីកុំឱ្យភ្នំរាបស្មើពណ៌តែមួយ។
- **ពិនិត្យ**: `--import` ✅, smoke `SMOKE_TEST_PASS` ✅, Web export ✅ (index_v17.pck ៤៦.៩ MB), បើកលេងក្នុង browser មើលរូបថត (ផ្លូវ/ឆ្នេរ, ភ្នំ Wat Leu, ទីក្រុង) —
  console មានតែ warning WebGL ។ មិនបានសាកលើទូរស័ព្ទ និងមិនបានវាស់ FPS លើទូរស័ព្ទទេ។

### អ្វីថ្មីក្នុង 1.0.13 · What's new in 1.0.13 (tower facades + stadium)
- **អគារខ្ពស់ពិតប្រាកដជាប៉ម**: OSM ច្រើនសរសេរអគារខ្ពស់ (condo/hotel) ជា `building=house/yes`។
  ឥឡូវ `tools/cpp/ksm_city.cpp` ប្រើកម្ពស់ពិត (Open Buildings 2.5D) ដើម្បីប្តូរ facade: ២២–៣៤ ម → ប៉មបែបសណ្ឋាគារ (style 4),
  ៣៤–៤៦ ម → ៨០% កញ្ចក់ (style 3) / ២០% សណ្ឋាគារ, ៤៦ ម+ → ប៉មកញ្ចក់ (style 3) ជាមួយ podium + ប៉ម setback + antenna។
  លទ្ធផល: ២,៦៩៩ អគារ → ៥៤ chunks, **១៥៩,០៦៦ tris, ២៥.២៥ MB** (ពីមុន ១៣៥,៦៨២ tris)។
- **មហ៊ុនដ្ឋានថ្មី: Preah Sihanouk Provincial Stadium** (`stadium` landmark, ៦,៧៩២ tris) នៅទីតាំងគម្រោងពហុកីឡដ្ឋានខេត្តព្រះសីហនុ
  (10.6541133, 103.6047904) — ទីលានបាល់ទាត់ + ផ្លូវរត់ + កៅអីខៀវ/ក្រហម ២ ជាន់ + ដំបូលក្រោល + ផ្ទាំងពិន្ទុ + បង្គោលភ្លើង ៤។ ជាគោលដៅទី ៣០។
- **មើលឃើញផ្ទាល់ (Web build)**: ថតពីលើផ្ទៃក្រុង (`?at=-1700,620&pitch=40&dist=118`) ឃើញប៉មកញ្ចក់ខៀវខ្ពស់ៗ និង
  អគារអាផាតមិនសសុទ្ធ។ (FPS ៧ ក្នុង browser preview ព្រោះជា software rendering — មិនបានវាស់លើទូរស័ព្ទទេ។)

### អ្វីថ្មីក្នុង 1.0.12 · What's new in 1.0.12 (real building heights)
- **កម្ពស់អគារពិត**ពី Google Open Buildings 2.5D Temporal (ឆ្នាំ 2023, CC-BY 4.0 / ODbL 1.0):
  `tools/fetch_heights.py` ទាញ GeoTIFF (UTM 48N, 0.5 ម) ៨ tile ពី GCS ដោយមិនប្រើ account → grid 5 ម → `assets/map/building_heights.txt`។
  **២,១៨៨ / ២,៦៩៩ អគារ** មានកម្ពស់ពិត (មាត់ ១១.៨ ម, អតិបរមា ៩៩.២ ម; ៤២០ អគារខ្ពស់ ៣០ ម+)។
  ចំណុចសំខាន់: `tools/cpp/ksm_city.cpp` អានឯកសារនេះ; អគារដែលមានកម្ពស់ពិតប្រើកម្ពស់នោះផ្ទាល់ (គ្មាន boost តាម style) —
  លទ្ធផល ១៣៥,៦៨២ tris, ២១.៥៦ MB។ ប៉ម style 2+ (ខ្ពស់ស្រាប់) យកកម្ពស់ធំជាងរវាងពិត និងចាស់។
- Dev args ថ្មីលើ Web/desktop: `?pitch=35&dist=55` (កម្ពស់/ចម្ងាយកាមេរ៉ា)។
- **សាករួច**: បានសាកបញ្ចូលរូបភាពផ្កាយរណប Sentinel-2 (EOX, 10 ម) ជា texture លើដី —
  តែ shader ដីមិនដំណើរការត្រឹមត្រូវលើ WebGL (GL Compatibility) ដូច្នេះមិនបានបញ្ចូលក្នុងជំនួននេះទេ។
- **ដែនកំណត់**: នៅតែមិនមែន photoreal ១០០% ដូច poster — អគារបង្កើតដោយ C++ (procedural) ពី OSM footprint + កម្ពស់ពិត។
  គ្មាន photogrammetry mesh (Google Photorealistic 3D Tiles) ក្នុង APK ព្រោះ plugin Godot ត្រូវការ Forward+ Windows/Linux និងហាម offline។

### អ្វីថ្មីក្នុង 1.0.11 · What's new in 1.0.11 (buildings built in C++, not Python)
- **ផ្ទះ និងអគារបង្កើតដោយ C++** ថ្មី `tools/cpp/ksm_city.cpp` (C++17 គ្មាន library ក្រៅ, GLB writer ផ្ទាល់ខ្លួន):
  `g++ -O2 -std=c++17 tools/cpp/ksm_city.cpp -o tools/cpp/ksm_city && ./tools/cpp/ksm_city` → ២,៦៩៩ អគារ → ៥៤ chunks
  `assets/models/buildings/bld_<cx>_<cz>.glb` (១២២,៥០៩ tris, ១៩.៤៨ MB, ~០.២ វិនាទី)។
  មាន: bevel ជ្រុង, podium + ប៉ម setback, ប៉មមូល ១៦ ជ្រុង, ជញ្ជាំងតាម style, បង្អួច/sill/AC, balcony,
  ដំបូលរាប/ជម្រាល, parapet, rooftop block, antenna។
- **Python ឈប់បង្កើតអគារ**: ដក `add_building` និង helpers ចេញពី `tools/generate_world.py`; វាបង្កើតតែផ្លូវ/ខ្សាច់/ទឹក/overlay
  (១២៩ chunks, ៣៦៩,៩៣៤ tris, ៥៨.១៧ MB) ហើយ `write_manifest()` បន្ថែម key `buildings`។
- **Godot**: `scripts/world_builder.gd` ផ្ទុក `assets/models/buildings` ចូល `city_nodes` ជាមួយ visibility range ដូច city chunks
  (smoke test: ១៨៣ city chunks, ២,៦៩៩ អគារ, `SMOKE_TEST_PASS`)។
- **ដែនកំណត់**: រូបភាព poster ជា render សិល្បៈ (អគារ/ទីតាំងបែប photoreal) — ហ្គេមនេះនៅតែជា GL Compatibility ពី OSM footprint + DEM,
  មិនមែន ១០០% ដូចរូបភាពទេ។

### លេងក្នុង Browser ដោយមិនដំឡើង APK (Web build)
- Export: `../tc/godot/Godot_v4.8-stable_linux.x86_64 --headless --path . --export-release "Web" build/web/index.html`
- រត់ server: `cd build/web && python3 -m http.server 3000 --bind 0.0.0.0` ហើយបើកក្នុង browser (ទូរស័ព្ទ ឬកុំព្យូទ័រ)។
- បញ្ចូល parameter បានដូច Android: `?at=-1902,1767&hour=16.6&face=0` ឬ `?spawn=Sokha%20Beach`។
- ដំណើរការលើ WebGL 2 (GL Compatibility) — ត្រូវការ Internet តែពេលផ្ទុកដំបូង (index.pck ៣៧ MB + index.wasm ៣២ MB)។

### អ្វីថ្មីក្នុង 1.0.10 · What's new in 1.0.10 (real OSM place signs + web playable build)
- **ស្លាកឈ្មោះកន្លែងពិតពី OSM ៣៣៨ កន្លែង** (`tools/generate_pois.py` → `assets/map/pois.json`, Overpass API, ODbL):
  សណ្ឋាគារ ១១០, ភោជនីយដ្ឋាន/ហាងកាហ្វេ ៧៧, ហាង ៥៤, សេវាកម្ម (សាលា មន្ទីរពេទ្យ វត្ត ចតរថយន្តក្រុង…) ៤៩,
  ធនាគារ/ATM ៣២, សាំង ១៦។ បង្ហាញជា Label3D ពណ៌តាមប្រភេទក្នុង `scripts/landmark_builder.gd` (`_add_poi_labels`), ចម្ងាយ ២៣០ ម;
  ឈ្មោះខ្មែរ (`name:km`) បង្ហាញបន្ទាត់ទី ២ បើ OSM មាន។ ឈ្មោះដែលមានលើអគារ OSM រួចហើយ មិនបង្ហាញជាពីរទេ។
- **លេងក្នុង Browser បាន** (Web export, GL Compatibility) — សូមមើលផ្នែកខាងលើ។ ពិនិត្យដោយបើកក្នុង Chromium ពិត៖ ហ្គេមផ្ទុកបាន, ឃើញរង្វង់មូលតោពីរ និងស្លាក "Coolabah" ក្នុងហ្គេម;
  មិនបានវាស់ FPS លើទូរស័ព្ទ។
- **ដែនកំណត់**៖ អគារ និងទីតាំងនៅតែជា procedural ពី OSM (footprint/ផ្លូវ/ឈ្មោះពិត) — មិនមែនម៉ូដែល 3D ដូចរូបថតទេ។

### អ្វីថ្មីក្នុង 1.0.9 · What's new in 1.0.9 (taller, less boxy buildings)
- **អគារខ្ពស់ជាងមុន** (`tools/generate_world.py` → `_tall_height`): អគារកញ្ចក់ (tower) ខ្ពស់ដល់ ១២២ ម,
  សណ្ឋាគារ ៨៨ ម, អគារពាណិជ្ជកម្ម ៥៦ ម, ផ្ទះជួរហាង ៣៨ ម, ផ្ទះ ២២ ម; កម្ពស់កណ្តាល ៧.៦ → **១១.៤ ម**,
  អគារ ≥ ២០ ម កើនពី ~៥០ → **២៦៤** ក្នុង ២,៦៩៩។ កម្ពស់មានប្រែប្រួលបន្តិចតាមអគារ (១២%)។
- **មិនមែនទ្រង់ទ្រាយជ្រុងៗទៀតទេ**: (១) **bevel ជ្រុង** — ជ្រុងខែ្វងទាំងអស់ត្រូវបានកាត់ជាមុខជម្រាលខ្លី (០.៣–១.៤ ម);
  (២) **អគារថ្នាក់ជាន់ (setback tower)** ៦២ កន្លែង — ផ្នែកខាងក្រោមពេញ footprint (podium) + ខ្ពស់ជាងលើសស្តើងជាង ដកចេញពីគែម
  មានដំបូលរាបជា terrace និងរបារព័ទ្ធជុំវិញ; (៣) **ប៉មមូល** ៧ កន្លែង — ប៉មកញ្ចក់ខ្ពស់មានប្លង់រាងពងក្រពើ ១៦ ជ្រុង។
- city chunks កើន ៤៤៧k → ៤៩២k tris, ៧១ → ៧៨ MB។ ទំហំ footprint ពិត (OSM) និងប្លង់ផ្លូវ មិនបានប្ដូរ។
- ពិនិត្យដោយរូបភាព **software rasterizer** (CPU, `preview_city.py` បណ្ដោះអាសន្ន) លើតំបន់ប៉ម — មិនមែនថតពីហ្គេមទេ;
  smoke test + headless import មិនមាន error; មិនទាន់សាកលើទូរស័ព្ទ ឬវាស់ FPS។

### អ្វីថ្មីក្នុង 1.0.8 · What's new in 1.0.8 (full map, drivable car, error fixes)
- **ជួសជុល error**៖ ដក FXAA ចេញ (GL Compatibility មិនស្គាល់ → warning `Screen-space AA is only available...`)
  ហើយប្រើ **MSAA 2x** ជំនួសលើគុណភាព High (កាត់គែមធ្មេញពិតប្រាកដ); Low បិទ MSAA។
- **ផែនទីទាំងមូល (Full map)**៖ ចុចលើ minimap ឬប៊ូតុង **ផែនទី · MAP** (កុំព្យូទ័រ M) → បង្ហាញផែនទី ៣០×៣០ គ.មទាំងមូល
  (PNG ១៤០០×១៤០០ បង្កើតដោយ `tools/generate_fullmap.py` ពី DEM + OSM: ផ្លូវ ៥,៥០១ អគារ ២,៣៩៦ ឆ្នេរ សមុទ្រ ទឹកសាប) +
  ទីតាំងអ្នកលេង គោលដៅ ផ្លូវ និង landmark ២៩; អូស = រំកិល · ＋ − / wheel = ពង្រីក x១–៦ ·
  ចុចចំណុចក្រហម = ជ្រើសគោលដៅ (បិទផែនទីហើយដាក់គោលដៅនោះ) · **បិទ · CLOSE**។ ពេលបើកផែនទី ការដើរឈប់។
- **ឡានបើកមើលទីក្រុង**៖ `scripts/vehicle.gd` — រថយន្តសេដង់ក្រហម (`car_sedan_red.glb`) ចតក្បែរកន្លែងចាប់ផ្ដើម។
  ប៊ូតុង **ឡាន · DRIVE** (កុំព្យូទ័រ E/F) ហៅឡានមកជិតអ្នកលេងហើយបើកភ្លាម; joystick/WASD = បន្ត/ថយក្រោយ + ចង្កូត;
  រត់/Shift = ហ្វ្រាំ; ល្បឿនខ្ពស់បំផុត ~៩៧ គ.ម/ម៉; ឡានដើរតាមកម្ពស់ដី ជម្រាលភ្នំ ហើយជួបអគារ/សមុទ្រ/ទឹកសាប = បុកឈប់;
  កាមេរ៉ាថយក្រោយ ១១–១៣ ម; HUD បង្ហាញល្បឿន (km/h); ចុចប៊ូតុងម្ដងទៀត = ចុះពីឡាន (ឡានឈប់នៅទីនោះ)។
- **ឈ្មោះអគារពិតពី OSM**៖ អគារ ៣២ ដែលមានឈ្មោះក្នុង OSM (ធនាគារ សណ្ឋាគារ ហាង…) មានស្លាកឈ្មោះអណ្តែតលើដំបូល (Label3D, ចម្ងាយ ៣៤០ ម);
  ឈ្មោះជាអក្សរចិន ៣ ត្រូវបានឆ្លងចោល ព្រោះ font ក្នុងហ្គេមគ្មាន glyph ចិន (Label3D error `Parameter "fd" is null` — បានដោះស្រាយ)។
- **ដែនកំណត់**៖ អគារ/វត្ថុនៅតែជា procedural ពី footprint OSM (ទំហំ/កម្ពស់/ពណ៌ប៉ាន់ស្មាន) — **មិនមែន ១០០% ដូចរូបថតពិតទេ**
  (គ្មានរូបថត Google/Street View ព្រោះកម្មសិទ្ធិ); មិនបានឃើញរូបភាពថ្មីលើអេក្រង់ (VM គ្មាន GPU/browser) — ពិនិត្យដោយ smoke test + runtime test headless។

### អ្វីថ្មីក្នុង 1.0.7 · What's new in 1.0.7 (quality fix + cleaner facades)
- **ជួសជុលបញ្ហាគុណភាព "Low"**៖ កាលពីមុនហ្គេមលោត Low/High ទៅមក ហើយជាប់នៅ Low ទោះ FPS ៥១។ ឥឡូវ៖ ខ្ពស់ High ជាលំនាំដើម;
  បញ្ចុះ Low តែពេល FPS < ២០ ជាប់គ្នា ២ ដង (ចាប់ពី ៩ វិនាទីបន្ទាប់ពីបើក) ហើយសាកត្រឡប់ High បានតែ ១ ដងប៉ុណ្ណោះ;
  បើចុចប៊ូតុងគុណភាពដោយដៃ ជម្រើសត្រូវរក្សាទុកក្នុង `user://ksm_settings.cfg`។
- **គុណភាពខ្ពស់ប្រសើរជាងមុន**៖ FXAA (បន្ទាប់បន្សំគែម), ស្រមោលព្រះអាទិត្យចម្ងាយ ១៣០ → ១៧៥ ម,
  city view ១,៥០០ → ១,៨០០ ម, props ១,០៥០ → ១,៣០០ ម, landmarks ២,០០០ → ២,៤០០ ម; Low បន្ថយស្រមោល atlas ១០២៤។
- **ជញ្ជាំងអគារស្អាតជាងមុន**៖ ដកបន្ទះកញ្ចក់បង្អួចដែលដាក់បន្ថែមលើ facade texture (មិនត្រូវគ្នា មើលទៅធ្វើបន្ទាត់ពីរ)
  — បង្អួច/ក្រប/AC ក្នុង texture ត្រូវគ្នាជាជួរ; + ពណ៌អគារ ១២ → ១៦ (លឿង ខៀវ ផ្កាឈូក បៃតង); city tris ៩៣៥k → ៤៤៧k, ទំហំ ១៤១ → ៧១ MB (ផ្ទុកលឿនជាង)។
  ពពកលើមេឃច្រើនជាងបន្តិច (cloud_cover 0.52 → 0.6)។
- **មិនទាន់បានឃើញរូបភាពថ្មី**៖ VM គ្មាន GPU/browser ដូច្នេះមិនបានថតអេក្រង់ទេ; ពិនិត្យដោយ smoke test និង headless import ប៉ុណ្ណោះ។
  មិនប្រើរូបថត Google (កម្មសិទ្ធិ) — អគារ/landmark នៅតែជា procedural ពី OSM។

### អ្វីថ្មីក្នុង 1.0.6 · What's new in 1.0.6 (NPC pedestrians, weapons/items, shop fronts)
- **NPC ដើរតាមផ្លូវ ៣៦ នាក់** — C++ ថ្មី `tools/cpp/ksm_npc.cpp` ជ្រើសផ្លូវពី road samples ពិត ២៣៧,៣៤៦ ចំណុច
  ជិត hotspots ១៨ កន្លែង → `assets/map/npcs.json` (36 routes, 918 points)។ GDScript ថ្មី `scripts/npc_manager.gd`:
  NPC (npc_a red, npc_b yellow, npc_c green — `tools/generate_npcs.py`) ដើរទៅ-មកលើផ្លូវ y តាមដីពិត,
  ដៃជើងមានចលនា, បង្ហាញតែក្នុងរយៈ ៣០០ ម។
- **ម៉ូដែលកាំភ្លើង/របស់របរ ដោយ C++ GLB builder** (`tools/cpp/ksm_objects.cpp`): `weapon_pistol` 232 tris,
  `weapon_rifle` 372 tris, `item_ammo_box` 188 tris, `item_supply_crate` 472 tris — ដាក់ ១២ កន្លែងក្បែរផ្លូវ
  (crate + កាំភ្លើងពីលើ + ប្រអប់ពង្រាក់) ជិត hotspots (របស់របរ គ្មានមុខងារបាញ់/បេសកកម្មនៅឡើយ)។
- **លម្អិតដំបូរល/ហាង**: `shop_awning` 174 tris (សាច់ក្រណាត់ឆ្នូ ៗ + ដែកគ្រោង) និង `shop_sign` 180 tris
  (បន្ទះឈ្មោះហាង) ដាក់លើជញ្ជាំងអគារទិសផ្លូវនៃ shop ២៤០ + sign ២៤០; `roof_ac_unit` 424 tris លើដំបូល ៧៧។
  details.json សរុប ១២៦ → **៧២៩** វត្ថុ; props សរុប ៤,៣៤៦ → **៥,០៧៥** instances។

### អ្វីថ្មីក្នុង 1.0.5 · What's new in 1.0.5 (C++ builds roof objects and loads them into the map)
- **C++ object builder ថ្មី `tools/cpp/ksm_objects.cpp`** (C++17, គ្មាន library ក្រៅ): សរសេរឯកសារ GLB ដោយខ្លួនឯង
  (glTF 2.0 binary writer ក្នុង C++: positions, normals, UVs, vertex colours, materials) និងបង្កើតវត្ថុលើដំបូល
  ៣ ម៉ូដែល: **roof_water_tank** (រង្វាស់ទឹកដែកអ៊ីណុក 556 tris), **roof_solar_heater** (ម៉ាស៊ីនកម្តៅទឹកព្រះអាទិត្យ 516 tris),
  **roof_billboard** (បិទផ្សាយពាណិជ្ជកម្ម 420 tris) — សរុប 1,492 triangles។
- **C++ អានផែនទីពិតដោយខ្លួនឯង** (`assets/map/kampong_som.bin` KSMAP001: DEM + footprint អគារ ២,៦៩៩)
  ហើយដាក់វត្ថុទាំងនោះលើដំបូលរាបរបស់អគារពិត **១២៦ កន្លែង** (រង្វាស់ទឹក ៩១, កម្តៅទឹក ១៧, ប៊ីលបូដ ១៨)
  → `assets/map/details.json`។ Godot load ដូច props.json (MultiMesh) → props សរុប ៤,៣៤៦ → **៤,៤៧២** instances។
- **កំណត់**: នេះមិនមែន GTA V 100% ទេ — គ្មាន Google Street View/រូបថត Google (កម្មសិទ្ធិ), គ្មានឡានបើកបរ/ចរាចរណ៍/កាំភ្លើង/បេសកកម្ម;
  វត្ថុលើដំបូលជា procedural ពី C++ មិនមែនថតពីទីតាំងពិតទេ។

### អ្វីថ្មីក្នុង 1.0.3 · What's new in 1.0.3 (Blender + C++ content pipeline, parked vehicles)
- **យានជំនិះចំណតថ្មី ១១ ម៉ូដែល** គូរដោយ **Blender 4.2** (headless Python, `tools/blender/build_vehicles.py`):
  រថយន្តសេដង់ ៣ពណ៌, hatchback, SUV ៣ពណ៌, pickup ២ពណ៌, **តុកតុក**, ម៉ូតូ — សរុប ~49,000 triangles,
  bevel + smooth shading, 8–10 material ក្នុងមួយម៉ូដែល, export ជា `.glb` (glTF 2.0)។
- **កម្មវិធី C++ (`tools/cpp/ksm_map.cpp`, C++17 គ្មាន library ក្រៅ)** ជាអ្នករៀបចំផែនទី:
  អានគំរូផ្លូវ ២៣៧,៣៤៦ ពី Python + hotspots ១៨, ជ្រើសចំណតរថយន្ត **៨២០** កន្លែង
  (គម្លាតអប្បបរមា ៥.២ ម, ងាប់ទៅតាមផ្លូវធំ/ទីតាំងមនុស្សច្រើន), ពិនិត្យ GLB (container parser:
  accessors/materials/triangles) ហើយសរសេរ `assets/map/vehicles.json` និង `assets/map/models_index.json`។
  Godot load GLB ទាំងនោះចូល MultiMesh ជា cell 1.6 គ.ម (props សរុប ៣,៥២៦ → **៤,៣៤៦** instances, ៣៨ ម៉ូដែល)។
- **dev**: `--at=<x>,<z>` ដើម្បី spawn ត្រង់ចំណុចណាមួយ (Web: `?at=-933.4,-1395.5&hour=16.6&face=0`)។
- **1.0.4 (high-detail pass)**: អគារមានបង្អួចកញ្ចក់ + ក្រប + កន្លែងត្រជាក់ (AC) + បាល់កុន (balcony); យានជំនិះ Blender បាន subdivision + កង់ ៣២ ផ្នែក (tris ~5.7k/คัน, ពី 4.4k); ផ្ទៃក្រុង ~935k triangles (ពី ~400k)។ នៅខ្វះ: រថយន្តឈប់ស្ងាត់ (មិនមានបើកបរ/ចរាចរណ៍), គ្មានកាំភ្លើង/បេសកកម្ម; មិនទាន់ដល់កម្រិត GTA V ពិតប្រាកដ (mobile GL Compatibility 6GB RAM)។

### អ្វីថ្មីក្នុង 1.0.2 · What's new in 1.0.2 (visual upgrade)
- **រូបរាងស្រស់ស្អាតជាងមុន**: មេឃថ្ងៃ/ថ្ងៃលិច/យប់ថ្មី (ពពកមានពន្លឺ និងស្រមោល, ផ្កាយ, ព្រះចន្ទ),
  ទឹកសមុទ្រឆ្លុះមេឃ + ពន្លឺព្រះអាទិត្យរលើក, បង្អួចអគារខ្ពស់ឆ្លុះមេឃ, bloom ពន្លឺចាំង,
  ACES tone mapping, ពន្លឺព្រះអាទិត្យល្អប្រសើរ, រុក្ខជាតិខ្យល់តាម shader ដដែល។
- **ដើមឈើ/ផ្កា/ឆ័ត្រឆ្នេរ/ទូកលេចឡើងពិតប្រាកដ**: ជួសជុល MultiMesh props (1,731 → 3,526 instances)
  ដែលពីមុនត្រូវបានលាក់ដោយ distance culling; បែងចែកជា cell 1.6 គ.ម ដើម្បី cull ត្រឹមត្រូវ។
- **ដើមដូងព័ទ្ធជុំវិញរង្វង់មូលតោពីរ**, ដើមឈើតាមឆ្នេរសំខាន់ៗ ៨ ឆ្នេរ, ឆ័ត្រ/គ្រែអាចារ្យ ៣០៥/៤៨៤,
  តោមាសធំជាងមុន, ខ្សាច់ឆ្នេរលម្អិតតាមដី (24 ម cell)។
- **កាមេរ៉ា/HUD**: កាមេរ៉ាជិតជាងមុនបន្តិច, HUD តូច និងស្អាតជាងមុន, vignette ស្រាល។
- **ពេលលេងលើកដំបូង** អ្នកលេងប្រឈមមុខនឹងតោមាសពីរនៅរង្វង់មូល។
- **មិនបានសាកលើទូរស័ព្ទពិត**: រូបភាពត្រូវបានពិនិត្យដោយ render ហ្គេមជា WebGL (software) ១២៨០×៧២០
  និង smoke test headless ប៉ុណ្ណោះ; FPS លើ realme មិនទាន់វាស់បាន។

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
  - `assets/models/city/` — 129 chunks (2,000 ម): ផ្លូវ asphalt + markings + sidewalk,
    អគារ 2,699 (facade/roof តាម style ពិត + បន្ទប់ទឹក/antenna លើដំបូង), ឆ្នេរ/ស្រះ/ទីលាន
  - `assets/models/landmarks/` — 19 ម៉ូដែល (31 ទីតាំង): តោពីរ, តោមួយ, ក្បាលនាគ, វត្ត, ផ្សារ,
    ស្ថានីយរថភ្លើង, ព្រលានយន្តហោះ, កំពង់ផែ, សណ្ឋាគារ, រមណីយដ្ឋាន, ទឹកធ្លាក់, ឆ្នេរ, ច្រកចូលទីក្រុង…
  - `assets/models/props/` — 32 ម៉ូដែល (ដើមឈើ/ដូង/ចេក/កោះ, ឆ័ត្រឆ្នេរ, គ្រែ, ទូក, ចង្កៀងផ្លូវ, តូបលក់ដូរ…)
  - `assets/models/character/explorer.glb` — តួអង្គមានឆ្អឹង (Torso/Head/ArmL/ArmR/LegL/LegR/Backpack)
    ដើរ/រត់មានចលនាដៃជើង
  - `assets/map/props.json` — 4,346 prop instances (ដើមឈើ/ឆ័ត្រ/ទូក + យានជំនិះចំណត ៨២០) ដាក់តាមឆ្នេរ/ផ្លូវ/សួន/សមុទ្រ (MultiMesh ជា cell 1.6 គ.ម)។
  - `assets/map/vehicles.json`, `assets/map/models_index.json` — បង្កើតដោយ C++ `tools/cpp/ksm_map`។
  - `assets/models/props/{car_*,tuk_tuk,motorbike}.glb` — គូរដោយ Blender (`tools/blender/build_vehicles.py`)។
- **រូបភាព**: 44 texture PNG procedural + normal maps (`assets/textures/`), 6 shaders:
  sky (មេឃថ្ងៃលិច/ថ្ងៃ/យប់ + ពពកមានពន្លឺ + ផ្កាយ/ព្រះចន្ទ), ocean (រលក/ឆ្លុះមេឃ/ពន្លឺព្រះអាទិត្យ/ពពុះឆ្នេរ),
  terrain (sand/grass/rock/forest blend + macro noise), glass tower (ឆ្លុះមេឃ + បង្អួចភ្លឺពេលយប់),
  foliage (ស្លឹក alpha + ខ្យល់), vignette។
- **ជម្រើសសាកល្បង (dev)**: `--spawn=<ឈ្មោះគោលដៅ>` `--at=<x>,<z>` `--hour=<0..24>` `--face=<ដឺក្រេ>` `--yaw=<ដឺក្រេ>`
  (លើ Web ប្រើ `?spawn=Sokha%20Beach&hour=17.6&face=135`)។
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
            generate_character.py, generate_landmarks.py, generate_world.py, optimize_imports.py,
            blender/build_vehicles.py (Blender artist step), cpp/ksm_map.cpp (C++ map compiler)
```

## សាងសង់ឡើងវិញ · Rebuild pipeline (Python 3 + numpy, Pillow, scipy, shapely, osmium)
```bash
python3 tools/extract_map.py /tmp/cambodia.osm.pbf   # OSM PBF + /tmp/dem/*.png → assets/map/*
python3 tools/generate_textures.py                   # 44 PNG textures + coast mask
python3 tools/generate_props.py                      # 32 prop GLBs
python3 tools/generate_character.py                  # explorer.glb
python3 tools/generate_landmarks.py                  # 19 hero landmark GLBs
blender -b -P tools/blender/build_vehicles.py        # 11 vehicle GLBs (Blender 4.2 LTS)
g++ -O2 -std=c++17 tools/cpp/ksm_map.cpp -o tools/cpp/ksm_map
python3 tools/generate_world.py                      # terrain + 129 city chunks + kerb samples
./tools/cpp/ksm_map                                  # → vehicles.json + models_index.json
python3 -c "import sys; sys.path.insert(0,'tools'); import generate_world as g; g.build_props()"   # merge vehicles → props.json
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
