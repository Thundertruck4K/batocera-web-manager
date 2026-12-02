# Batocera System Manager Web — Agent Guide

> **Este repo es el proyecto único.** Interfaz React + Tailwind CSS, backend Python puro y la
> interfaz clásica de un solo fichero (`templates/index.html`) como respaldo.

## Entorno de desarrollo local (una instancia)

El proyecto se trabaja en **un solo repositorio**:

| | |
|---|---|
| GitHub | `Thundertruck4K/batocera-web-manager` |
| Local | `D:\PROGRAMACION\PROYECTOS PROPIOS\batocera_web_react` |
| Backend | `:5001` |
| Interfaz | `frontend/` (Vite en `:5173`) |
| Respaldo | `templates/index.html` |

- No hay repo hermano al que propagar el backend: `app.py` es único.
- Herramientas de desarrollo, fuera de los repos, en `D:\UTILS\batocera_web`: `dev.ps1` / `dev.cmd`
  (`dev`, `backend`, `stop`, `status`, `check`) y `check-dev-env.py`, que exige el repo limpio y
  subido, vigila que el bundle y los `.sh` no lleven CRLF y comprueba que el `APP_REPO` del backend
  y la URL de clone del `install.sh` apunten a este mismo repositorio.
- **Nunca `push` directo a `master`**: rama `feature/...` o `fix/...` → PR → merge.
- `frontend/dist/` **se versiona** (el dispositivo no tiene Node): recompila con `npm run build` y
  sube el bundle en el mismo commit que los cambios del frontend.
- Windows: la ExecutionPolicy bloquea los `.ps1` → usa `dev.cmd`. Los `.cmd` necesitan **CRLF** y sin
  acentos. El `bash` de este entorno es **PowerShell 5.1** (sin `&&`, sin `cmd`, `npm` → `npm.cmd`).

## Run

- Start server: `python3 app.py` (default port 5000, listens on `0.0.0.0`)
- Custom port: `python3 app.py --port 5001`
- No dependencies required — pure Python stdlib HTTP server (`http.server.BaseHTTPRequestHandler`)
- PIL/Pillow is optional (placeholder logo generation; install with `python3 -m pip install pillow --break-system-packages`)

## Platform

- Linux-only, runs on **Batocera v43+**. Reads `/proc/stat`, `/proc/cpuinfo`, `/sys/class/thermal`, etc.
- All paths are under `/userdata/` (persistent storage). Defaults:
  - System CFGs: `/userdata/system/configs/emulationstation/es_systems_<slug>.cfg`
  - Settings: `/userdata/system/batocera_manager_settings.json`
  - ROMs: `/userdata/roms/<system>/`
  - Themes: `/userdata/themes/<theme>/<slug>/art/logo.png`
  - Autostart: `/userdata/system/custom.sh` (marker `# [batocera-manager]` / `# [/batocera-manager]`)
  - `python_path` default: detectado por glob (`/usr/lib/python3*/site-packages/configgen/emulatorlauncher.py`); fallback `python3.12`
- After creating a system CFG, restart ES: `batocera-es-swissknife --restart` (también `POST /api/es/restart`; `get_es_status()` expone `restart_pending`)
- **Node.js en el dispositivo (opcional)**: la Batocera de desarrollo tiene Node v26 LTS en
  `/userdata/system/node/current` (enlazado en `/usr/bin/node` y `/usr/bin/npm`). Se instaló desde el
  tarball oficial de nodejs.org porque Batocera es **Buildroot** y no tiene `apt`/`dpkg`: no se puede
  instalar nada por gestor de paquetes. El bloque `# [batocera-node]` de
  `/userdata/system/custom.sh` rehace los enlaces en cada arranque (la partición `/usr` es un overlay
  que se pierde al reiniciar). Con eso se puede recompilar el frontend en la propia consola:
  `cd /userdata/system/batocera_web/frontend && npm ci && npm run build` → el bundle sale con los
  **mismos hashes** que el versionado en el repo. **No hace falta para usar la app**: el despliegue
  normal sigue siendo subir `frontend/dist/` ya compilado.
  - `install.sh` (v1.6) sabe instalarlo solo: descarga el tarball oficial, **verifica el sha256
    contra el `SHASUMS256.txt`**, lo deja en `$BASE_DIR/node/current` y escribe el bloque
    `# [batocera-node]`. Se fuerza con `BM_NODE=install`; `BM_NODE=skip` lo salta; por defecto
    (`auto`) pregunta, y sin terminal interactiva no instala nada.
- **Git en el dispositivo (opcional)**: Batocera es Buildroot y **no trae git**. Se instaló con
  **micromamba** (binario estático) contra el canal `conda-forge`: el entorno queda en
  `/userdata/system/mamba/envs/git` y se enlaza en `/usr/bin/git`. El bloque `# [batocera-git]` de
  `/userdata/system/custom.sh` rehace el enlace en cada arranque (la partición `/usr` es un overlay
  que se pierde al reiniciar). Ojo: el paquete de conda-forge arrastra ~250 MB (Perl, OpenSSL,
  curl…), aunque la caché de paquetes se borra al terminar.
  - `install.sh` (v1.6) lo instala solo si falta: descarga micromamba, **verifica su sha256** contra
    el hash fijado en el script, crea el entorno con `micromamba create` y escribe el bloque
    `# [batocera-git]`. Se fuerza con `BM_GIT=install`; `BM_GIT=skip` lo salta; por defecto
    (`auto`) avisa de que falta y lo instala.
  - El `sha256` de micromamba 2.10.0 está **contrastado con la API de anaconda.org** para
    `linux-64`, `linux-aarch64` y `linux-ppc64le` (no hay build para `armv7l`).

## Architecture

- **Single-file backend**: `app.py` (~5780 lines) — HTTP handler, dashboard, scraper (ScreenScraper.fr, TheGamesDB, IGDB), autostart manager
- **Frontend React**: `frontend/` — React 19 + TypeScript + Vite 6 + Tailwind CSS v4. El backend sirve
  `frontend/dist/` cuando está compilado; si no lo está, cae a la interfaz clásica de un solo fichero
  (`templates/index.html`), que sigue siendo el respaldo. Ver «Frontend» más abajo.
- **Paquete `romtools/`**: el backend ya no es un solo fichero. `app.py` sigue siendo el servidor
  HTTP, pero la seccion **Herramientas** (DAT, renombrado y formatos) vive en el paquete
  `romtools/` (stdlib puro: `dats`, `identify`, `naming`, `sets`, `rename`, `formats`, `library`,
  `faltantes`). Se importa
  de forma protegida (`HAS_ROMTOOLS`): si el paquete no esta en la consola, la API responde con un
  error claro y el resto de la app no se cae. `python3 -m romtools dats --install` baja los DAT y
  `python3 -m romtools utilidades --install` deja listas las utilidades de conversion.
  - **El nombre destino es el del DAT**, como en Romulus Manager; la composicion propia solo es
    el respaldo cuando no hay DAT.
  - **La eleccion de variante se hace dentro del mismo juego**: el titulo y el disco identifican
    un juego (`sets.game_key`), la region no. Si se compararan juegos distintos por region, un
    juego con mejor region se llevaria el renombrado de otro que comparte subtitulo.
  - **El hash tiene presupuesto** (512 MB por tanda): hashear 42 GB de ROMs es eterno, asi que el
    emparejamiento barato (nombre + tamano) va primero y se avisa cuando no se ha verificado.
  - **Los discos de Wii se cruzan por el codigo de juego, no por el hash del DAT**: el DAT de
    Wii hashea la ISO de 4,7 GB y el volcado (WBFS) son 620 MB, asi que sus hashes nunca
    coinciden. El cruce real es el **codigo de juego**, que va dentro del disco y en el serial
    del DAT (`RVL-REXP-EUR`). La informacion del disco se localiza por el marcador `MD5#`
    (esta en un sitio fijo del bloque) y de ahi salen el codigo (4 letras + fabricante), el
    hash MD5 del juego y el titulo. **La region va en el ultimo caracter del codigo**
    (E=USA, P=Europe, J=Japan), asi que el codigo ya dice la region.
  - **El DAT bueno de Wii es el de `metadat/redump/`**: el de `dat/` (el que genera gametdb)
    tiene 8464 entradas y **ningun hash**, solo nombres y seriales. Con el de `metadat` el
    cruce por codigo sale con los 3817 juegos y sus hashes.
  - **En Wii cada juego es una carpeta** (`Juego [REXP01]/REXP01.wbfs`), no un fichero suelto:
    el plan de renombrado tiene que ver esas carpetas, renombrar la carpeta (no el fichero de
    dentro) y actualizar la ruta del `gamelist.xml`, que lleva el nombre de la carpeta.
  - **Los trabajos largos van en segundo plano, con progreso**: calcular el plan de renombrado
    de un sistema grande tarda (hay que identificar miles de ficheros y a veces hashear ISOs de
    4 GB). El calculo se arranca como **trabajo** (`romtools/jobs.py`) y el frontend sondea
    `GET /api/tools/rename/job?id=…`: la pagina nunca se queda en silencio. El progreso se mide
    **por bytes leidos dentro del fichero** (`romtools/progress.py`), no solo por ficheros, porque
    hashear una ISO es un solo fichero y se lleva el 90 % del tiempo. Los endpoints sincronos
    (`rename/plan`, `rename/apply`) se mantienen para el CLI y las pruebas.
  - **Renombrar regenera el `gamelist.xml`**: `update_gamelist()` actualiza el `<path>` de cada
    ficha, renombra la media que sigue al juego (`images/`, `videos/`, `manuals/`, `downloads/`) y
    repunta las etiquetas; el `gamelist.xml` original se guarda en el journal para que
    `undo_last()` lo restaure integro. La media solo se toca si el nombre es `<tallo>-<algo>`
    exacto, para no pisar la de otro juego que comparte prefijo.
- **La biblioteca de ROMs se radiografía sin hashearla** (`romtools/library.py`):
  - **Nunca se hashea la biblioteca entera**: los duplicados se buscan con una **huella rápida**
    (tamaño + los primeros y los últimos 64 KB) y solo los candidatos se confirman con el hash
    completo, con un **presupuesto de bytes** (8 GB). Los grupos que no caben salen como
    *candidato*, no como duplicado confirmado: la interfaz no afirma lo que no sabe.
  - **Nada se borra**: lo que sobra va a una **cuarentena** (`/userdata/roms/.quarantine/`, dentro de
    la propia biblioteca, asi que el move es un renombrado) y cada tanda queda en un journal
    (`batocera_manager_library.json`) para poder **deshacerla**. Limpiar el `gamelist.xml` guarda
    tambien el texto original.
  - La ruta de la cuarentena se comprueba: un `../` no puede sacar ficheros de la biblioteca.
  - La radiografia va **en segundo plano con progreso** (como el plan de renombrado):
    `GET /api/library/audit/start` + `GET /api/library/job?id=…`.
  - La ruta `/roms` monta **una pagina con dos pestanas** (ROMs | BIOS): `pages/RomsBios.tsx` decide
    cual se ve y cada pagina pinta su propia `Topbar`. `pages/Roms.tsx` es la de las ROMs.
  - **Los juegos que son una carpeta se comparan enteros**: hashear su fichero mas grande compara el
    motor compartido (ScummVM, DOSBox) y da duplicados falsos — en la consola real eran 5 de 10. La
    huella rapida es de nombres + tamanos, la confirmacion es del contenido y la agrupacion es por
    tamano total.
  - **`Progress.completar()` solo se llama al final** del trabajo: esa llamada marca el job como
    «listo» con su aviso, asi que entre fases se usa `reiniciar()` o `terminar_unidad()`.
- **El DAT de un sistema se compara con la biblioteca, pero solo por sistema**
  (`romtools/faltantes.py`):
  - **No se lista «todo lo que falta»**: el DAT de PlayStation 2 tiene 13.618 juegos y una biblioteca
    normal tiene 300. Lo que informa es **de los juegos que ya tienes, que otras versiones hay**, mas
    los **discos que faltan** de un juego con varios discos.
  - **La comparacion va por sistema y a peticion**: cargar los 17 indices a la vez son 55 MB de JSON
    (el de scummvm son 18 MB solo) y en la consola son cientos de MB de objetos de Python. Ya hubo un
    `oom-kill` por un indice de 2,1 GB: no se repite.
  - **Tres clases, y las decide el nombre, no el parecido**: por el **titulo pelado** (sin
    etiquetas) se sabe si es el mismo juego, y por la **region que declara el nombre** se sabe si es
    esa variante. Los dos tienen que decirlo: si el DAT dice «(USA)» y el fichero no dice nada, el
    juego esta identificado pero la variante no, y va a **«quizas»** (no se afirma ni que lo tienes
    ni que te falta). Si no se parece ni el titulo, es otro juego (un mod o una traduccion) y va a
    **«sin DAT»**. **Los dudosos no se cuentan como «sin DAT»**: son juegos que quiza ya tienes.
  - **El parecido entre caracteres tiene un sesgo**: el nombre con **menos** etiquetas gana, asi que
    «Super Mario 64» se parece mas a «Super Mario 64 (USA)» (0,881) que a «(Japan)» (0,758). Por eso
    la region que declara el nombre va **por delante** del parecido, y no al reves.
  - **Las palabras de la busqueda por titulo salen del titulo pelado**: con la query entera, «(USA)»
    comparte palabra con un cuarto de los titulos del DAT de PlayStation 2 (2.260 candidatos de
    11.065) y la busqueda se iba a 0,3 s por fichero (comparar ps2 entero tardaba 33 s; con el titulo
    pelado, 4 s).
  - **Las carpetas se comparan con su nombre, sin la extension del motor**: «Myst.scummvm» es
    «Myst», y con la extension no se empareja nada.
  - **Cada coincidencia dice como se ha emparejado** (nombre, hash, codigo de disco, serial o titulo):
    una coincidencia por nombre no es lo mismo que una por hash.
  - **El motivo va como codigo** (`disco`, `region`, `revision`, `idioma`, `version`) y lo traduce la
    interfaz: el backend va **sin acentos** a proposito.
  - Endpoints: `GET /api/library/missing/systems` y `GET /api/library/missing/start?system=...`
    (en segundo plano, con el mismo `GET /api/library/job?id=...` que la auditoria).
  - **Un indice de DAT viejo se rehace desde el DAT**: `dats.load_index()` detecta que no tiene la
    lista de juegos (los indices anteriores guardaban el juego entero dentro de cada mapa) y
    reconstruye el indice desde el `.dat`, que sigue en la cache, dejandolo escrito en el formato
    nuevo. **No se reconstruye con los mapas**: cada mapa guarda un solo juego por nombre, asi que
    se perderian los juegos que comparten nombre (en el 3DO, 69 de 684).
- ROM scan has a 60-second in-memory cache (`_rom_cache`)
- Settings are read from JSON file on every request (no in-memory cache for settings)
- `install.sh` is current (v1.6): installs to `/userdata/system/batocera_web/` (matches the default `app_path`), pure stdlib, no Flask. Supports `BM_BASE_DIR`, `BM_CUSTOM_SH`, `BM_PYTHON`, `BM_PORT` overrides. It validates the port (1-65535), **rewrites** the `# [batocera-manager]` block of `custom.sh` (never duplicates it and never keeps a stale port/path), starts the block with a `pkill` that kills the previous instance, and restarts the manager if it was already running
- **Fase de validación de utilidades** (`install.sh` v1.6): el instalador comprueba **git** y **node** antes de instalar nada. Si están, sigue sin preguntar; si faltan, avisa («no se encontró X en el sistema: es necesario instalarlo para continuar») y los instala. Git se instala con micromamba + `conda-forge` (sha256 fijado en el script, `BM_MICROMAMBA_SHA256` lo puede sobrescribir); Node con el tarball oficial de nodejs.org. `BM_GIT`/`BM_NODE` aceptan `auto`, `install` y `skip`.
- **Contrato del servicio**: `/api/service/status` devuelve `autostart` (`registered`/`installed`,
  `manual_mode`, `cmd`, `block`, `path`) y `process` (`running`, `pids`, `pid`, `port`, `cmd`). El
  frontend React y la interfaz clásica leen **las mismas claves**: si se toca uno, se toca el otro
  (`frontend/src/lib/types.ts` y `app.py` van de la mano).

## Frontend (React + Tailwind)

- `frontend/` es un proyecto Vite independiente: `npm install` y `npm run build` (salida en
  `frontend/dist/`, que **sí se versiona** porque el dispositivo no tiene Node).
- **Tokens del design system**: `frontend/src/index.css` — tema oscuro `#121212` / claro `#f8f9fa`,
  tarjeta `#161616` / blanco, escenario `#0d0d0d`, escala monocroma para gráficos (`--chart-1..4`).
  Se alternan con la clase `.dark` en `<html>`. Curva de movimiento única
  `cubic-bezier(0.16, 1, 0.3, 1)`, duraciones < 300 ms.
- **Los `<select>` nativos no respetan el tema**: pintan su propio fondo (blanco con letras pálidas).
  El componente `Select` de `frontend/src/components/ui/Field.tsx` les quita el aspecto nativo
  (`appearance-none`), les pone el fondo de la app y dibuja la flecha; el `color-scheme` (claro/oscuro
  según `.dark`) y el fondo de `option` están en `index.css` para que la lista desplegada también
  siga la paleta.
- **El interruptor (`Toggle`) va anclado**: la bola lleva `left-0.5` y se mueve con `translate-x-5`
  sobre un carril de 44 px, para que el recorrido sea simétrico (2 px de margen a cada lado). Sin
  `left` el navegador la centraba y al activarse se salía del carril. El color de la bola sale de los
  tokens (`bg-foreground` apagada, `bg-primary-foreground` encendida) para que contraste en los dos
  temas.
- **Un filtro enseña lo que su numero dice**: el numero de una pastilla cuenta lo que el filtro
  muestra (juegos, no versiones). Y **cada cifra dice su unidad**: el resumen cuenta juegos en unas
  cifras y versiones en otras, asi que la etiqueta lo dice («juegos con mas versiones», «versiones
  que no tienes») y los filtros se llaman «juegos con…» cuando cuentan juegos. Al cambiar el
  sistema de una comparacion, el resultado del sistema anterior se limpia: si no, se ven datos de
  otro sistema.
- **La API no cambia**: el frontend consume los mismos endpoints `/api/*` que la interfaz clásica.
  `frontend/src/lib/api.ts` es el cliente tipado; `frontend/src/lib/normalize.ts` rellena los campos
  que faltan cuando el backend las deja vacíos (fuera de Linux no hay `/proc` ni `/sys`) para que la
  interfaz degrade en lugar de romperse con una pantalla en blanco.
- En desarrollo: `npm run dev` (Vite en :5173) hace de proxy de `/api` hacia el backend en :5000.
  Variable `BATOCERA_BACKEND` para cambiar el destino del proxy; con `dev.cmd dev` (backend en :5001),
  apúntala a `http://127.0.0.1:5001` para que Vite pegue con el backend local.
- **La interfaz clásica sigue viva**: `templates/index.html` y sus tests (`tests/test_mono_charts.py`,
  `tests/test_ui_theme.py`) no se tocan. `render_index()` no ha cambiado; `render_app()` elige la SPA
  si `frontend/dist/index.html` existe y si no, la clásica.
- **Vista de depuración**: el sidebar tiene una entrada «Depuración» (`/depuracion`) que monta el
  componente `LogStream` de [`overtrue/ui`](https://ui.overtrue.xyz/components/log-stream), instalado
  con el CLI de shadcn en `frontend/src/components/overtrue/log-stream.tsx` (y `frontend/components.json`
  como configuración del registro). El backend mantiene un historial circular de 500 eventos con nivel
  (`log_event()`), lo sirve por `GET /api/logs` y lo empuja en vivo por `GET /api/logs/stream` (SSE).
  El cliente es `frontend/src/hooks/useLogStream.ts` (EventSource, con deduplicación por id).

## Key notes

- **Tests**: 1020 con `pytest` en `tests/` (backend stdlib + helpers de UI extraídos por regex). No hay linting ni typechecking
- UI is in Spanish (HTML `lang="es"`), variable names mix English and Spanish
- **Design system "mono"**: dos capas conviven.
  - *Clásica* (`templates/index.html`): tokens `--mono-*` y piezas (`.mono-stage`, `.mono-pill`,
    `.mono-foot`, `.mono-row`) en el `<style>` inline. Los gráficos los dibuja el objeto `MonoCharts`
    (gauge de 240°, barras, donut, área monótona) en JS puro.
  - *React* (`frontend/src/index.css`): los mismos tokens traducidos a variables CSS de Tailwind v4
    (`--color-card`, `--color-stage`, `--color-chart-1..4`…) y componentes en `frontend/src/components/`.
    Los gráficos usan **Recharts** (`animationDuration={280}`, el límite del design system).
  - Al tocar un token, tócalo en las dos capas para que no se desincronicen.
- **Tonos de acento (v2.0)**: el panel de control tiene color, pero **sin tocar el diseño mono**. Los
  tonos son tokens CSS (`--tone-1` … `--tone-6` y sus variantes `-soft`), no colores sueltos, y cada
  componente de gráfico acepta un prop `tone` tipado (`frontend/src/lib/tones.ts` es la fuente del
  tipo `Tone`). **Sin `tone` el gráfico se queda monocromo**: así el resto de la SPA no cambia de
  aspecto. En tema claro se usan las variantes `-600` y en oscuro las `-400`. La escala
  `--chart-1..4` sigue siendo la de las rejillas, los ejes y el texto.
- **Motor de detección de GPU** (`tools/gpu_detect.py`): script **standalone** (stdlib puro, sin
  dependencias) que el `install.sh` deja en `/userdata/system/configs/` y que se ejecuta en cada
  arranque, antes de que arranque X. Elige la GPU que pone la pantalla (dedicada con cable >
  integrada > pantalla virtual), saca la resolución del EDID, deja activo sólo el driver que toca y
  aplica el parche de la familia (NVIDIA: quita PRIME y `nvidiapatch` si no hay NVIDIA; AMD:
  `amdgpu.dc=0` **sólo** en DCE 1.x/2.x, nunca en DCE 11). Tests en `tests/test_gpu_detect.py`.
  **No pongas `amdgpu.dc=0` a ciegas**: en DCE 11 (Kaveri/Carrizo) deja la consola sin pantalla.
  El motor es idempotente: los cambios en los ficheros de X son renombrados y se pueden deshacer.
- Scraper sources: ScreenScraper.fr (default, needs SS user/pass), TheGamesDB (needs API key), IGDB (needs Twitch Client ID + Secret)
- **Source chain**: ScreenScraper is always tried first; if it has no data, TheGamesDB and IGDB are
  the fallback. The chain lives in the backend (`scrape_search_cascade`), so the ROM modal and the
  system scrape share it. `POST /api/scraper/search` takes `sources` (ordered list) and answers with
  `source` (the one that hit) and `tried`; the system batch takes `fallback_sources`.
- **Media URLs must never carry credentials to the browser**: ScreenScraper returns them with
  `devpassword`/`sspassword` embedded. `ss_media_public_url()` strips them and
  `ss_media_signed_url()` puts them back when downloading server-side. The classic UI asks for the
  originals with `raw_media: true` (it shows the image directly and may use unsaved credentials).
- **The preview of a cover goes through the backend** (`GET /api/scraper/image`): ScreenScraper does
  not serve images without its referer. The proxy caches in memory (24 images / 3 MB) and only
  allows the scraping hosts, so it is not an open proxy.
- **TheGamesDB searches by exact title**: it will not find "007: Agent Under Fire" when asked for
  "007 Agent Under Fire", so the search tries name variants and, if needed, drops the platform
  filter. Without that, the fallback chain finds nothing.
- **Saving a game must hit the right `<game>` entry**: the same game can be catalogued in the system
  root and in a subfolder, so `save_gamelist_entry` matches the exact relative path first and only
  falls back to the file name. Matching by name first writes the data into the wrong entry and the
  ROM stays in "sin media" forever. `list_rom_folder` reads the system gamelist when the current
  folder has none (its paths are relative to the system root).
- **A game that already has media is not scraped again**: the ROM modal checks `has_image` and, if
  it is set, shows the local `gamelist.xml` data plus the library cover (`/api/rom-image`) without
  hitting any source. Scraping it again is opt-in via the "Escapear" button, and saving in local
  mode only updates the metadata (never re-downloads the image).
- Credentials read from `batocera.conf` keys: `global.scrapper.user`, `global.scrapper.password`, etc.
- Scraping respects rate limits (`maxthreads` from SS response, minimum 0.5s delay)
- **Some games are a folder, not a file**: EmulationStation treats a directory as a game when its name
  carries one of the system's extensions (`Myst.scummvm/`, `Alone in the Dark.pc/`, `kof94.pc/`), and
  the `gamelist.xml` stores that path (`<path>./Myst.scummvm</path>`). `game_folder_extensions()`
  reads the extensions from `es_systems.cfg` (the user's one wins, `.residualvm` joins `.scummvm`),
  `is_game_folder()` detects them (also by the marker file inside, e.g. `Myst.scummvm/myst.scummvm`)
  and `game_folder_search_name()` strips the extension to get the title to search for. Such a game is
  listed as a ROM (`is_game_folder: true`), scraped **by name** (`name_only`, never hashed: a folder
  has no hash) and saved with the folder path in the gamelist.
- **What counts as a game**: `is_game_file(name, exts)` decides it, with `exts` =
  `system_game_extensions()` (the system's own extensions from `es_systems.cfg` plus the global
  `ROM_EXTENSIONS`, minus the extensions that are not games). That is what keeps `_info.txt` (every
  system folder has one describing its formats), `gamelist.xml` and the save states (`*.sav`, `*.srm`,
  `*.dat`, `*.keys`) out of the ROM lists, the scraper and the counters. `list_rom_folder`,
  `get_rom_systems`, `count_rom_systems` and `pick_random_game` all use it.
  - The system's own declaration wins over `NON_GAME_EXTENSIONS`: the `.dat` files of **naomi**,
    atomiswave and systemsp *are* the game, not a save file.
  - `NEVER_GAME_EXTENSIONS` wins over the system: the emulator configs
    (`citron_config.xci_config`, `eden_config.xci_config`) are never a game, even though the
    user's `es_systems_switch.cfg` declares `.xci_config`.
- **The dashboard counts what is on the disk**: `count_disk_games()` walks the first level of every
  system counting game files and game folders (cached 60 s) — the gamelists only know the games that
  were already catalogued. `/api/info` exposes it as `disk_games_count`/`disk_systems_count`, and
  `pick_random_game(settings)` takes the whole settings dict because it needs those extensions.
- **BIOS: the catalogue comes from the console itself** (`app.py`, section "Gestión de BIOS").
  - `get_bios_catalog()` reads `/usr/bin/batocera-systems` (the official Python script, parsed with
    `ast` — never executed) and gets slug, display name, path, md5 and **the member each ZIP must
    contain** (`zippedFile`). `/usr/share/batocera/datainit/bios/readme.txt` is the fallback (no
    slugs, no members: matched by path set against the embedded `BIOS_DB`), and `BIOS_DB` the last
    resort. Cached 1 h; the list changes with the Batocera version, so it must not be frozen.
  - **Verify by content, never by name**: Batocera checks the md5 of what is *inside* each ZIP, not
    the md5 of the ZIP. Comparing the file's own md5 marked 83 healthy BIOS as broken (204 "ok" vs
    the real 287). `_bios_entry_state()` opens the ZIP and checks every required member.
  - **The hash is not a verdict**: Batocera is not strict about the BIOS hash either — with the file
    in place the emulator runs the same (triforce or hikaru boot with whatever hash the card
    shipped). So the state is decided by **presence and structure** (the file is where the catalogue
    expects it, and a ZIP carries the members it demands). The md5 is still computed and shown as
    data, but it never decides the state. `hash_distinto` does not exist any more.
  - States: `ok`, `sin_verificar`, `miembro_falta`, `reparable_zip`, `reparable_ruta`, `ausente`,
    `omitida`, `ilegible`. `build_bios_index()` hashes the disk once (5 min cache, files over 64 MiB
    are skipped: they are not BIOS) with reverse indexes by name and by md5 to find what is
    "somewhere else".
  - `repair_bios()` regroups the required members from other ZIPs of the SD (or copies the file from
    another folder, matched by md5 or by name), always verifies the result and quarantines what it
    replaces in `/userdata/bios/.quarantine/`. **It looks for the content before touching the
    destination**, so a failed repair never leaves the system without its BIOS.
  - Endpoints: `GET /api/bios/catalog`, `GET /api/bios/summary`, `POST /api/bios/scan`,
    `POST /api/bios/repair`. The SPA section is `pages/Bios.tsx` (+ `components/bios/`).
- **A missing BIOS is downloaded from the BIOS source at the first boot** (and can still be found on
  Google or uploaded by hand).
  - `busqueda_fichero_url()` builds a Google search for the exact file name (quoted) and
    `busqueda_sistema_url()` one for the whole system (name quoted plus `bios`); both travel in the
    catalogue payload (`busqueda` per file and per system) so the UI never builds them itself.
    Google replaced the GitHub code search on purpose: a quoted search finds the file across the
    whole web (forums, collection mirrors, emulation pages), not only in code repositories.
  - **The source lives in `romtools/biosfuente.py`** (`FUENTE_BIOS`, an Apache directory index with
    the BIOS in the same layout Batocera expects: `Acorn/basic2.rom`, `enterprise/ep128emu/roms/…`).
    The index is built **directed**: only the folders that are needed are fetched (6 requests for 51
    BIOS instead of ~64 for the whole tree, which takes minutes on the console). Matching is by exact
    path, then ignoring case, then by file name.
  - **What is not in the source is not invented**: it is reported by name and left alone. Only what is
    missing is downloaded; after the download the console is scanned again to check that every BIOS
    landed where Batocera expects it.
  - The app does **not** index collections of ROMs and does not download games: the only automated
    download is the missing BIOS of the user's own systems, from that source.
  - **The check does not run in `install.sh`**: it needs the console's BIOS catalogue (only there with
    the manager running) and its progress can only be shown in the UI. The installer only **arms** it
    (it deletes the marker `/userdata/system/batocera_manager_bios_first.json`) and warns. The marker
    is written again by the backend when the check completes, so the modal does not come back on every
    reload; if the source could not be reached, the check is repeated next time.
  - Endpoints: `GET /api/bios/firstcheck`, `POST /api/bios/descargar/start`,
    `GET /api/bios/job?id=…`. The modal is `components/bios/PrimerArranqueBios.tsx` and the polling
    lives in `hooks/useTrabajoBios.ts`.
  - **A job is only "listo" when its function has returned**: the progress reaching 100 % does not
    finish the job (`romtools/jobs.py`). Otherwise the client sees a finished job with no result (the
    BIOS check keeps verifying after the download is over).
  - The old archive.org integration (item metadata, HTTP Range ZIP reading, source cache in
    `batocera_manager_bios_sources.json`) was removed on purpose: searching there took 30-120 s from
    the console and the wait was not worth it.
- **ScreenScraper's name search needs a platform id, and time**: without `systemeid` (or with `0`)
  the API still answers, but it searches every platform and takes over a minute, so the name search
  uses `SS_SEARCH_TIMEOUT_NAME` (75 s) — with the old 20 s timeout the result was always lost. The
  map lives in `SS_SYSTEMS` (`dos` → 135, "PC Dos"; `scummvm`/`residualvm` → 123). The name search is
  fuzzy and its first result is often a different game ("Doom" → "Hugo III: Jungle of Doom"), so
  `_ss_best_jeu()` picks the candidate whose title matches the searched name.
- **RetroAchievements data is cached on disk**: the summary is stored in
  `/userdata/system/batocera_manager_ra_cache.json` next to the settings, so entering the section
  after a manager restart does not hit the API. `RA_CACHE_TTL` (6 h, configurable with
  `ra_cache_ttl`) is how long the data is served, and `RA_MIN_REFRESH` (60 s) is the minimum gap
  between two downloads even when the user asks for a forced refresh (`?force=1`).
- **The ROM tools section (DAT, formats, renaming) lives in the `romtools/` package**; `app.py` only
  routes `/api/tools/*` and imports it in a protected way (`HAS_ROMTOOLS`), so a missing package
  answers with a clear error and the rest of the app keeps working.
  - **Conversion actions are identifiers, never text**: `formats.CAPACIDADES` holds
    `id -> {label, ayuda}` and `formats.FORMAT_CATALOGUE` says which destinations each format admits.
    The backend returns them as `{id, label, nota}` and the SPA compares `accion.id`. Comparing the
    labels was the bug that made the "Convert to BIN/CUE" button pick the wrong destination.
  - **The format is decided by the header, not by the extension**: `detect_format()` looks at the
    signature first (CHD, WBFS, WIA, RVZ, PBP, XDVDF, GCZ, CISO, CSO, PFS0, XCIH, 3DO, N64, SNES…) and
    only then at the extension. The N64 byte order comes from its 4-byte magic (`40 12 37 80` native,
    `80 37 12 40` z64, `37 80 40 12` v64), never from the file name: there are dumps called `.v64`
    that are big endian.
  - **CHD goes through `chdman`** (MAME, `/usr/bin/chdman`): `createcd`/`createdvd` to write and
    `extractraw` to read — its `extractcd` writes a TOC that is not an ISO. The unit is 2.448 bytes on
    a CD and 2.048 on a DVD, and `chdman info` says which. If `chdman` is missing the conversion says
    so instead of faking it.
  - **The DAT map is keyed by the folder name in `/userdata/roms`** (what `system_dir()` uses), not by
    the libretro slugs nor by `batocera_systems.json`. Systems that are not in the map are resolved
    **by name** against the real catalogue, and only if the DAT covers **all** the words of the system
    with a confidence of 0.7 or more (one word was enough before, and "Wolfenstein - Enemy Territory"
    got paired with "Wolfenstein 3D").
  - **A conversion never overwrites**: the output name is free (`_salida_libre`: "Game.chd",
    "Game (1).chd").
  - **The ISO is rebuilt faithfully**: going back from a BIN/CUE, if the data carries its own volume
    descriptor the ISO is written back byte for byte (the result is the original); otherwise the plain
    ISO 9660 skeleton is built. It is written sector by sector: a 4.7 GB DVD does not fit in the
    console's RAM.
  - **The offered conversions depend on the system, not only on the file format**: the catalogue by
    format says what an ISO or a CHD can become, but not whether the system being looked at accepts
    it. `romtools/formatos_sistemas.py` holds the map: the `es_systems.cfg` of the console (which
    wins, so custom systems count too) and a curated table of 80 systems as a fallback, plus which
    tool each conversion needs. `acciones_para()` filters by both, and every action says whether the
    system admits it (`admite`) and whether the tool is there (`disponible`). **What is missing is
    never faked**: if the tool is not on the console the button comes disabled, in amber, with the
    reason.
  - **The RVZ and the WBFS go through `rom-converto`** (DevYukine/rom-converto, MIT, static Linux
    binaries): `dol` is GameCube and `rvl` is Wii, so the same target is a different command
    depending on the console. **A real RVZ starts with `RVZ\x01`** (the version is the fourth
    byte), not `RVZ\x00` — looking for the wrong magic meant **no RVZ was ever detected**. The tool
    does not create a WBFS from an ISO (only from an RVZ) nor writes a WIA (it only reads it), and
    those conversions are not offered. The binary goes in `/userdata/system/bin` (it survives a
    reboot) and `install.sh` writes a `# [batocera-tools]` block in `custom.sh` that links it into
    `/usr/bin` on every boot, because `/usr` is an overlay that is lost.
  - **Compression is a property of the system**: if the system accepts `.zip` or `.7z`, both are
    offered for any ROM. The ZIP of a SNES saves a lot of space; the PSP never reads a ZIP, so it is
    not offered there.
  - **The tools are checked, not assumed**: `herramienta_disponible()` looks for the binary with
    `shutil.which`, and the inventory says which ones are in the console right now. The full list,
    with licences and where each one comes from, is in `docs/utilidades-conversion.md`.
  - **The external utilities that can be downloaded are installed by `install.sh` itself**
    (`romtools/utilidades.py`): the `rom-converto`, the `nodtool` and the `3dstool`. The table holds
    the release, the asset per architecture and **the sha256 pinned in the code** — never fetched from
    the network, so a changed release cannot slip a different binary in. A hash that does not match
    installs nothing. They land in `/userdata/system/bin` (they survive a reboot) and are linked into
    `/usr/bin` by the `# [batocera-tools]` block. `BM_UTILS=auto|all|skip` controls it; the CLI is
    `python3 -m romtools utilidades --list|--install|--remove`. **What cannot be installed is stated
    with the reason** (no Linux binary published, no declared licence, or the manager already does it
    in Python): `dolphin-tool` (Dolphin builds with `-DENABLE_CLI_TOOL=OFF`), `wiitool` (no official
    repo or release at all), `ndstool` (the only prebuilt one needs the Wonderful musl loader),
    `extract-xiso` (no licence declared), `maxcso` (Windows only), `xorriso`, `cdrdao` and `makecue`.

- The `--port` CLI flag is the only command-line argument supported

## Workflow

- The `superpowers` plugin is installed at `C:\Users\folk3\.minimax\plugins\superpowers/` — a port of https://github.com/obra/superpowers v7.0.1 (MIT, obra). Its 15 skills appear in the catalog as `superpowers:<name>` (e.g. `superpowers:brainstorming`, `superpowers:writing-plans`, `superpowers:test-driven-development`, `superpowers:systematic-debugging`).
- A `SessionStart` hook injects the `using-superpowers` bootstrap plus the MiniMax Code tool mapping (`skills/using-superpowers/references/mcode-tools.md`) at session start. The skill catalog itself is rebuilt on session start, so a freshly installed plugin needs a new session to become loadable.
- Specs and plans live in `docs/superpowers/specs/` and `docs/superpowers/plans/` (`YYYY-MM-DD-<slug>-design.md` and `YYYY-MM-DD-<slug>-plan.md`).
- Tool mapping for this harness: `Read`→`read`, `Write`→`write`, `Edit`→`edit`, `Bash`→`bash`, `Glob`→`glob`, `Grep`→`grep`, `TodoWrite`→`todowrite`, `Task`→`task`, `Skill`→`skill`. The `bash` tool is **PowerShell 5.1 on Windows**, so POSIX shell one-liners must be rewritten.
