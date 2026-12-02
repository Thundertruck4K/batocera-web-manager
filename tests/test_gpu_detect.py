"""Tests del motor de deteccion de GPU (tools/gpu_detect.py).

El motor decide que GPU pone la pantalla segun el hardware real de la consola:
-integrada o dedicada, si hay una salida conectada, que resolucion admite el
EDID, y que parches necesita cada familia (NVIDIA / AMD).

Aqui se prueban las decisiones con el hardware simulado: no hace falta ninguna
GPU ni tocar nada del sistema. Todo lo que escribe el motor (configs de X,
batocera.conf, linea de arranque) se hace contra un directorio temporal.
"""
import importlib.util
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ESPEC = importlib.util.spec_from_file_location(
    "gpu_detect", ROOT / "tools" / "gpu_detect.py")
gpu = importlib.util.module_from_spec(ESPEC)
ESPEC.loader.exec_module(gpu)


# ------------------------------------------------------------- EDID ----

def _edid(h_activo, v_activo, h_total, v_total, khz):
    """Construye un EDID sintetico con el modo preferido indicado."""
    datos = bytearray(128)
    datos[0:8] = b"\x00\xff\xff\xff\xff\xff\xff\x00"
    struct.pack_into("<H", datos, 54, khz // 10)  # reloj en unidades de 10 kHz
    datos[56] = h_activo & 0xFF
    datos[57] = v_activo & 0xFF
    datos[58] = h_total & 0xFF
    datos[59] = v_total & 0xFF
    datos[62] = ((h_activo >> 4) & 0xF0) | ((v_activo >> 8) & 0x0F)
    datos[63] = ((h_total >> 4) & 0xF0) | ((v_total >> 8) & 0x0F)
    return bytes(datos)


def test_edid_1920x1080(tmp_path):
    edid = tmp_path / "edid.bin"
    edid.write_bytes(_edid(1920, 1080, 2200, 1125, 148500))
    assert gpu.modo_preferido_edid(str(edid)) == (1920, 1080, 60)


def test_edid_2560x1440(tmp_path):
    edid = tmp_path / "edid.bin"
    edid.write_bytes(_edid(2560, 1440, 2720, 1481, 241500))
    assert gpu.modo_preferido_edid(str(edid)) == (2560, 1440, 60)


def test_edid_sin_cabecera_es_none(tmp_path):
    edid = tmp_path / "edid.bin"
    edid.write_bytes(bytes(128))
    assert gpu.modo_preferido_edid(str(edid)) is None


def test_edid_inexistente_es_none(tmp_path):
    assert gpu.modo_preferido_edid(str(tmp_path / "no-existe")) is None


# ---------------------------------------------------------- tarjetas ----

def _tarjeta(card, driver, familia, conectores, vendor="0x1002", device="0x6604"):
    """Tarjeta de GPU simulada con la forma que usa el motor."""
    return {
        "card": card,
        "vendor": vendor,
        "device": device,
        "familia": familia,
        "driver": driver,
        "tipo_driver": gpu.DRIVERS.get(driver, driver),
        "ranura": "0000:01:00.0",
        "conectores": conectores,
        "salidas_conectadas": [c for c in conectores if c["conectado"]],
        "tiene_interna": any(c["interno"] for c in conectores),
    }


def _conector(nombre, conectado=True, interno=False, modos=None, edid=None):
    return {
        "nombre": nombre,
        "estado": "connected" if conectado else "disconnected",
        "conectado": conectado,
        "interno": interno,
        "modos": modos or ["1920x1080"],
        "edid": edid or "",
    }


def test_escenario_integrada_con_panel():
    """Un portatil con APU y el panel interno conectado: manda la integrada."""
    tarjetas = [_tarjeta("card0", "amdgpu", "amd",
                         [_conector("LVDS-1", interno=True)])]
    esc = gpu.clasificar(tarjetas)
    assert esc["modo"] == "integrada-con-salida"
    assert esc["proveedor"]["card"] == "card0"
    assert esc["igpu"]["card"] == "card0"
    assert esc["dgpu"] is None


def test_escenario_dedicada_nvidia_priorizada():
    """Con HDMI en la NVIDIA, la dedicada manda aunque haya iGPU."""
    tarjetas = [
        _tarjeta("card0", "amdgpu", "amd",
                 [_conector("eDP-1", interno=True)], device="0x6604"),
        _tarjeta("card1", "nvidia", "nvidia",
                 [_conector("HDMI-1")], vendor="0x10de", device="0x1f82"),
    ]
    esc = gpu.clasificar(tarjetas)
    assert esc["modo"] == "dedicada-con-salida"
    assert esc["proveedor"]["tipo_driver"] == "nvidia"
    assert esc["dgpu"]["card"] == "card1"
    assert esc["igpu"]["card"] == "card0"


def test_escenario_dedicada_sin_cable_usa_la_integrada():
    """HDMI desconectado en la NVIDIA: la pantalla la lleva la iGPU."""
    tarjetas = [
        _tarjeta("card0", "amdgpu", "amd",
                 [_conector("eDP-1", interno=True)]),
        _tarjeta("card1", "nvidia", "nvidia",
                 [_conector("HDMI-1", conectado=False)], vendor="0x10de"),
    ]
    esc = gpu.clasificar(tarjetas)
    assert esc["modo"] == "integrada-con-salida"
    assert esc["proveedor"]["tipo_driver"] == "amd"


def test_escenario_sin_salidas_pantalla_virtual():
    """Nada conectado: pantalla virtual, con la dedicada al frente."""
    tarjetas = [
        _tarjeta("card0", "amdgpu", "amd",
                 [_conector("eDP-1", conectado=False, interno=True)]),
        _tarjeta("card1", "nvidia", "nvidia",
                 [_conector("HDMI-1", conectado=False)], vendor="0x10de"),
    ]
    esc = gpu.clasificar(tarjetas)
    assert esc["modo"] == "virtual-sin-salida"
    assert esc["proveedor"]["tipo_driver"] == "nvidia"


def test_escenario_solo_intel():
    tarjetas = [_tarjeta("card0", "i915", "intel",
                         [_conector("eDP-1", interno=True)], vendor="0x8086")]
    esc = gpu.clasificar(tarjetas)
    assert esc["modo"] == "integrada-con-salida"
    assert esc["proveedor"]["tipo_driver"] == "intel"


def test_escenario_sin_gpu_usable():
    tarjetas = [_tarjeta("card0", "", "desconocida", [])]
    esc = gpu.clasificar(tarjetas)
    assert esc["modo"] == "sin-gpu-usable"
    assert esc["proveedor"] is None


def test_resolucion_desde_edid(tmp_path):
    edid = tmp_path / "edid.bin"
    edid.write_bytes(_edid(1920, 1080, 2200, 1125, 148500))
    tarjetas = [_tarjeta("card0", "amdgpu", "amd",
                         [_conector("LVDS-1", interno=True, edid=str(edid))])]
    esc = gpu.clasificar(tarjetas)
    assert gpu.resolucion_de(esc) == (1920, 1080, 60)


def test_resolucion_cae_al_primer_modo_si_no_hay_edid():
    tarjetas = [_tarjeta("card0", "amdgpu", "amd",
                         [_conector("LVDS-1", interno=True, modos=["1280x720"])])]
    esc = gpu.clasificar(tarjetas)
    assert gpu.resolucion_de(esc) == (1280, 720, 60)


# ------------------------------------------------- parametros de kernel ----

def test_dce_antigua_recibe_dc0():
    assert gpu._es_dce_antigua("0x6810") is True
    assert gpu._es_dce_antigua("0x683f") is True


def test_kaveri_no_recibe_dc0():
    """Kaveri/Carrizo son DCE 11: dc=0 dejaria la consola sin pantalla."""
    assert gpu._es_dce_antigua("0x6604") is False
    assert gpu._es_dce_antigua("0x67ef") is False
    assert gpu._es_dce_antigua("") is False


def test_parametros_amd_dce11_sin_dc0():
    tarjetas = [_tarjeta("card0", "amdgpu", "amd",
                         [_conector("LVDS-1", interno=True)], device="0x6604")]
    params = gpu.parametros_kernel(gpu.clasificar(tarjetas))
    assert "amdgpu.dc=0" not in params
    assert "amdgpu.gpu_recovery=0" in params


def test_parametros_amd_dce_antigua_con_dc0():
    tarjetas = [_tarjeta("card0", "radeon", "amd",
                         [_conector("HDMI-1")], device="0x6810")]
    params = gpu.parametros_kernel(gpu.clasificar(tarjetas))
    assert "amdgpu.dc=0" in params


def test_parametros_nvidia():
    tarjetas = [_tarjeta("card1", "nvidia", "nvidia",
                         [_conector("HDMI-1")], vendor="0x10de")]
    params = gpu.parametros_kernel(gpu.clasificar(tarjetas))
    assert "nvidia-drm.modeset=1" in params


# -------------------------------------------------- configs de X ----

def test_conf_de_nvidia_solo_gana_el_outputclass(tmp_path, monkeypatch):
    fuente = tmp_path / "99-nvidia.conf"
    fuente.write_text(
        'Section "OutputClass"\n'
        '    Identifier "nvidia"\n'
        '    MatchDriver "nvidia-drm"\n'
        '    Driver "nvidia"\n'
        '    Option "PrimaryGPU" "yes"\n'
        'EndSection\n'
        '\n'
        'Section "Monitor"\n'
        '    Identifier "Monitor0"\n'
        '    Option "PreferredMode" "2560x1440"\n'
        'EndSection\n'
        '\n'
        'Section "Screen"\n'
        '    Identifier "Screen0"\n'
        '    Monitor "Monitor0"\n'
        'EndSection\n',
        encoding="utf-8")
    monkeypatch.setattr(gpu, "CONF_FUENTE_NVIDIA", str(fuente))
    gpu.limpiar_conf_nvidia()
    texto = fuente.read_text(encoding="utf-8")
    assert "OutputClass" in texto
    assert "Section \"Monitor\"" not in texto
    assert "Section \"Screen\"" not in texto
    assert "2560x1440" not in texto
    # y se guarda una copia por si hay que volver atras
    assert (tmp_path / "99-nvidia.conf.orig-screen").exists()


def test_conf_generado_usa_la_resolucion_del_edid(tmp_path, monkeypatch):
    confs = tmp_path / "xorg.conf.d"
    confs.mkdir()
    destino = confs / "99-batocera-gpu.conf"
    monkeypatch.setattr(gpu, "XORG_CONF_DIR", str(confs))
    monkeypatch.setattr(gpu, "CONF_GENERADO", str(destino))
    tarjetas = [_tarjeta("card0", "amdgpu", "amd",
                         [_conector("LVDS-1", interno=True)])]
    esc = gpu.clasificar(tarjetas)
    gpu.escribir_conf_xorg(esc, (1920, 1080, 60), virtual=False)
    texto = destino.read_text(encoding="utf-8")
    assert 'Driver "amdgpu"' in texto
    assert "Virtual 1920 1080" in texto
    assert 'Option "PreferredMode" "1920x1080_60.00"' in texto
    # sin Pantalla virtual: la salida esta conectada
    assert "AllowEmptyInitialConfiguration" in texto


def test_conf_generado_en_virtual_deja_arranque_sin_salida(tmp_path, monkeypatch):
    confs = tmp_path / "xorg.conf.d"
    confs.mkdir()
    destino = confs / "99-batocera-gpu.conf"
    monkeypatch.setattr(gpu, "XORG_CONF_DIR", str(confs))
    monkeypatch.setattr(gpu, "CONF_GENERADO", str(destino))
    tarjetas = [_tarjeta("card1", "nvidia", "nvidia",
                         [_conector("HDMI-1", conectado=False)], vendor="0x10de")]
    esc = gpu.clasificar(tarjetas)
    gpu.escribir_conf_xorg(esc, None, virtual=True)
    texto = destino.read_text(encoding="utf-8")
    assert 'Driver "nvidia"' in texto
    assert 'Option "AllowEmptyInitialConfiguration" "true"' in texto


def test_activar_y_desactivar_conf_es_reversible(tmp_path, monkeypatch):
    confs = tmp_path / "xorg.conf.d"
    confs.mkdir()
    conf = confs / "20-amdgpu.conf"
    conf.write_text('Section "Device"\nEndSection\n', encoding="utf-8")
    monkeypatch.setattr(gpu, "XORG_CONF_DIR", str(confs))
    gpu.desactivar_conf("20-amdgpu.conf")
    assert not conf.exists()
    assert (confs / "20-amdgpu.conf.disabled-by-gpu-detect").exists()
    gpu.activar_conf("20-amdgpu.conf")
    assert conf.exists()
    assert not (confs / "20-amdgpu.conf.disabled-by-gpu-detect").exists()


def test_activar_conf_restaura_el_bak(tmp_path, monkeypatch):
    confs = tmp_path / "xorg.conf.d"
    confs.mkdir()
    (confs / "20-radeon.conf.bak").write_text("contenido", encoding="utf-8")
    monkeypatch.setattr(gpu, "XORG_CONF_DIR", str(confs))
    gpu.activar_conf("20-radeon.conf")
    assert (confs / "20-radeon.conf").exists()


def test_familia_de_conf_segun_el_driver():
    assert gpu.familia_de_conf({"drivers": {"nvidia"}}) == "nvidia"
    assert gpu.familia_de_conf({"drivers": {"amdgpu"}}) == "amd"
    assert gpu.familia_de_conf({"drivers": {"modesetting"}}) == "intel"
    assert gpu.familia_de_conf({"drivers": set()}) == "generico"


# --------------------------------------------- batocera.conf / entorno ----

PRIME = ("global.env.DRI_PRIME=1\n"
         "global.env.__NV_PRIME_RENDER_OFFLOAD=1\n"
         "global.env.__GLX_VENDOR_LIBRARY_NAME=nvidia\n"
         "global.env.__VK_LAYER_NV_optimus=NVIDIA_only\n")


def test_sin_nvidia_se_quitan_las_variables_de_prime(tmp_path, monkeypatch):
    conf = tmp_path / "batocera.conf"
    conf.write_text("es.resolution=\n" + PRIME + "otra=1\n", encoding="utf-8")
    monkeypatch.setattr(gpu, "BATOCERA_CONF", str(conf))
    gpu.ajustar_batocera_conf(hay_nvidia=False)
    texto = conf.read_text(encoding="utf-8")
    assert "__GLX_VENDOR_LIBRARY_NAME" not in texto
    assert "es.resolution=" in texto
    assert "otra=1" in texto
    # se guarda el original para poder restaurarlo
    assert (tmp_path / "batocera.conf.prime.orig").exists()


def test_con_nvidia_las_variables_de_prime_no_se_toquen(tmp_path, monkeypatch):
    conf = tmp_path / "batocera.conf"
    conf.write_text(PRIME + "otra=1\n", encoding="utf-8")
    monkeypatch.setattr(gpu, "BATOCERA_CONF", str(conf))
    gpu.ajustar_batocera_conf(hay_nvidia=True)
    assert "__GLX_VENDOR_LIBRARY_NAME" in conf.read_text(encoding="utf-8")


def test_nvidiapatch_se_desactiva_sin_nvidia(tmp_path, monkeypatch):
    conf = tmp_path / "batocera.conf"
    conf.write_text("system.services=simple_nfc nvidiapatch x11vnc\n", encoding="utf-8")
    monkeypatch.setattr(gpu, "BATOCERA_CONF", str(conf))
    gpu.ajustar_servicio_nvidiapatch(hay_nvidia=False)
    texto = conf.read_text(encoding="utf-8")
    assert "nvidiapatch" not in texto
    assert "x11vnc" in texto


def test_nvidiapatch_se_mantiene_con_nvidia(tmp_path, monkeypatch):
    conf = tmp_path / "batocera.conf"
    conf.write_text("system.services=simple_nfc nvidiapatch x11vnc\n", encoding="utf-8")
    monkeypatch.setattr(gpu, "BATOCERA_CONF", str(conf))
    gpu.ajustar_servicio_nvidiapatch(hay_nvidia=True)
    assert "nvidiapatch" in conf.read_text(encoding="utf-8")


# --------------------------------------------------- linea de arranque ----

def test_parametros_se_anaden_a_la_linea_de_arranque(tmp_path, monkeypatch):
    arranque = tmp_path / "syslinux.cfg"
    arranque.write_text(
        "LABEL batocera\n"
        "\tLINUX /boot/linux\n"
        "\tAPPEND label=BATOCERA console=tty3 quiet\n",
        encoding="utf-8")
    monkeypatch.setattr(gpu, "RUTAS_ARRANQUE", (str(arranque),))
    gpu.aplicar_parametros_kernel(["amdgpu.gpu_recovery=0"])
    texto = arranque.read_text(encoding="utf-8")
    assert "amdgpu.gpu_recovery=0" in texto
    # copia de seguridad antes de tocar nada
    assert (tmp_path / "syslinux.cfg.bak-gpu-detect").exists()


def test_parametros_no_se_duplican(tmp_path, monkeypatch):
    arranque = tmp_path / "syslinux.cfg"
    arranque.write_text("\tAPPEND label=BATOCERA amdgpu.dc=0\n", encoding="utf-8")
    monkeypatch.setattr(gpu, "RUTAS_ARRANQUE", (str(arranque),))
    gpu.aplicar_parametros_kernel(["amdgpu.dc=0"])
    texto = arranque.read_text(encoding="utf-8")
    assert texto.count("amdgpu.dc=0") == 1
