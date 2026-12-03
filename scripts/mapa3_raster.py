"""Mapa 3: población por distrito de Apurímac con WorldPop 2000 y 2020.

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/mapa3_raster.py

Pasos:
  1. Recorta los dos rasters de WorldPop (1 km) al departamento de Apurímac
     -> datos/apurimac_ppp_2000.tif y datos/apurimac_ppp_2020.tif
  2. Suma la población por distrito (GADM nivel 3) con rasterstats.
  3. Calcula el cambio porcentual 2000-2020 y la densidad (hab/km²).
  4. Guarda mapas/indicadores.csv y mapas/mapa3_raster.png (200 ppp).

Sobre la suma por distrito: cada píxel mide ~0.85 km², así que muchos píxeles
quedan partidos entre dos distritos. Con la regla habitual (el píxel entero va al
distrito que contiene su centro) los distritos pequeños pierden o ganan
población. Para repartirla mejor, cada píxel se divide en 10 × 10 subpíxeles
con 1/100 de su población, y luego se aplica la regla del centro. Así cada
píxel partido se reparte de forma casi proporcional al área, y el total del
departamento se conserva.
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from rasterio.mask import mask
from rasterstats import zonal_stats

import estilo

RAIZ = Path(__file__).resolve().parent.parent
DATOS, MAPAS = RAIZ / "datos", RAIZ / "mapas"
GADM1, GADM3 = DATOS / "gadm41_PER_1.json", DATOS / "gadm41_PER_3.json"
ANIOS = [2000, 2020]
SUBDIV = 10                # cada píxel -> 10 × 10 subpíxeles
CRS_AREA = 6933            # igual área (EASE-Grid 2.0) para km²
CRS_MAPA = 32718           # UTM 18S para dibujar
TINTA, TINTA_SUAVE = estilo.TINTA, estilo.TINTA_SUAVE


def recortar(anio: int, region) -> Path:
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = DATOS / f"apurimac_ppp_{anio}.tif"
    with rasterio.open(origen) as src:
        datos, transform = mask(src, [region], crop=True, all_touched=True, nodata=src.nodata)
        perfil = src.profile | {"height": datos.shape[1], "width": datos.shape[2], "transform": transform,
                                "compress": "deflate"}
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(datos)
    return destino


def poblacion_por_distrito(raster: Path, distritos: gpd.GeoDataFrame) -> np.ndarray:
    with rasterio.open(raster) as src:
        arr = src.read(1).astype("float64")
        arr[arr == src.nodata] = 0
        arr[arr < 0] = 0
        fino = np.kron(arr, np.ones((SUBDIV, SUBDIV))) / SUBDIV**2
        t = src.transform
        transform_fino = rasterio.Affine(t.a / SUBDIV, t.b, t.c, t.d, t.e / SUBDIV, t.f)
    stats = zonal_stats(distritos.geometry, fino, affine=transform_fino, stats=["sum"], nodata=-1)
    return np.array([s["sum"] or 0.0 for s in stats])


def calcular() -> gpd.GeoDataFrame:
    deps = gpd.read_file(GADM1)
    region = deps.loc[deps.NAME_1 == "Apurímac", "geometry"].iloc[0]
    d = gpd.read_file(GADM3)
    d = d[d.NAME_1 == "Apurímac"][["GID_3", "NAME_2", "NAME_3", "geometry"]].reset_index(drop=True)
    d = d.rename(columns={"GID_3": "codigo_gadm", "NAME_2": "provincia", "NAME_3": "distrito"})

    for anio in ANIOS:
        raster = recortar(anio, region)
        d[f"pob_{anio}"] = poblacion_por_distrito(raster, d)

    d["area_km2"] = d.to_crs(CRS_AREA).area / 1e6
    d["cambio_pct"] = (d.pob_2020 - d.pob_2000) / d.pob_2000 * 100
    d["densidad_2000"] = d.pob_2000 / d.area_km2
    d["densidad_2020"] = d.pob_2020 / d.area_km2
    return d


def guardar_tabla(d: gpd.GeoDataFrame) -> pd.DataFrame:
    t = pd.DataFrame(d.drop(columns="geometry"))
    t = t.round({"pob_2000": 0, "pob_2020": 0, "area_km2": 1, "cambio_pct": 1,
                 "densidad_2000": 1, "densidad_2020": 1})
    t[["pob_2000", "pob_2020"]] = t[["pob_2000", "pob_2020"]].astype(int)
    t = t.sort_values(["provincia", "distrito"])
    t.to_csv(MAPAS / "indicadores.csv", index=False, encoding="utf-8")
    return t


def dibujar(d: gpd.GeoDataFrame) -> None:
    d = d.to_crs(CRS_MAPA)
    provincias = d.dissolve("provincia").reset_index()
    # Cierra las rendijas entre distritos de GADM para que no aparezcan como límites falsos.
    provincias["geometry"] = provincias.buffer(60).buffer(-60)

    # Clases del cambio %: divergente, arcilla = pierde población, azul = gana; gris en torno a 0.
    cortes = [-np.inf, -20, -10, -2, 2, 10, 20, 40, np.inf]
    etiquetas = ["menos de −20 %", "−20 a −10 %", "−10 a −2 %", "−2 a 2 % (estable)",
                 "2 a 10 %", "10 a 20 %", "20 a 40 %", "más de 40 %"]
    colores = estilo.DIVERGENTE
    clase = np.digitize(d.cambio_pct, cortes[1:-1])

    fig, ax = plt.subplots(figsize=(8.5, 8.2))
    fig.patch.set_facecolor("white")
    d.plot(ax=ax, color=[colores[c] for c in clase], edgecolor="white", linewidth=0.5)
    provincias.boundary.plot(ax=ax, color=TINTA, linewidth=0.9)
    for _, p in provincias.iterrows():
        pt = p.geometry.representative_point()
        ax.annotate(p.provincia.upper(), (pt.x, pt.y), ha="center", va="center", fontsize=7.5,
                    color=TINTA, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75))
    ax.set_axis_off()
    ax.set_aspect("equal")

    usados = sorted(set(clase))
    leyenda = [Patch(facecolor=colores[i], edgecolor="#bdbcb8" if i == 3 else "none", label=etiquetas[i])
               for i in usados]
    leyenda.append(plt.Line2D([], [], color=TINTA, linewidth=0.9, label="Límite provincial"))
    ax.legend(handles=leyenda, title="Cambio de población\n2000 → 2020", loc="upper left",
              bbox_to_anchor=(1.0, 0.98), frameon=False, fontsize=8.5, title_fontsize=9,
              labelcolor=TINTA, alignment="left")

    total0, total1 = d.pob_2000.sum(), d.pob_2020.sum()
    fig.text(0.04, 0.965, "Apurímac: cambio de población por distrito, 2000–2020",
             fontsize=13, fontweight="bold", color=TINTA, ha="left", va="top")
    fig.text(0.04, 0.932,
             f"Estimación WorldPop · departamento: {total0:,.0f} → {total1:,.0f} hab. "
             f"({(total1 / total0 - 1) * 100:+.1f} %) · {len(d)} distritos".replace(",", " "),
             fontsize=9.5, color=TINTA_SUAVE, ha="left", va="top")
    fig.text(0.04, 0.03,
             "Fuente: WorldPop, Global 2000–2020, 1 km, sin restringir (per_ppp_2000 y per_ppp_2020).\n"
             "Límites: GADM 4.1 (80 distritos). Población repartida por área en píxeles partidos. Elaboración propia.",
             fontsize=7.5, color=TINTA_SUAVE, ha="left", va="bottom", linespacing=1.4)
    fig.subplots_adjust(left=0.01, right=0.74, top=0.9, bottom=0.08)
    fig.savefig(MAPAS / "mapa3_raster.png", dpi=200, facecolor="white")
    plt.close(fig)


def main() -> None:
    d = calcular()
    t = guardar_tabla(d)
    dibujar(d)
    print(f"Distritos: {len(t)}")
    print(f"Población Apurímac: 2000 = {d.pob_2000.sum():,.0f} | 2020 = {d.pob_2020.sum():,.0f}")
    print(t.describe().round(1).to_string())
    print("\nMayores caídas:\n", t.nsmallest(5, "cambio_pct")[["provincia", "distrito", "pob_2000", "pob_2020", "cambio_pct"]].to_string(index=False))
    print("\nMayores aumentos:\n", t.nlargest(5, "cambio_pct")[["provincia", "distrito", "pob_2000", "pob_2020", "cambio_pct"]].to_string(index=False))
    print("\nMás densos (2020):\n", t.nlargest(5, "densidad_2020")[["provincia", "distrito", "pob_2020", "area_km2", "densidad_2020"]].to_string(index=False))


if __name__ == "__main__":
    main()
