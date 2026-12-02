# MEMORY — Batocera System Manager Web

Proyecto: `batocera_web` v2.0  
Repositorio: `Thundertruck4K/batocera-web-manager`  
Copia local: `D:\PROGRAMACION\PROYECTOS PROPIOS\batocera_web_react`  
Plataforma destino: **Batocera v43+** (Linux, Python 3.12 stdlib)

---

## Stack

| Capa | Tecnología |
|------|-----------|
| Backend | `http.server.BaseHTTPRequestHandler` (stdlib puro, sin Flask) |
| Frontend | React 19 + TypeScript + Vite 6 + Tailwind CSS v4 + Recharts (`frontend/`) |
| Scraping | ScreenScraper.fr, TheGamesDB, IGDB (Twitch) |
| Dependencias | Backend: **cero** — solo stdlib. Pillow opcional para placeholders de logos. Frontend: npm |
| CLI | `--port N` (único flag) |
| Interfaz de respaldo | `templates/index.html` — un solo fichero, sin build; se sirve si el bundle no está compilado |

---

## Estructura

```
batocera_web/
├── app.py                 # ~5780 líneas — servidor HTTP + API REST + scraper + dashboard
├── frontend/              # interfaz React + Tailwind (proyecto Vite independiente)
│   ├── src/               # components, pages, hooks y lib (cliente API tipado)
│   ├── dist/              # bundle compilado (se versiona: el dispositivo no tiene Node)
│   └── package.json
├── templates/
│   └── index.html         # interfaz clásica (HTML + CSS + JS), sirve de respaldo
├── batocera_systems.json  # 220 sistemas oficiales con emuladores y cores
├── tests/                 # 473 tests con pytest
├── docs/                  # logo, capturas y specs de diseño
├── AGENTS.md              # Guía operativa para asistentes de IA
├── install.sh             # Script de instalación (v1.6: sin Flask, instala en `batocera_web/`)
├── .gitattributes         # Fuerza LF en el bundle compilado y en el instalador
├── CHANGELOG.md           # Keep a Changelog
├── LICENSE                # MIT
├── MEMORY.md              # Este archivo
└── README.md              # Documentación de usuario
```

---

## Desarrollo local

El proyecto se trabaja en **un solo repositorio**:

| | |
|---|---|
| GitHub | `Thundertruck4K/batocera-web-manager` |
| Local | `D:\PROGRAMACION\PROYECTOS PROPIOS\batocera_web_react` |
| Backend | `:5001` |
| Interfaz | `frontend/` (Vite en `:5173`) |
| Respaldo | `templates/index.html` |

- No hay repo hermano: `app.py` es único y no hay que propagar el backend a otro sitio.
- Herramientas de desarrollo (fuera de los repos, en `D:\UTILS\batocera_web`): `dev.ps1` / `dev.cmd`
  con los subcomandos `dev`, `backend`, `stop`, `status` y `check`, más
  `check-dev-env.py`, que exige el repo limpio y subido, vigila que los ficheros de shell y el bundle
  compilado no lleven CRLF, y comprueba que el `APP_REPO` del backend y la URL de clone del
  `install.sh` apunten a este mismo repositorio.
- **Nunca hay `push` directo a `master`**: rama `feature/...` o `fix/...` → PR → merge.
- El bundle `frontend/dist/` **se versiona**: el dispositivo Batocera no tiene Node. Hay que
  recompilar (`npm run build`) y subirlos en el mismo commit que los cambios del frontend.
- `npm run dev` hace de proxy de `/api` hacia `BATOCERA_BACKEND` (por defecto `http://127.0.0.1:5000`).
  En desarrollo, `dev.cmd dev` levanta el backend en `:5001` y le apunta con
  `BATOCERA_BACKEND=http://127.0.0.1:5001`.
- En Windows la ExecutionPolicy bloquea los `.ps1`: usar `dev.cmd`. Los `.cmd` se guardan con **CRLF**
  y sin acentos (cmd.exe no los interpreta bien si no).
- `bash` en este entorno es **PowerShell 5.1**: sin `&&`, sin `cmd`, y `npm` se invoca como `npm.cmd`.

---

## Línea de tiempo de cambios

### `44effde` — Estado inicial (v1.2 original)
App funcional con ~1700 líneas de backend, ~2870 de frontend. Instalación por copia manual.

---

### `589bfc7` — docs: add LICENSE, update README to v1.2, expand .gitignore
**Archivos:** `LICENSE` (nuevo), `README.md` (reescrito), `.gitignore` (expandido)

- Licencia MIT agregada
- README actualizado a v1.2: sin Flask, Python 3.12, API reference completa
- `.gitignore` con patrones Python + IDE

---

### `d7b9bff` — fix: path traversal, update install.sh, harden security and UI
**Archivos:** `app.py`, `install.sh`, `templates/index.html`

**Seguridad:**
- Path traversal validado en `DELETE /api/rom/` y `_serve_rom_image`
- `Connection: close` en todas las respuestas JSON

**Scraper:**
- DevID por defecto cambiado de `recalbx` a `batocera_manager`

**Frontend:**
- `uploadBios()` corregido (llamaba `openBiosPanel()` dos veces)
- Selección de nav-item cambiada a `querySelector` (índice frágil)
- `human_size()` con `abs()` para floats negativos

**Instalación:**
- `install.sh` actualizado a v1.2: sin Flask ni Pillow como obligatorios, rutas corregidas

---

### `952fccb` — feat: detect all GPUs (iGPU + dGPU), add nvidia-smi support
**Archivos:** `app.py`, `templates/index.html`

**Backend (`get_gpu_info()` reescrita):**
- Antes: solo detectaba la primera GPU via DRM (`/sys/class/drm/`)
- Ahora: escanea TODAS las tarjetas DRM + ejecuta `nvidia-smi` para GPUs NVIDIA
- `_gpu_from_drm()`: extrae vendor, temp, frecuencia de sysfs por tarjeta
- `_gpu_from_nvidia_smi()`: parsea JSON de `nvidia-smi --query-gpu=... --format=csv,noheader,nounits` para temperatura, uso, VRAM, potencia
- Retorna `gpus[]` con todas las GPUs detectadas + campos `first`/`count` para compatibilidad

**Frontend:**
- Renderiza una dash-card por GPU
- Color del borde por vendor: NVIDIA `#76b900` (verde), AMD `#ff6900` (naranja), otros `#bc8cff` (púrpura)

---

### `d0237c7` — feat: comprehensive BIOS_DB from official batocera-systems source
**Archivos:** `app.py`, `templates/index.html`

**BIOS_DB:**
- Antes: ~30 sistemas hardcodeados con entradas incompletas y algunos MD5 incorrectos
- Ahora: **108 sistemas**, **376 entradas de BIOS** con MD5 extraídos del script oficial `batocera-systems` de Batocera (GitHub upstream)
- Incluye sistemas faltantes: `hikaru`, `naomi2`, `chihiro`, `triforce`, `gamecube`, `psvita`, `segaai`, etc.
- Script generador propio: `generate_bios_db.py` (eliminado post-commit)

**check_bios():**
- Antes: retornaba lista plana → frontend no distinguía "no encontrado" de "sin BIOS"
- Ahora: retorna `{"known": bool, "files": [...]}`
- `known: false` → sistema no está en la base de datos
- `known: true` + `files: []` → sistema conocido sin BIOS requeridas
- `known: true` + `files: [...]` → lista detallada con estado MD5

**Frontend (`renderBios()`):**
- Tres estados diferenciados: "sistema no encontrado", "no requiere BIOS", tabla de verificación
- Adaptado al nuevo formato `data.bios.files`

---

### `feat(HEAD)` — scraping batch, BIOS_DB regenerator, tests, MEMORY update

**Archivos nuevos:** `generate_bios_db.py`, `tests/bios_validator.py`

**Scraping batch programable:**
- Sistema de jobs en background (thread daemon) con cola FIFO
- Endpoints REST: creación, listado, detalle, cancelación
- `do_scrape_system()` extraída como función standalone reusable
- `save_gamelist_entry()` extraída para eliminar dependencia del handler
- UI: tab "Lote múltiple" en modal de scraping, checkboxes por sistema,
  barra de progreso, listado de jobs activos/completados, polling cada 2s
- Backward compatible: endpoint original `/api/scraper/scrape-system` sin cambios

**Script generador BIOS_DB (`generate_bios_db.py`):**
- Descarga `batocera-systems` desde GitHub upstream
- Parsea con `ast` (no regex) para robustez
- Genera `BIOS_DB` y `NOBIOS_PLATFORMS` como código Python ready-to-replace

**BIOS_DB actualizado:**
- De 376 entradas a **705 entradas upstream** (108 sistemas)
- Se regeneró ejecutando `generate_bios_db.py` y reemplazando en `app.py`
- Muchos sistemas ahora tienen MD5s específicos en vez de `None`

**Tests (`tests/bios_validator.py`):**
- `bios_validator.py` compara BIOS_DB local contra upstream
- Reporta sistemas faltantes, entradas extra, diferencias de MD5
- Útil para detectar cuándo regenerar BIOS_DB

---

### `e0f34e2` — fix: case-insensitive BIOS lookup + acknowledge 35 no-BIOS platforms
**Archivos:** `app.py`

**Slug matching:**
- `_bios_key()` normaliza cualquier slug a minúscula + trim antes de buscar
- `_BIOS_LOOKUP`: diccionario combinado `BIOS_DB` + `NOBIOS_PLATFORMS` con claves normalizadas
- `_get_bios_entries()`: helper único para todas las búsquedas
- Previene falsos negativos por mayúsculas/minúsculas o espacios

**NOBIOS_PLATFORMS:**
- 35 plataformas comunes de Batocera que **no requieren BIOS**:
  `3ds`, `amiga`, `amstradcpc`, `arcade`, `atari2600`, `atari7800`, `c64`,
  `famicom`, `fba`, `gamegear`, `gb`, `gbc`, `gc`, `genesis`, `jaguar`,
  `mame`, `mastersystem`, `megacd`, `megadrive`, `n64`, `nes`, `ngp`,
  `pc`, `pce`, `psp`, `sega32x`, `sg1000`, `snes`, `tg16`, `virtualboy`,
  `wii`, `wiiu`, `wonderswan`, `wonderswancolor`, `zxspectrum`
- Ahora muestran "✔ no requiere BIOS" en vez de "sistema no encontrado"

---

## Hardware de desarrollo

| Componente | Modelo |
|-----------|--------|
| Laptop | ASUS TUF Gaming A15 FA506NF |
| CPU | AMD Ryzen 5 7535HS (6C/12T) + Radeon 660M iGPU |
| GPU | NVIDIA GeForce RTX 2050 (4 GB) |
| SO | Batocera 43acu.1 |
| IP | 192.168.1.88 |

### Segundo equipo: HP 1000 (portátil antiguo)

| Componente | Modelo |
|-----------|--------|
| Portátil | HP 1000 Notebook PC |
| CPU | AMD A6-5200 APU with Radeon(TM) HD Graphics (Kaveri, **DCE 11**) |
| Pantalla | LVDS-1 1920×1080 (panel interno) |
| SO | Batocera 43.1 |

Se conectó con la misma instalación de Batocera que el portátil ASUS (la SD es un clon), y **se
quedaba congelado al llegar al escritorio**. La causa no era una sola, sino la configuración de
NVIDIA del otro equipo aplicada a un hardware sin NVIDIA:

1. `custom.sh` desactivaba `20-amdgpu.conf` y `20-radeon.conf` «para que NVIDIA tome el control» →
   en un equipo **sin** NVIDIA se queda sin ningún driver de GPU.
2. `99-nvidia.conf` forzaba `2560x1440` en un panel de 1920×1080 → X sin modo válido (el «bucle de
   sincronización»).
3. `batocera.conf` traía `__GLX_VENDOR_LIBRARY_NAME=nvidia`, `__NV_PRIME_RENDER_OFFLOAD=1` y
   `__VK_LAYER_NV_optimus=NVIDIA_only` → EmulationStation se queda sin GLX.
4. La APU es DCE 11: `amdgpu.dc=0` **no** sirve (no hay motor de display legacy) y dejaría la
   consola sin pantalla. El parche de esa familia es `amdgpu.gpu_recovery=0`.

Solución: el motor de detección de GPU (`tools/gpu_detect.py`), que decide la configuración de X
con el hardware real. Ver la sección «Pantalla y GPU» del README.

---

### `5cf5842` — feat: group duplicate BIOS entries, accordion on BIOS Faltantes, MD5 validation on upload
**Archivos:** `app.py`, `templates/index.html`

**Backend (`_check_bios_grouped()` nueva):**
- Agrupa entradas BIOS por filename: un archivo con 8 MD5s → 1 fila en vez de 8
- `check_bios()`: soporta compatibilidad hacia atrás (elimina `valid_md5s` interno de la respuesta)
- `/api/bios/all`: endpoint completo (para uso futuro)
- `_upload_bios()`: acepta `system` + `file`, calcula MD5 del subido, lo compara contra BIOS_DB, retorna `md5_valid` + `valid_md5s`

**Frontend — ROM & BIOS (sin cambios visuales):**
- `openBiosPanel()` y `renderBios()` mantienen comportamiento original: verifican solo el sistema actual, tabla plana sin acordeón
- Botón "⬆ Subir BIOS" genérico restaurado debajo de la tabla

**Frontend — BIOS Faltantes (acordeón):**
- `renderMissingBios()` ahora renderiza acordeón colapsable por sistema (▶/▼)
- Misma estructura de acordeón que el resto: header clickeable, body expandible
- `uploadSingleBios()` envía `system` + `file` para validación MD5
- Toast indica si MD5 es correcto (✔), incorrecto (⚠) o sin referencia
- Barra de progreso se pinta amarilla si MD5 falla

---

### `current` — edit custom systems, dynamic emulator/core selector, batocera_systems.json, scraper paths fixed
**Archivos:** `app.py`, `templates/index.html`, `batocera_systems.json` (nuevo)

**Edición de sistemas personalizados:**
- `POST /api/update` → `_update_system()`: renombra `.cfg` si cambia el slug (mueve el archivo)
- `GET /api/system/<name>/detail` → `get_custom_system_detail()`: retorna datos + emuladores disponibles
- Botón "✏ Editar" en cada tarjeta de sistema, formulario reutilizado con toggle crear/editar
- Variable global `_editingSystem` trackea el slug original para `old_name` en update

**Base de datos oficial de Batocera:**
- `batocera_systems.json`: 220 sistemas con emuladores y cores, extraído de `table_cache.json` (sitio de compatibilidad oficial de Batocera)
- `GET /api/batocera-systems` sirve el JSON al frontend
- `load_batocera_systems()` carga al inicio, estructura: `{slug: {name, emulators: [{name, libretro, cores, extras}]}}`

**Selector dinámico de emulador/core:**
- Dropdown de sistema referencia (220 opciones) auto-completa nombre, slug, ruta ROM, theme
- Emulador se filtra por sistema seleccionado
- Si el emulador es `libretro`: muestra selects de core y cores adicionales (multi-select tag)
- Si es standalone (dolphin, pcsx2, model2, etc.): campos core/extra se ocultan automáticamente
- `onEmulatorChange()`, `populateCores()`, `applyRefSystem()` en frontend

**Scraper — imágenes en carpeta plana del sistema:**
- `_scraper_download()`: todos los sources (SS, TGDB, IGDB) guardan en `roms_base/<rom_stem>.png` (sin subcarpeta `media/`)
- `meta["image_path"]` = `"./<rom_stem>.png"` en los tres sources

**`save_gamelist_entry()` con `ET.indent()`:**
- Reemplazado `minidom.parseString().toprettyxml()` por `ET.indent()` (Python 3.9+)
- Evita caracteres escapados incorrectamente y pérdida de datos por round-trip frágil
- Soporta campos `year` → `releasedate`, omite valores `None`

**Frontend — refresh ROM tras scrape:**
- `scraperDownload()` actualiza `currentRoms[].has_image` en memoria
- Si el modal ROM está abierto, re-ejecuta `showRomDetail(romIdx)` para reflejar cambios inmediatamente

---

### `95243de` — feat: fan monitor in dashboard (hwmon RPM + animated SVG + failure alerts)

**Archivos:** `app.py`, `templates/index.html`, `README.md`

**Backend:**
- `get_fans()`: escanea `/sys/class/hwmon/hwmon*/fan*_input`, extrae RPM, label, min, flags fault/alarm
  y deriva estado: `ok` / `stopped` (RPM=0 o RPM < min) / `fault` (flag fan*_fault=1)
- Endpoint nuevo `GET /api/fans`
- `get_dashboard()` incluye `fans` en el payload

**Frontend:**
- Fila "Ventiladores" en el dashboard con tarjetas por ventilador
- SVG animado (3 aspas) cuya velocidad de giro escala con las RPM; se pausa si está parado/falla
- RPM en vivo, badge de estado OK/FALLO/DETENIDO con color (verde/rojo/amarillo)
- Banner de alerta superior si hay fallo o ventilador detenido
- Toast de notificación al transicionar ok → fault/stopped (una sola vez por fan)
- Polling independiente cada 1s (`_fanTimer`) mientras el panel dashboard está activo;
  se limpia al cambiar de panel

---

### `95243de` — feat: braille graphs (btop style) in dashboard, dashboard as default panel

**Archivos:** `templates/index.html` (dashboard Fila 3 reescrita)

**Gráficos braille (estilo btop):**
- `brailleGraph(values, height)`: dibuja línea de valores sobre grid braille Unicode
  (U+2800..U+28FF), conectando puntos, 2 muestras por carácter
- `collectHist()`: acumula historial en el frontend — disco (`pct` por mount, 40 muestras),
  red (delta de `rx_raw`/`tx_raw` → bytes/s, 40 muestras), procesos (CPU% por pid, 30 muestras)

**Almacenamiento:** barra sólida reemplazada por línea braille del historial de uso,
color verde/amarillo/rojo según pct

**Red:** texto de totales reemplazado por tasa viva (`fmtRate`) + 2 gráficos braille dinámicos
(↓ verde, ↑ accent) por interfaz

**Procesos:** sparkline braille de CPU% por proceso con color por nivel (rojo>50 / amarillo>20)

**Efectos:** `.braille` con `text-shadow: currentColor` (glow) y `@keyframes brailleGlow`
(pulso de brillo en cada actualización)

**Dashboard como panel inicial:**
- `panel-dashboard` y nav "Dashboard" ahora tienen `active` (antes `panel-add`)
- `init()` llama a `initDashboard()` al arrancar (carga datos + timer de ventiladores)
- Topbar por defecto: "📊 Dashboard / Estado del sistema en tiempo real — Batocera"
- GPU: solo tarjeta NVIDIA, deduplicada por vendor (descarta duplicados DRM y AMD)

---

### `95243de` — Roms & BIOS overhaul: rutas Batocera, devid opcional, validación de subidas

**Archivos:** `app.py`, `templates/index.html`, `README.md`

**Scraper ScreenScraper (replicando Batocera exacto):**
- `SS_API` → `https://api.screenscraper.fr/apiv2` (antes `www.screenscraper.fr/api2`)
- `SS_SYSTEMS` reemplazado por mapa completo de `screenscraper_platformid_map` (c64=66, lynx=28, sg1000=109, snes=4…)
- `ss_search_game()` reescrita: `jeuInfos.php` con `md5`/`crc`/`romtaille`/`systemeid`/`romtype=rom` (hash solo si archivo ≤128 MB), fallback `jeuRecherche.php` por nombre limpio
- Exige `devid`/`devpassword` reales (con cuenta normal SS responde 403); mensaje amigable si faltan
- `get_scraper_config()`: lee `global.scrapper.devid`/`devpassword`, normaliza región (`world`→`wor`)

**Imágenes estilo Batocera (`getSaveAsPath` de batocera-emulationstation):**
- `SS_MEDIA_LAYOUT`: mapea tipo→(carpeta,sufijo) — `mixrbv1/ss/box-2D→images/-image`, `box-3D→-box`, `box-2D-back→-boxback`, `wheel→-wheel`, `marquee→-marquee`, `fanart→-fanart`, `video→videos/-video`, `manual→manuals/-manual`
- `batocera_media_path()`: devuelve `(dest, "./images/<stem>-<sufijo>.<ext>")`
- `ss_media_url()`: preferencia de región (region→wor→us→eu→jp), extensión real del medio
- `do_scrape_system()` y `_scraper_download()` guardan cada tipo en su ruta/sufijo sin sobreescribirse
- `download_image_generic()` con cabecera `Referer` para medios de ScreenScraper
- `save_gamelist_entry()`: soporta `subpath` (ROMs en subcarpetas → `./sub/file.ext`)
- `_serve_rom_image` + `/api/rom-image-info`: fallbacks a sufijos Batocera (`-image`, `-thumb`, `-box`…) en `images/`

**Subidas seguras:**
- `get_system_extensions()`: lee extensiones por sistema de `/usr/share/emulationstation/es_systems.cfg` + `es_systems_*.cfg` custom
- `_upload_rom()`: rechaza extensiones no permitidas (lista en la respuesta)
- `_upload_bios()`: respeta subcarpetas de `file` (`neocd/neocd_f.rom`) + guard de path traversal

**Frontend:**
- Campos `devid`/`devpassword` opcionales en Config y tabs single/system/batch del scraper
- `batchRenderSystems()`: nombre con `min-width:0` + conteo de ROMs por sistema
- Helpers backend nuevos: `crc32_file()`, `_ss_fetch_json()`, `_ss_quota()`, `_ss_parse_jeu()`

**Verificado en máquina (192.168.1.91):** SS sin devid→error amigable, IGDB funciona end-to-end (imagen en `images/Aladdin (Spain)-image.jpg` + gamelist correcto), rechazo de `.txt` para snes, subida BIOS a `neocd/` y guard traversal OK.

---

### `c64b7c2..ae45171` — 7 arreglos de fondo (TDD, 42 → 76 tests)

Cada tarea es un commit atómico con su test; la historia completa se verificó
commit a commit en un worktree temporal (todos GREEN).

| # | Arreglo | Commit |
|---|---------|--------|
| 1 | Reinicio **manual** de ES: `POST /api/es/restart` + flag `restart_pending` en `get_es_status()`; se marca al crear/editar/borrar sistemas | `c64b7c2` |
| 2 | Skip de BIOS persistido en `batocera_manager_bios_skipped.json` (antes solo en memoria); nuevos endpoints `unskip` y `skipped` | `f1b11b6` |
| 3 | `_detect_configgen_path()`: `python_path` se detecta por glob (`python3*`) en vez de hardcodear `/usr/lib/python3.12/...` | `f8b1aea` |
| 4 | `get_system_extensions()`: una definición de usuario **reemplaza** a la integrada (no se unen) — semántica de EmulationStation | `7a919e1` |
| 5 | `delete_custom_system()`: `DELETE /api/system/<name>` borra solo ese `<system>`; el `.cfg` se elimina solo si queda vacío | `a131c3a` |
| 6 | `_scraper_start_lock`: comprobación + arranque atómicos en `_start_batch_worker` (dos peticiones podían crear dos workers) | `dd2fd26` |
| 7 | `tests/bios_validator.py`: `_norm_md5()` admite `md5` como lista (upstream) y `sorted()` tolera `None` | `ae45171` |

Notas:
- `restart_emulationstation()` usa `batocera-es-swissknife --restart` y **nunca se
  invoca solo**: interrumpe la UI en pantalla, solo va vía endpoint/botón.
- Tests nuevos: `test_es_restart`, `test_bios_skip`, `test_configgen`,
  `test_extensions`, `test_system_delete`, `test_batch_worker`,
  `test_bios_validator`.

---

### `39fcbb6..d879251` — Sidebar rediseñado + paleta a WCAG AA (TDD, 95 → 107 tests)

Objetivo: dashboard "más atractivo, útil y ágil". Fase 1: sidebar + paleta app-wide. Sin dependencias nuevas.

| # | Cambio | Commit |
|---|--------|--------|
| 1 | Paleta `:root` a WCAG AA: `--text3` `#6b7394` → `#868fb2` (contraste 4.05 → 5.5 sobre `--bg`; 3.42 → 5.0 sobre `--panel`) | `39fcbb6` |
| 2 | Sidebar: emojis → iconos SVG inline (Lucide), logo SVG, item activo "Variante C" (gradiente tenue + borde acento + glow), separadores de sección con `::after` | `d879251` |

- Tests nuevos: `test_theme_contrast.py` (contraste WCAG sobre `:root`), `test_sidebar_ui.py` (estructura del sidebar). Total **107**.
- Verificado sobre la app real servida (computed styles): 8 `.nav-item`, 9 `<svg>`, 0 `<span class="icon">`, item activo con `linear-gradient` + borde acento + glow, y **uno solo** tras cambiar de panel.
- Referencia visual: `docs/superpowers/specs/2026-10-16-sidebar-mockup.html`.

---

### `90e91e4..1f1be0a` — Reinicio de ES, sidebar re-semantizado y landing + dashboard (TDD, 107 → 134 tests)

Objetivo: dashboard "más amigable y atractivo para GitHub". Sin dependencias nuevas.

| # | Cambio | Commit |
|---|--------|--------|
| 1 | Botón "Reiniciar ES" (tarjeta + barra superior) y aviso global de cambios sin aplicar; `GET /api/es/status`; ES **nunca** se reinicia solo | `90e91e4` |
| 2 | Sidebar de 8 ítems sueltos → 5 bloques / 6 destinos; "BIOS Faltante" como pestaña dentro de "ROMs & BIOS"; "Vista Previa XML" inline en crear/editar | `0661a7d` |
| 3 | Backend de analítica de juego: `find_user_art` (arte de usuario primero), `collect_play_stats` (playcount/lastplayed/playtime), `pick_random_game`; endpoints `/api/game-stats` y `/api/random-game` | `b481acd` |
| 4 | Landing animado (loader SVG, hechos reales, saltable y recordable) | `5a09f57` |
| 5 | Dashboard: hero con saludo y cifras, card de juego al azar y analítica (más jugados + gráfica de actividad) | `1f1be0a` |

- Tests nuevos: `tests/test_es_ui.py`, `tests/test_nav_merge.py`, `tests/test_game_stats.py`, `tests/test_landing_dashboard.py`. Total **134**.
- Datos honestos: "horas de uso" solo si `gamelist.xml` trae `<playtime>`; si no, se muestran partidas y actividad por `lastplayed` (rotulado "tiempo no registrado"). No se inventan horas.

---

### `b481acd..ffbb093` — RetroAchievements: récords personales (TDD, 134 → 155 tests)

| # | Cambio | Commit |
|---|--------|--------|
| 1 | Settings `ra_user` / `ra_api_key` / `ra_enabled` + cliente HTTP `_ra_get` (auth por query `z`/`y`/`u`) con caché de 10 min | `aff0d33` |
| 2 | Normalizadores: `ra_profile`, `ra_recent_achievements`, `ra_completion`, `ra_awards` | `6b50390` |
| 3 | `get_retroachievements` (cacheado, `configured`/`ok`) + endpoints `/api/retroachievements` y `/api/retroachievements/test` | `b215fe4` |
| 4 | Tarjeta de configuración en **Ajustes** (usuario, Web API Key, toggle, probar conexión) | `2c12d06` |
| 5 | Tarjeta "Récords personales" en el **Dashboard** (avatar, puntos, dominados, últimos logros) | `ffbb093` |

- Nunca se usa la contraseña de RA: solo usuario + **Web API Key**.
- Si no está configurado o desactivado, **no se toca la red** y el dashboard invita a configurarlo.

---

### `32d1297..13a3e04` — Asistente de BIOS legal-primero (TDD, 155 → 165 tests)

Enfoque **legal-primero** elegido por el usuario: la app **no incluye ni sugiere
fuentes de BIOS**. Para cada BIOS faltante ofrece:

| # | Cambio | Commit |
|---|--------|--------|
| 1 | Backend: `github_bios_search_url`, `download_bios_from_url` (solo http/https, límite 64 MiB, ruta validada, MD5 verificado), `_bios_urlopen` y endpoint `POST /api/bios/fetch` | `e322519` |
| 2 | UI: enlace `🔎 GitHub` por BIOS, botón `⬇ URL` (`fetchBios`), aviso legal en la tarjeta | `13a3e04` |

- Reutiliza `BIOS_DB` / `_check_bios_grouped` / `/api/bios/missing` y la tarjeta existente.
- La descarga es siempre desde una URL que el usuario pega; la app no trae fuentes.
- Sin dependencias nuevas.

---

### `f3ef985..` — Fix: el dashboard no mostraba los récords de RetroAchievements

**Bug reportado:** el usuario puso credenciales, "Probar conexión" decía "correcto",
pero el dashboard no mostraba nada.

**Causa raíz:** `ra_enabled` nacía en `False` y `get_retroachievements` exigía el
interruptor, mientras `/api/retroachievements/test` lo ignoraba. Feedback
contradictorio ("conectado" + dashboard vacío sin explicación).

**Arreglo:**
- `DEFAULT_SETTINGS["ra_enabled"] = True` (configurar credenciales implica querer verlos).
- `get_retroachievements` ahora distingue `configured` (hay credenciales) de
  `enabled` (interruptor activo), y `ra_test()` informa ambos.
- El dashboard tiene un estado explícito **"desactivado"** con botón
  **Activar récords** (`enableRetro`), y "Probar conexión" avisa si está apagado.
- Tests: 165 → **170**.

---

### Fix — el progreso del batch se quedaba clavado en 0%

**Bug reportado:** en el scraper batch se veía que estaba trabajando (el ROM
actual iba cambiando) pero el `%` no pasaba de 0 y saltaba a 100 al terminar.

**Causa raíz (reproducida en el dispositivo):** `job["progress"]` se calculaba
como `int(_sys_done / total_systems * 100)`, es decir **solo al completar un
sistema entero**. Con un único sistema la barra quedaba en 0% durante todo el
scrape (26 s en la reproducción: `0%…0% → 100%`). El worker **ya** rastreaba el
avance por ROM (`progress_raw`, `partial`) pero la API no lo exponía y la UI no
lo pintaba.

**Arreglo (TDD):**
- `_batch_progress(systems_done, total_systems, current, total)`: combina los
  sistemas terminados con la fracción del sistema en curso (tope 99 hasta que el
  job finaliza; el 100 se reserva para "completado").
- `progress_cb` recalcula `job["progress"]` en **cada ROM** y guarda
  `progress_raw=[actual,total]` y `partial={ok,fail,skip}` (contadores en vivo,
  sin la lista de errores).
- `_scraper_batch_list` / `_scraper_batch_detail` exponen `progress_raw` y `partial`.
- UI (`scraperBatchRefresh`): la barra avanza ROM a ROM; etiqueta
  `Scrapeando <sistema> → <ROM>` (o `Escaneando <sistema>…` mientras escanea) y
  contadores OK/fallos en vivo; la fila del job muestra el ROM actual.
- Tests nuevos: `tests/test_batch_progress.py` (unidad + integración del job).
- Tests: 170 → **175**.

Verificado en el dispositivo: `0 → 14 → 28 → 42 → 57 → 71 → 85 → 100`.

**Observado, no incluido (fuera del alcance del fix):**
- ~~La pestaña "Por sistema" del scraper es **síncrona** (pinta 5% y salta a 100%,
  sin progreso real).~~ → **RESUELTO**: la pestaña "Sistema completo" ahora crea un
  job de lote con un único sistema (`POST /api/scraper/batch` con
  `systems: [_scraperCurrentSystem]`) y hace polling real cada 2 s con
  `scraperJobView()` — misma barra y contadores que el lote múltiple. El endpoint
  síncrono `/api/scraper/scrape-system` se conserva por compatibilidad.
- ~~Sistemas sin mapear a ScreenScraper (`SS_SYSTEMS` con valor `0`, p. ej.
  `triforce`) fallan con `HTTP 400: Champ systemeid obligatoire si aucun CRC`.~~
  → **RESUELTO**: `skip_jeuinfos` (`app.py`) salta `jeuInfos.php` cuando no hay
  CRC y cae directo a `jeuRecherche.php`, que no exige `systemeid`.

---

### `49ba312..` — Rediseño de las tarjetas al lenguaje visual de mono-charts

**Petición:** sustituir las tarjetas del manager por componentes tipo
[amicro.dev/mono-charts](https://amicro.dev/mono-charts), dándoles color.

**Decisión clave:** mono-charts es React + `motion/react` + Recharts; este proyecto no tiene
paso de build ni dependencias, así que **se reimplementa el lenguaje visual** en CSS/JS puro
en lugar de instalar nada:

| Pieza | Implementación |
|-------|----------------|
| Contenedor | Radio 24 px (`--mono-radius`), color por tarjeta vía `--card-accent` |
| Stage interior | Radio 14 px (`--mono-stage-radius`), con brillo interno (`--mono-inner-hi`) |
| Velocímetro | Arco de 240° (de las 7 a las 5 en punto, por arriba), `pathLength=100` + `stroke-dasharray` |
| Área / sparkline | Curva monótona propia (cúbica de Fritsch-Carlson, equivalente a Recharts `type="monotone"`) con degradado |
| Donut | `pathLength=100`, tapa blanda, gap 7, centro con valor y paleta `--mono-p1..p6` |
| Barras | Filas redondeadas (radio 0 8px 8px 0) con degradado de acento |

- Objeto `MonoCharts` (IIFE) dentro de `templates/index.html`.
- Las cabeceras pasan a mayúsculas con tracking y el icono se convierte en píldora de acento: así
  también las tarjetas estáticas (Ajustes) reciben color sin tocar su HTML.
- Se eliminaron los gráficos sustituidos (tacho con aguja, tanque de líquido) y su CSS muerto.
- Los KPIs pasaron a sparkline de área con historial móvil de 40 muestras en el cliente.
- La fila de almacenamiento usa donut de reparto + filas de barras; la de actividad, área monótona.
- Tests: 425 → **438** (`tests/test_mono_charts.py`, 13 tests nuevos).

---

## Issues conocidos

1. **Infraestructura de pruebas** — 438 tests (`pytest`, `tests/`, 41 ficheros) sin linting ni typechecking
2. **ScreenScraper sin devid** — SS exige `devid`/`devpassword` de desarrollador (la cuenta normal da 403). El gestor los acepta opcionales; sin ellos usar TGDB/IGDB
3. **Cache de ROMs en memoria** — `_rom_cache` con TTL de 60s, no persiste entre reinicios del servidor
4. **Settings sin cache** — Se lee el JSON en cada request
5. **Sin autenticación** — El servidor expone toda la API sin protección
6. **Sin HTTPS** — Tráfico en texto plano
7. **BIOS_DB no incluye todos los sistemas MAME** — Los BIOS de arcade/MAME están dentro de los ROMs ZIPs, no se verifican separadamente
7b. ~~**Credenciales del scraper expuestas en claro**~~ — **RESUELTO**: `GET /api/scraper/config`
   y el campo `cfg` de `POST /api/scraper/search` devuelven las 7 credenciales (`ss_user`,
   `ss_password`, `ss_devid`, `ss_devpassword`, `tgdb_apikey`, `igdb_client_id`,
   `igdb_client_secret`) **enmascaradas**, con un indicador `<campo>_set` de si cada una está
   configurada. El guardado es write-only: una máscara conserva lo que había, y vaciar un campo
   solo borra si el cliente manda `clear: true`. `get_scraper_config()` sigue devolviendo las
   credenciales reales (se usan para hablar con ScreenScraper / TheGamesDB / IGDB): solo se
   enmascara lo que sale por HTTP
8. ~~**La Web API Key de RetroAchievements viaja en `/api/settings`**~~ — **RESUELTO**: `/api/settings`
   la devuelve enmascarada (`abcd••••••••wxyz`) con un indicador `ra_api_key_set`, y al guardar se
   comporta como solo-escritura (si no tocas el campo no se pierde; si lo vacías la borra). El
   endpoint además solo expone claves conocidas de `DEFAULT_SETTINGS`. **Pendiente**: la API en sí
   sigue sin autenticación (ver 5/6), que es el problema de fondo.
9. **`POST /api/settings` acepta rutas sin validar** — `batocera_conf`, `roms_base`, `themes_user`,
   `themes_sys`, `es_cfg_dir` y `app_path` son ajustes escribibles y el endpoint solo filtra por
   `DEFAULT_SETTINGS`: cualquiera en la LAN puede hacer que el servidor lea o escriba en rutas
   arbitrarias. Es preexistente y es el mismo problema de fondo que 5/6 (la API no tiene
   autenticación), no un fallo del enmascarado. **Pendiente de decidir**: proteger el endpoint
   rompería la edición de rutas que ofrece la propia interfaz, así que lo natural es validar
   (permitir solo rutas bajo `/userdata`) o resolverlo cuando haya autenticación.

---

## Cómo contribuir / Próximos pasos

Ver `README.md` → Roadmap y `AGENTS.md` → guía operativa.

El plugin `superpowers` está instalado en `C:\Users\mateo\.minimax\plugins\superpowers/`
(port de https://github.com/obra/superpowers v7.0.1, MIT). Sus 15 skills aparecen en
el catálogo como `superpowers:<name>` (p. ej. `superpowers:brainstorming`,
`superpowers:writing-plans`, `superpowers:executing-plans`). Flujo: `brainstorming`
→ `writing-plans` (specs y planes en `docs/superpowers/`) → `executing-plans`.

Áreas prioritarias (estado real a v1.4):
- **Autenticación básica opcional** — pendiente
- **Autenticación de la API** (la Web API Key y las credenciales del scraper ya se enmascaran) — pendiente
- **Enmascarar las credenciales del scraper** (`ss_password`, `tgdb_apikey`, `igdb_client_secret`) — **hecho** (`/api/scraper/config` y `/api/scraper/search`, con guardado write-only)
- **Backup/restore de `es_systems_*.cfg`** — pendiente
- Validación de `BIOS_DB` contra upstream — **hecho** (`tests/bios_validator.py`, `generate_bios_db.py`)
- Scraping batch programable — **hecho** (jobs en background con cola FIFO)
