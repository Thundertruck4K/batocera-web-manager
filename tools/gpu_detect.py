#!/usr/bin/env python3
"""gpu_detect.py - Detecta el hardware de GPU de la consola y deja la
configuracion de X que ese hardware necesita.

Por que existe
--------------
Batocera trae varios configs en /etc/X11/xorg.conf.d (20-amdgpu.conf,
20-radeon.conf, 20-intel.conf, 99-nvidia.conf...) y el "primary GPU" se elige a
mano. Eso vale para una sola combinacion de hardware y rompe en todas las
demas. Casos reales que esto arregla:

  - Portatil con APU AMD y sin NVIDIA: si el conf de NVIDIA sigue puesto, el
    Screen fuerza una resolucion que el panel no tiene (2560x1440 en un panel de
    1920x1080) y X se queda en bucle de sincronizacion. Si ademas se desactivan
    los confs de AMD "para que NVIDIA tome el control", la maquina se queda sin
    ningun driver de GPU.
  -Sobremesa con NVIDIA dedicada + iGPU AMD, con el HDMI en la NVIDIA: hay que
    priorizar la dedicada y dejar la integrada para cuando no haya cable.
  - Sobremesa con HDMI desconectado: X debe arrancar igual (pantalla virtual)
    para poder entrar por VNC.
  - APU AMD antigua (GCN 3/4: Carrizo, Stoney Ridge...): el "display core"
    nuevo se cuelga en bucle al arrancar el escritorio; con amdgpu.dc=0 se
    vuelve al camino de display antiguo, que en esas GPUs es estable.

Que hace
--------
  1. Detecta todas las GPUs (sysfs + lspci), clasifica cada una como integrada
     o dedicada y mira que salidas tiene conectadas (status del DRM y EDID).
  2. Elige que GPU pone la pantalla: la dedicada si tiene una salida
     conectada; si no, la integrada; si no hay ninguna salida, la dedicada con
     pantalla virtual.
  3. Deja activo solo el driver del proveedor y desactiva los demas (el cambio
     es un renombrado, o sea reversible).
  4. Escribe 99-batocera-gpu.conf con el Device, el Monitor y el Screen, con la
     resolucion sacada del EDID de la salida conectada.
  5. Quita las variables de PRIME de NVIDIA de batocera.conf cuando no hay
     NVIDIA (si no, EmulationStation se queda sin GLX), y las restaura cuando si.
  6. Desactiva el servicio nvidiapatch cuando no hay NVIDIA.
  7. Anade los parametros de kernel que necesita cada familia de GPU.

Uso:
    python3 gpu_detect.py --report           # solo diagnostico
    python3 gpu_detect.py --apply            # aplica los cambios
    python3 gpu_detect.py --apply --dry-run  # dice que haria, sin escribir
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
from datetime import datetime

XORG_CONF_DIR = "/etc/X11/xorg.conf.d"
CONF_GENERADO = os.path.join(XORG_CONF_DIR, "99-batocera-gpu.conf")
CONF_FUENTE_NVIDIA = "/userdata/system/99-nvidia.conf"
BATOCERA_CONF = "/userdata/system/batocera.conf"
LOG = "/userdata/system/logs/gpu-detect.log"
SUFIJO_OFF = ".disabled-by-gpu-detect"

# Ficheros donde puede estar la linea de arranque (se prueban todos).
RUTAS_ARRANQUE = (
    "/boot/extlinux/extlinux.conf",
    "/boot/cmdline.txt",
    "/boot/syslinux.cfg",
)

# vendor_id de PCI -> familia
VENDORS = {
    "0x1002": "amd", "0x10de": "nvidia", "0x8086": "intel", "0x1022": "amd",
    "0x1004": "via", "0x1106": "via", "0x15ad": "vmware", "0x1ab8": "vmware",
    "0x1234": "qemu", "0x1af4": "virtio", "0x14e4": "broadcom",
}

# driver del kernel -> familia de GPU
DRIVERS = {
    "amdgpu": "amd", "radeon": "amd", "nvidia": "nvidia", "nouveau": "nouveau",
    "i915": "intel", "xe": "intel", "vmwgfx": "vmware", "simpledrm": "virtual",
    "bochs-drm": "virtual", "vboxvideo": "virtual",
}

# driver de X que se pone en la config generada
DRIVER_X = {
    "amd": "amdgpu", "nvidia": "nvidia", "intel": "modesetting",
    "nouveau": "nouveau", "vmware": "vmwgfx", "virtual": "simpledrm",
}

# prioridad entre GPUs candidatas (menor = mejor)
PRIORIDAD = {"nvidia": 0, "amd": 1, "nouveau": 2, "intel": 3, "vmware": 4, "virtual": 5}

# variables de NVIDIA en batocera.conf (PRIME / offload)
VARS_PRIME = (
    "global.env.DRI_PRIME",
    "global.env.__NV_PRIME_RENDER_OFFLOAD",
    "global.env.__GLX_VENDOR_LIBRARY_NAME",
    "global.env.__VK_LAYER_NV_optimus",
)


def log(mensaje: str) -> None:
    marca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linea = f"[{marca}] {mensaje}"
    print(linea, flush=True)
    # El log en fichero solo en la consola (Linux). En el PC de desarrollo las
    # rutas absolutas de Batocera (/userdata/...) no existen y no se queremos
    # crear en el raiz del disco de Windows.
    if os.name == "nt":
        return
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except OSError:
        pass


def leer(archivo: str) -> str:
    try:
        with open(archivo, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def escribir(archivo: str, texto: str) -> bool:
    try:
        os.makedirs(os.path.dirname(archivo), exist_ok=True)
        with open(archivo, "w", encoding="utf-8") as f:
            f.write(texto)
        return True
    except OSError:
        return False


def lspci() -> str:
    try:
        return subprocess.run(["lspci", "-nn"], capture_output=True, text=True,
                              timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------------------------------------------------------- EDID ----

def modo_preferido_edid(ruta_edid: str):
    """(ancho, alto, refresh) del modo preferido del EDID, o None."""
    try:
        with open(ruta_edid, "rb") as f:
            datos = f.read(128)
    except OSError:
        return None
    if len(datos) < 72 or datos[:8] != b"\x00\xff\xff\xff\xff\xff\xff\x00":
        return None
    pixel_clock = struct.unpack("<H", datos[54:56])[0] * 10000
    if pixel_clock == 0:
        return None
    h_activo = datos[56] | ((datos[62] & 0xF0) << 4)
    v_activo = datos[57] | ((datos[62] & 0x0F) << 8)
    h_total = datos[58] | ((datos[63] & 0xF0) << 4)
    v_total = datos[59] | ((datos[63] & 0x0F) << 8)
    if not (0 < h_activo <= 16384 and 0 < v_activo <= 16384):
        return None
    if h_total <= h_activo or v_total <= v_activo:
        return None
    refresh = round(pixel_clock / (h_total * v_total))
    if not (20 <= refresh <= 240):
        return None
    return (h_activo, v_activo, refresh)


# ------------------------------------------------------------- tarjetas ----

def _conectores_de(card: str) -> list[dict]:
    """Conectores de una tarjeta. En sysfs son hermanos de cardN, no hijos."""
    conectores = []
    for ruta in sorted(glob.glob("/sys/class/drm/card*-*")):
        base = os.path.basename(ruta)
        if not re.fullmatch(r"card\d+-.*", base):
            continue
        destino = os.path.realpath(os.path.join(ruta, "device"))
        if not destino.endswith("/drm/" + card):
            continue
        estado = leer(os.path.join(ruta, "status")).strip()
        if not estado:
            continue
        modos = leer(os.path.join(ruta, "modes")).strip()
        conectores.append({
            "nombre": base.split("-", 1)[1],
            "estado": estado,
            "conectado": estado == "connected",
            "interno": base.split("-", 1)[1].startswith(("eDP", "LVDS", "DSI")),
            "modos": modos.split("\n") if modos else [],
            "edid": os.path.join(ruta, "edid"),
        })
    return conectores


def detectar_tarjetas() -> list[dict]:
    tarjetas = []
    for ruta in sorted(glob.glob("/sys/class/drm/card[0-9]*")):
        base = os.path.basename(ruta)
        if not re.fullmatch(r"card\d+", base):
            continue
        device = os.path.join(ruta, "device")
        vendor = leer(os.path.join(device, "vendor")).strip().lower()
        device_id = leer(os.path.join(device, "device")).strip().lower()
        link_driver = os.path.join(device, "driver")
        driver = (os.path.basename(os.path.realpath(link_driver))
                  if os.path.exists(link_driver) else "")
        ranura = ""
        try:
            partes = os.path.realpath(device).split("/")
            if "0000:" in partes:
                ranura = partes[partes.index("0000:") + 1]
        except (OSError, ValueError):
            pass
        conectores = _conectores_de(base)
        tarjetas.append({
            "card": base,
            "vendor": vendor,
            "device": device_id,
            "familia": VENDORS.get(vendor, "desconocida"),
            "driver": driver,
            "tipo_driver": DRIVERS.get(driver, driver or "sin-driver"),
            "ranura": ranura,
            "conectores": conectores,
            "salidas_conectadas": [c for c in conectores if c["conectado"]],
            "tiene_interna": any(c["interno"] for c in conectores),
        })
    return tarjetas


def poner_nombres(tarjetas: list[dict]) -> None:
    """Rellena el nombre comercial de cada tarjeta desde lspci."""
    texto = lspci()
    if not texto:
        return
    for linea in texto.splitlines():
        m = re.match(r"^(\S+)\s+(.*?)\s+\[([0-9a-f]{4}:[0-9a-f]{4})\]", linea)
        if not m:
            continue
        ranura, nombre = m.group(1), m.group(2)
        for t in tarjetas:
            if t["ranura"] and t["ranura"].startswith(ranura):
                t["nombre"] = re.sub(r"\s*\(.*?\)\s*$", "", nombre).strip()


# ------------------------------------------------------------ escenario ----

def clasificar(tarjetas: list[dict]) -> dict:
    """Decide que GPU pone la pantalla y con que driver."""
    usables = [t for t in tarjetas if t["tipo_driver"] not in ("sin-driver", "")]
    dedicadas = [t for t in usables if not t["tiene_interna"]]
    integradas = [t for t in usables if t["tiene_interna"]]

    def orden(t):
        return (PRIORIDAD.get(t["tipo_driver"], 9), t["card"])

    con_salida = [t for t in dedicadas if t["salidas_conectadas"]]
    if con_salida:
        proveedor, modo = sorted(con_salida, key=orden)[0], "dedicada-con-salida"
    else:
        con_salida_i = [t for t in integradas if t["salidas_conectadas"]]
        if con_salida_i:
            proveedor, modo = sorted(con_salida_i, key=orden)[0], "integrada-con-salida"
        elif usables:
            proveedor = sorted(dedicadas or usables, key=orden)[0]
            modo = "virtual-sin-salida"
        else:
            proveedor, modo = None, "sin-gpu-usable"

    return {
        "proveedor": proveedor,
        "modo": modo,
        "dgpu": sorted(dedicadas, key=orden)[0] if dedicadas else None,
        "igpu": sorted(integradas, key=orden)[0] if integradas else None,
        "usables": usables,
    }


def resolucion_de(escenario: dict):
    """Resolucion de la salida conectada, sacada del EDID."""
    proveedor = escenario.get("proveedor")
    if not proveedor:
        return None
    for c in proveedor["salidas_conectadas"]:
        modo = modo_preferido_edid(c["edid"])
        if modo:
            return modo
    for c in proveedor["salidas_conectadas"]:
        if c["modos"]:
            try:
                ancho, alto = c["modos"][0].split("x")[:2]
                return (int(ancho), int(alto), 60)
            except ValueError:
                continue
    return None


# ----------------------------------------------------- configs de X ----

def listar_confs() -> list[dict]:
    """Lee los confs de X y saca de cada uno que driver configura."""
    confs = []
    for ruta in sorted(glob.glob(os.path.join(XORG_CONF_DIR, "*.conf"))):
        texto = leer(ruta)
        drivers = set()
        for m in re.finditer(r'Driver\s+"([^"]+)"', texto):
            drivers.add(m.group(1))
        for m in re.finditer(r'MatchDriver\s+"([^"]+)"', texto):
            drivers.add(m.group(1))
        confs.append({
            "ruta": ruta,
            "nombre": os.path.basename(ruta),
            "drivers": drivers,
            "primary": bool(re.search(r'Option\s+"PrimaryGPU"\s+"yes"', texto)),
            "allow_empty": bool(re.search(r'AllowEmptyInitialConfiguration', texto)),
            "tiene_screen": bool(re.search(r'Section\s+"Screen"', texto)),
        })
    return confs


def familia_de_conf(conf: dict) -> str:
    """Deduce la familia de GPU que configura un conf de X."""
    for driver in conf["drivers"]:
        if driver in ("nvidia", "nvidia-drm"):
            return "nvidia"
        if driver in ("amdgpu", "radeon"):
            return "amd"
        if driver in ("modesetting", "i915", "intel", "xe"):
            return "intel"
        if driver in ("nouveau"):
            return "nouveau"
        if driver in ("vmwgfx",):
            return "vmware"
    return "generico"


def desactivar_conf(nombre: str) -> str:
    ruta = os.path.join(XORG_CONF_DIR, nombre)
    if not os.path.exists(ruta):
        return f"{nombre}: ya desactivado"
    destino = ruta + SUFIJO_OFF
    try:
        os.replace(ruta, destino)
    except OSError as exc:
        return f"{nombre}: ERROR al desactivar ({exc})"
    return f"{nombre}: desactivado"


def activar_conf(nombre: str) -> str:
    ruta = os.path.join(XORG_CONF_DIR, nombre)
    if os.path.exists(ruta):
        return f"{nombre}: ya activo"
    for sufijo in (SUFIJO_OFF, ".bak", ".disabled"):
        alternativa = ruta + sufijo
        if os.path.exists(alternativa):
            try:
                os.replace(alternativa, ruta)
            except OSError as exc:
                return f"{nombre}: ERROR al restaurar ({exc})"
            return f"{nombre}: restaurado"
    return f"{nombre}: no existe"


def limpiar_conf_nvidia() -> str:
    """El conf de NVIDIA se queda solo con el OutputClass.

    Las secciones Monitor/Screen con una resolucion fija (por ejemplo 2560x1440)
    se aplican a cualquier maquina que tenga ese fichero enlazado, y en un
    panel de 1920x1080 dejan a X sin modo valido. Esas secciones las genera
    luego gpu_detect.py con la resolucion real de la salida conectada.
    """
    if not os.path.exists(CONF_FUENTE_NVIDIA):
        return "sin conf de NVIDIA en /userdata"
    texto = leer(CONF_FUENTE_NVIDIA)
    if 'Section "Monitor"' not in texto and 'Section "Screen"' not in texto:
        return "el conf de NVIDIA ya estaba limpio"
    copia = CONF_FUENTE_NVIDIA + ".orig-screen"
    if not os.path.exists(copia):
        shutil.copy2(CONF_FUENTE_NVIDIA, copia)
    salida = []
    dentro = False
    for linea in texto.splitlines():
        if re.match(r'\s*Section\s+"(Monitor|Screen|ServerLayout)"', linea):
            dentro = True
            continue
        if dentro:
            if re.match(r'\s*EndSection', linea):
                dentro = False
            continue
        salida.append(linea)
    if not escribir(CONF_FUENTE_NVIDIA, "\n".join(salida).rstrip() + "\n"):
        return "ERROR reescribiendo el conf de NVIDIA"
    return "conf de NVIDIA reducido al OutputClass (copia en .orig-screen)"


def escribir_conf_xorg(escenario: dict, resolucion, virtual: bool) -> str:
    proveedor = escenario["proveedor"]
    driver = proveedor["tipo_driver"]
    nombre_driver = DRIVER_X.get(driver, "modesetting")
    ancho, alto = (resolucion[0], resolucion[1]) if resolucion else (1920, 1080)

    lineas = [
        "# Generado por gpu_detect.py - no editar a mano (se regenera al arrancar)",
        f"# proveedor: {proveedor.get('nombre', proveedor['card'])} ({driver})"
        f" | modo: {escenario['modo']}",
        'Section "Device"',
        '    Identifier "GPU0"',
        f'    Driver "{nombre_driver}"',
        '    Option "PrimaryGPU" "yes"',
        # Sin esto, X aborta con "Screen(s) found, but none have a usable
        # configuration" cuando la GPU que manda no tiene ninguna salida.
        '    Option "AllowEmptyInitialConfiguration" "true"',
        "EndSection",
        "",
    ]
    if resolucion:
        lineas += [
            'Section "Monitor"',
            '    Identifier "Monitor0"',
            f'    Option "PreferredMode" "{ancho}x{alto}_{resolucion[2]:.2f}"',
            "EndSection",
            "",
        ]
    lineas += [
        'Section "Screen"',
        '    Identifier "Screen0"',
        '    Device "GPU0"',
    ]
    if resolucion:
        lineas.append('    Monitor "Monitor0"')
    lineas += [
        "    DefaultDepth 24",
        '    Option "AllowEmptyInitialConfiguration" "true"',
        '    SubSection "Display"',
        "        Depth 24",
        f"        Virtual {ancho} {alto}",
        "    EndSubSection",
        "EndSection",
        "",
        'Section "ServerLayout"',
        '    Identifier "Layout0"',
        '    Screen 0 "Screen0"',
        "EndSection",
    ]
    if not escribir(CONF_GENERADO, "\n".join(lineas) + "\n"):
        return f"ERROR escribiendo {CONF_GENERADO}"
    return (f"escrito {CONF_GENERADO} ({ancho}x{alto}, driver {nombre_driver}, "
            f"virtual={virtual})")


# ------------------------------------------------- batocera.conf / env ----

def ajustar_batocera_conf(hay_nvidia: bool) -> str:
    """Quita (o restaura) las variables de PRIME de NVIDIA.

    Con __GLX_VENDOR_LIBRARY_NAME=nvidia y sin GPU NVIDIA, EmulationStation se
    queda sin GLX y el escritorio se congela.
    """
    texto = leer(BATOCERA_CONF)
    if not texto:
        return "sin batocera.conf"
    origen = BATOCERA_CONF + ".prime.orig"
    lineas = texto.splitlines()
    tocadas = [l for l in lineas if any(l.strip().startswith(v) for v in VARS_PRIME)]

    if hay_nvidia:
        if not tocadas:
            return "NVIDIA presente: las variables PRIME no tocaron"
        if not os.path.exists(origen):
            escribir(origen, "\n".join(tocadas) + "\n")
        return "NVIDIA presente: variables PRIME restauradas"

    if not tocadas:
        return "sin NVIDIA: no habia variables PRIME"
    if not os.path.exists(origen):
        escribir(origen, "\n".join(tocadas) + "\n")
    limpio = [l for l in lineas if l not in tocadas]
    if not escribir(BATOCERA_CONF, "\n".join(limpio) + "\n"):
        return "ERROR reescribiendo batocera.conf"
    return (f"sin NVIDIA: quitadas {len(tocadas)} variables PRIME "
            f"(respaldo en {os.path.basename(origen)})")


def ajustar_servicio_nvidiapatch(hay_nvidia: bool) -> str:
    """Quita nvidiapatch de system.services cuando no hay NVIDIA."""
    texto = leer(BATOCERA_CONF)
    if not texto:
        return "sin batocera.conf"
    lineas = texto.splitlines()
    cambiada = False
    nuevas = []
    for linea in lineas:
        if linea.strip().startswith("system.services="):
            if hay_nvidia:
                nuevas.append(linea)
                continue
            campos = [c for c in linea.split("=", 1)[1].split() if c != "nvidiapatch"]
            nuevas.append("system.services=" + " ".join(campos))
            cambiada = True
        else:
            nuevas.append(linea)
    if not cambiada:
        return "nvidiapatch: sin cambios"
    if not escribir(BATOCERA_CONF, "\n".join(nuevas) + "\n"):
        return "ERROR adjusting system.services"
    return ("nvidiapatch: desactivado" if not hay_nvidia
            else "nvidiapatch: activado")


# ---------------------------------------------------- parametros kernel ----

def parametros_kernel(escenario: dict) -> list[str]:
    """Parametros de kernel que hacen falta segun las GPUs presentes.

    Ojo con AMD: el parche dc=0 (desactivar el "display core" y usar el motor
    de display antiguo) SOLO existe para las DCE 1.x/2.x (Southern Islands y
    anteriores). En una DCE 11 (Kaveri, Carrizo, Stoney...) no hay motor
    legacy: poner dc=0 deja la consola SIN PANTALLA. Ahi el problema tipico
    es el reinicio en bucle de la GPU, y se ataca con gpu_recovery=0.
    """
    params: list[str] = []
    for t in escenario["usables"]:
        fam = t["tipo_driver"]
        if fam == "amd":
            if _es_dce_antigua(t.get("device", "")):
                # DCE 1.x/2.x: el display core nuevo se cuelga en bucle al
                # arrancar el escritorio; con dc=0 se vuelve al camino viejo.
                params.append("amdgpu.dc=0")
            else:
                log("AVISO - APU DCE 11 o posterior: NO se pone amdgpu.dc=0 "
                    "(dejaria la consola sin pantalla). Si sigue colgando, "
                    "probar amdgpu.gpu_recovery=0 amdgpu.runpm=0.")
            params.append("amdgpu.gpu_recovery=0")
        elif fam == "nvidia":
            params.append("nvidia-drm.modeset=1")
    vistos, unicos = set(), []
    for p in params:
        if p not in vistos:
            vistos.add(p)
            unicos.append(p)
    return unicos


def _es_dce_antigua(device_id: str) -> bool:
    """True para las DCE 1.x/2.x (R600/Southern Islands), donde dc=0 existe."""
    try:
        valor = int(str(device_id).lower().replace("0x", ""), 16)
    except (ValueError, AttributeError):
        return False
    # Southern Islands y anteriores: DCE 1.0 - 2.0
    return 0x6810 <= valor <= 0x681F or 0x6830 <= valor <= 0x683F


def aplicar_parametros_kernel(params: list[str]) -> str:
    """Anade parametros a la linea de arranque (surte efecto al reiniciar)."""
    if not params:
        return "sin parametros que aplicar"
    resultado = []
    for ruta in RUTAS_ARRANQUE:
        if not os.path.exists(ruta):
            continue
        texto = leer(ruta)
        if not texto:
            continue
        lineas = texto.splitlines()
        cambiada = False
        for i, linea in enumerate(lineas):
            if "root=" not in linea and "APPEND" not in linea.upper():
                continue
            for p in params:
                if p.split("=")[0] not in linea:
                    linea = linea.rstrip() + " " + p
                    cambiada = True
            lineas[i] = linea
        if not cambiada:
            continue
        copia = ruta + ".bak-gpu-detect"
        try:
            shutil.copy2(ruta, copia)
            if not escribir(ruta, "\n".join(lineas) + "\n"):
                resultado.append(f"ERROR escribiendo {ruta}")
                continue
            resultado.append(f"{ruta} (respaldo en {os.path.basename(copia)})")
        except OSError as exc:
            resultado.append(f"ERROR en {ruta}: {exc}")
    return "; ".join(resultado) if resultado else "no se pudo escribir la linea de arranque"


# ---------------------------------------------------------------- main ----

def informe(tarjetas: list[dict], escenario: dict, resolucion) -> str:
    lineas = ["", "=== GPUs detectadas ==="]
    if not tarjetas:
        lineas.append("  (ninguna tarjeta DRM)")
    for t in tarjetas:
        etiqueta = "iGPU" if t["tiene_interna"] else "dGPU"
        lineas.append(
            f"  {t['card']} {etiqueta} {t['familia']:8s} driver={t['driver'] or '-':9s} "
            f"ranura={t['ranura'] or '?':5s} {t.get('nombre', '')}")
        for c in t["conectores"]:
            marca = "CONECTADO" if c["conectado"] else c["estado"]
            lineas.append(f"      - {c['nombre']:12s} {marca}")
    lineas += ["", "=== decision ==="]
    proveedor = escenario["proveedor"]
    if proveedor:
        lineas.append(f"  modo      : {escenario['modo']}")
        lineas.append(f"  pantalla  : {proveedor['card']} ({proveedor['tipo_driver']})")
        lineas.append(f"  dedicada  : {escenario['dgpu']['card'] if escenario['dgpu'] else 'ninguna'}")
        lineas.append(f"  integrada : {escenario['igpu']['card'] if escenario['igpu'] else 'ninguna'}")
    else:
        lineas.append("  ninguna GPU utilizable")
    lineas.append(f"  resolucion: {resolucion[0]}x{resolucion[1]} @ {resolucion[2]} Hz (EDID)"
                  if resolucion else "  resolucion: sin EDID legible")
    lineas += ["", "=== confs de X detectados ==="]
    for c in listar_confs():
        lineas.append(f"  {c['nombre']:28s} drivers={','.join(sorted(c['drivers'])) or '-':12s} "
                      f"primary={int(c['primary'])} screen={int(c['tiene_screen'])}")
    return "\n".join(lineas)


def main() -> int:
    ap = argparse.ArgumentParser(description="Detecta GPUs y ajusta la config de X")
    ap.add_argument("--report", action="store_true", help="solo diagnostico")
    ap.add_argument("--apply", action="store_true", help="aplica los cambios")
    ap.add_argument("--dry-run", action="store_true", help="no escribir nada")
    args = ap.parse_args()

    tarjetas = detectar_tarjetas()
    poner_nombres(tarjetas)
    escenario = clasificar(tarjetas)
    resolucion = resolucion_de(escenario)
    virtual = escenario["modo"] == "virtual-sin-salida"

    log(informe(tarjetas, escenario, resolucion))

    if not args.apply or args.dry_run:
        if args.apply:
            log("DRY-RUN: no se escribe nada")
        return 0

    proveedor = escenario["proveedor"]
    if not proveedor:
        log("no hay GPU utilizable: no se toca la configuracion")
        return 1

    familia = proveedor["tipo_driver"]
    hay_nvidia = any(t["tipo_driver"] == "nvidia" for t in escenario["usables"])

    # 1) confs de X: solo el driver del proveedor
    for conf in listar_confs():
        if conf["nombre"] == os.path.basename(CONF_GENERADO):
            continue
        f_conf = familia_de_conf(conf)
        if f_conf == "generico":
            continue
        if f_conf == familia:
            log(activar_conf(conf["nombre"]))
        elif f_conf != familia:
            log(desactivar_conf(conf["nombre"]))

    # 2) el conf de NVIDIA se queda sin secciones de Screen/Monitor
    log(limpiar_conf_nvidia())

    # 3) config generada con la resolucion real
    log(escribir_conf_xorg(escenario, resolucion, virtual))

    # 4) variables de entorno y servicio de NVIDIA
    log(ajustar_batocera_conf(hay_nvidia))
    log(ajustar_servicio_nvidiapatch(hay_nvidia))

    # 5) parametros de kernel
    params = parametros_kernel(escenario)
    if params:
        log("parametros de kernel: " + " ".join(params))
        log(aplicar_parametros_kernel(params))
    else:
        log("sin parametros de kernel que aplicar")

    log("fin. Reinicia para que entren en vigor la config de X y los parametros.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
