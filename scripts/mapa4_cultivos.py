"""Mapa 4: tierras de cultivo (chacras) de Apurímac con ESA WorldCover 2021.

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/mapa4_cultivos.py

Pasos:
  1. Para cada distrito de Apurímac (GADM nivel 3) cuenta los píxeles de 10 m
     de cada clase de cobertura de WorldCover dentro del distrito.
  2. Calcula el porcentaje y las hectáreas de tierra de cultivo (clase 40).
  3. Hace una grilla de 300 m con la proporción de cultivo (para ver dónde
     están las chacras dentro de cada distrito).
  4. Guarda mapas/cultivos.csv y mapas/mapa4_cultivos.png (200 ppp).
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from rasterio.features import geometry_mask
from rasterio.mask import mask
from rasterio.windows import from_bounds

import estilo

RAIZ = Path(__file__).resolve().parent.parent
DATOS, MAPAS = RAIZ / "datos", RAIZ / "mapas"
WORLDCOVER = DATOS / "ESA_WorldCover_10m_2021_v200_S15W075_Map.tif"
GADM3 = DATOS / "gadm41_PER_3.json"
CRS_AREA = 6933
AGREGA = 30  # 30 × 10 m = grilla de 300 m para el dibujo

CLASES = {10: "bosque", 20: "arbustal", 30: "pastizal", 40: "cultivo", 50: "urbano",
          60: "suelo desnudo", 70: "nieve y hielo", 80: "agua", 90: "humedal", 95: "manglar", 100: "musgo y liquen"}

CORTES_PCT = [2, 5, 10, 15]
ETIQ_PCT = ["menos de 2 %", "2 – 5 %", "5 – 10 %", "10 – 15 %", "15 % o más"]
COLORES_PCT = estilo.VERDES[1:6]


def distritos_apurimac() -> gpd.GeoDataFrame:
    d = gpd.read_file(GADM3)
    d = d[d.NAME_1 == "Apurímac"][["GID_3", "NAME_2", "NAME_3", "geometry"]].reset_index(drop=True)
    d = d.rename(columns={"GID_3": "codigo_gadm", "NAME_2": "provincia", "NAME_3": "distrito"})
    d["area_km2"] = d.to_crs(CRS_AREA).area / 1e6
    return d


def coberturas(d: gpd.GeoDataFrame) -> pd.DataFrame:
    filas = []
    with rasterio.open(WORLDCOVER) as src:
        for _, r in d.iterrows():
            arr, _ = mask(src, [r.geometry], crop=True, nodata=0, filled=True)
            vals, cuentas = np.unique(arr[arr > 0], return_counts=True)
            total = cuentas.sum()
            fila = {"codigo_gadm": r.codigo_gadm}
            for v, c in zip(vals, cuentas):
                fila[CLASES.get(int(v), str(v))] = c / total * 100
            filas.append(fila)
    return pd.DataFrame(filas).fillna(0)


def grilla_cultivo(d: gpd.GeoDataFrame):
    """Proporción de píxeles de cultivo en celdas de 300 m, solo dentro de Apurímac."""
    region = d.union_all()
    with rasterio.open(WORLDCOVER) as src:
        ventana = from_bounds(*region.bounds, transform=src.transform).round_offsets().round_lengths()
        alto = int(ventana.height) // AGREGA * AGREGA
        ancho = int(ventana.width) // AGREGA * AGREGA
        frac = np.zeros((alto // AGREGA, ancho // AGREGA), dtype="float32")
        paso = AGREGA * 100  # se lee por franjas para no cargar todo en memoria
        for fila in range(0, alto, paso):
            h = min(paso, alto - fila)
            w = rasterio.windows.Window(ventana.col_off, ventana.row_off + fila, ancho, h)
            bloque = src.read(1, window=w) == 40
            frac[fila // AGREGA:(fila + h) // AGREGA] = bloque.reshape(
                h // AGREGA, AGREGA, ancho // AGREGA, AGREGA).mean(axis=(1, 3))
        t = src.window_transform(ventana)
    transform = rasterio.Affine(t.a * AGREGA, t.b, t.c, t.d, t.e * AGREGA, t.f)
    fuera = geometry_mask([region], out_shape=frac.shape, transform=transform)
    frac[fuera] = np.nan
    return frac, transform


def dibujar(d: gpd.GeoDataFrame, frac: np.ndarray, transform) -> None:
    provincias = d.dissolve("provincia").reset_index()
    provincias["geometry"] = provincias.to_crs(32718).buffer(60).buffer(-60).to_crs(4326)
    minx, miny, maxx, maxy = d.total_bounds
    extent = [transform.c, transform.c + transform.a * frac.shape[1],
              transform.f + transform.e * frac.shape[0], transform.f]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 7.8))
    fig.patch.set_facecolor("white")

    # Panel 1: dónde están las chacras (grilla de 300 m)
    cortes_g = [0.02, 0.1, 0.25, 0.5]
    cmap_g = ListedColormap(["#f1f3ef"] + estilo.VERDES[2:7:1][:4])
    norm_g = BoundaryNorm([0] + cortes_g + [1.0001], cmap_g.N)
    a1.imshow(frac, extent=extent, cmap=cmap_g, norm=norm_g, interpolation="nearest")
    d.boundary.plot(ax=a1, color="white", linewidth=0.35)
    provincias.boundary.plot(ax=a1, color=estilo.TINTA, linewidth=0.8)
    a1.set_title("Dónde están las chacras", loc="left", fontsize=11.5, fontweight="bold", color=estilo.TINTA)
    ley1 = [Patch(facecolor=c, label=e) for c, e in zip(
        cmap_g.colors, ["casi nada (< 2 %)", "2 – 10 %", "10 – 25 %", "25 – 50 %", "más de 50 %"])]
    a1.legend(handles=ley1, title="Cultivo en celdas de 300 m", loc="upper left", bbox_to_anchor=(0.0, 0.0),
              ncol=5, frameon=False, fontsize=7.5, title_fontsize=8, labelcolor=estilo.TINTA,
              alignment="left", columnspacing=1.0, handlelength=1.4)

    # Panel 2: porcentaje de cultivo por distrito
    clase = np.digitize(d.cultivo, CORTES_PCT)
    d.plot(ax=a2, color=[COLORES_PCT[c] for c in clase], edgecolor="white", linewidth=0.5)
    provincias.boundary.plot(ax=a2, color=estilo.TINTA, linewidth=0.8)
    for _, p in provincias.iterrows():
        pt = p.geometry.representative_point()
        a2.annotate(p.provincia.upper(), (pt.x, pt.y), ha="center", va="center", fontsize=7,
                    fontweight="bold", color=estilo.TINTA,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75))
    a2.set_title("Porcentaje del distrito que es tierra de cultivo", loc="left", fontsize=11.5,
                 fontweight="bold", color=estilo.TINTA)
    ley2 = [Patch(facecolor=c, label=e) for c, e in zip(COLORES_PCT, ETIQ_PCT)]
    a2.legend(handles=ley2, title="Cultivo por distrito", loc="upper left", bbox_to_anchor=(0.0, 0.0),
              ncol=5, frameon=False, fontsize=7.5, title_fontsize=8, labelcolor=estilo.TINTA,
              alignment="left", columnspacing=1.0, handlelength=1.4)

    for a in (a1, a2):
        a.set_xlim(minx - 0.03, maxx + 0.03)
        a.set_ylim(miny - 0.03, maxy + 0.03)
        a.set_axis_off()
        a.set_aspect(1 / np.cos(np.radians((miny + maxy) / 2)))

    total_ha = d.cultivo_ha.sum()
    fig.text(0.03, 0.975, "Chacras de Apurímac", fontsize=15, fontweight="bold", color=estilo.TINTA,
             ha="left", va="top")
    fig.text(0.03, 0.937,
             f"Tierra de cultivo detectada por satélite en 2021: {total_ha:,.0f} ha".replace(",", " ")
             + f", el {total_ha / (d.area_km2.sum() * 100) * 100:.1f} % del departamento",
             fontsize=10, color=estilo.TINTA_SUAVE, ha="left", va="top")
    fig.text(0.03, 0.025,
             "Fuente: ESA WorldCover 2021 (10 m, clase «cultivo»). Límites: GADM 4.1. Elaboración propia.\n"
             "El satélite subestima las parcelas pequeñas y en ladera, y puede confundir cultivos en descanso con pastizal.",
             fontsize=7.5, color=estilo.TINTA_SUAVE, ha="left", va="bottom", linespacing=1.4)
    fig.subplots_adjust(left=0.02, right=0.99, top=0.85, bottom=0.16, wspace=0.05)
    fig.savefig(MAPAS / "mapa4_cultivos.png", dpi=200, facecolor="white")
    plt.close(fig)


def main() -> None:
    d = distritos_apurimac()
    cob = coberturas(d)
    d = d.merge(cob, on="codigo_gadm")
    d["cultivo_ha"] = d.cultivo / 100 * d.area_km2 * 100
    frac, transform = grilla_cultivo(d)
    dibujar(d, frac, transform)

    cols = ["codigo_gadm", "provincia", "distrito", "area_km2", "cultivo_ha", "cultivo",
            "pastizal", "arbustal", "bosque", "suelo desnudo", "urbano"]
    t = pd.DataFrame(d[[c for c in cols if c in d.columns]]).rename(
        columns={"cultivo": "cultivo_pct", "pastizal": "pastizal_pct", "arbustal": "arbustal_pct",
                 "bosque": "bosque_pct", "suelo desnudo": "suelo_desnudo_pct", "urbano": "urbano_pct"})
    t = t.round(1).sort_values(["provincia", "distrito"])
    t.to_csv(MAPAS / "cultivos.csv", index=False, encoding="utf-8")
    print(f"Distritos: {len(t)} | cultivo total: {t.cultivo_ha.sum():,.0f} ha")
    print("Guardado en mapas/cultivos.csv y mapas/mapa4_cultivos.png")


if __name__ == "__main__":
    main()
