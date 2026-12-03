"""Descarga los datos del proyecto en la carpeta datos/ y descomprime los .zip.

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/descargar_datos.py

Si un archivo ya existe, no se vuelve a bajar. Al final muestra el tamaño de
cada archivo y, si alguno falló, el motivo.
"""

import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"

PISCO = "https://iridl.ldeo.columbia.edu/SOURCES/.SENAMHI/.HSR/.PISCO/.Temp/.v1p1"

URLS = [
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
    # Cobertura del suelo 10 m (ESA WorldCover 2021); este bloque (15°S–12°S, 75°W–72°W) cubre Apurímac.
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_S15W075_Map.tif",
    # Temperatura PISCOt v1.1 del SENAMHI (IRI Data Library), recortada a la zona de Apurímac (74–72°W, 15–13°S).
    (f"{PISCO}/.tmax/.stable/.monthly/.tmax/X/-74/-72/RANGEEDGES/Y/-15/-13/RANGEEDGES/data.nc",
     "pisco_tmax_mensual_apurimac.nc"),
    (f"{PISCO}/.tmin/.stable/.daily/.tmin/X/-74/-72/RANGEEDGES/Y/-15/-13/RANGEEDGES/data.nc",
     "pisco_tmin_diaria_apurimac.nc"),
]

CABECERAS = {"User-Agent": "Mozilla/5.0 (descarga-datos-mapas)"}


def tamano_legible(n_bytes: int) -> str:
    for unidad in ["B", "KB", "MB", "GB"]:
        if n_bytes < 1024 or unidad == "GB":
            return f"{n_bytes:.1f} {unidad}" if unidad != "B" else f"{n_bytes} B"
        n_bytes /= 1024


def descargar(url: str, destino: Path) -> None:
    temporal = destino.with_suffix(destino.suffix + ".part")
    peticion = urllib.request.Request(url, headers=CABECERAS)
    with urllib.request.urlopen(peticion, timeout=60) as resp, open(temporal, "wb") as f:
        total = int(resp.headers.get("Content-Length") or 0)
        bajado = 0
        while bloque := resp.read(1024 * 1024):
            f.write(bloque)
            bajado += len(bloque)
            if total:
                print(f"\r    {bajado * 100 // total:3d}%  ({tamano_legible(bajado)})", end="", flush=True)
        print()
    if total and bajado != total:
        temporal.unlink(missing_ok=True)
        raise IOError(f"descarga incompleta: {bajado} de {total} bytes")
    temporal.rename(destino)


def descomprimir(archivo_zip: Path) -> list[Path]:
    with zipfile.ZipFile(archivo_zip) as z:
        for nombre in z.namelist():  # evita rutas fuera de datos/
            if Path(nombre).is_absolute() or ".." in Path(nombre).parts:
                raise ValueError(f"ruta no segura dentro del zip: {nombre}")
        z.extractall(DATOS)
        return [DATOS / n for n in z.namelist() if not n.endswith("/")]


def explicar_error(e: Exception) -> str:
    if isinstance(e, urllib.error.HTTPError):
        motivos = {403: "acceso prohibido por el servidor", 404: "el archivo no existe en esa dirección"}
        return f"error HTTP {e.code} ({motivos.get(e.code, e.reason)})"
    if isinstance(e, urllib.error.URLError):
        return f"no se pudo conectar con el servidor ({e.reason})"
    if isinstance(e, zipfile.BadZipFile):
        return "el archivo bajado no es un zip válido"
    return f"{type(e).__name__}: {e}"


def main() -> int:
    DATOS.mkdir(exist_ok=True)
    resultados, fallos = [], []

    for i, url in enumerate(URLS, 1):
        if isinstance(url, tuple):  # (url, nombre de archivo) cuando la URL no trae un nombre útil
            url, nombre = url
        else:
            nombre = unquote(Path(urlparse(url).path).name)
        destino = DATOS / nombre
        print(f"[{i}/{len(URLS)}] {nombre}")
        try:
            if destino.exists():
                print("    ya existe, no se vuelve a bajar")
            else:
                descargar(url, destino)
            resultados.append(destino)
            if destino.suffix == ".zip":
                for extraido in descomprimir(destino):
                    print(f"    descomprimido: {extraido.name}")
                    resultados.append(extraido)
        except Exception as e:
            motivo = explicar_error(e)
            print(f"    FALLÓ: {motivo}")
            fallos.append((nombre, motivo))

    print("\nTamaños:")
    for ruta in resultados:
        print(f"  {tamano_legible(ruta.stat().st_size):>10}  {ruta.name}")
    if fallos:
        print("\nNo se pudieron bajar:")
        for nombre, motivo in fallos:
            print(f"  - {nombre}: {motivo}")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
