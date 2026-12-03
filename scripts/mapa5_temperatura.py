"""Mapa 5: frío y calor en Apurímac con PISCOt v1.1 del SENAMHI (1981–2016).

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/mapa5_temperatura.py

Datos (bajados por descargar_datos.py, ya recortados a la zona de Apurímac):
    datos/pisco_tmax_mensual_apurimac.nc   temperatura máxima mensual, 432 meses
    datos/pisco_tmin_diaria_apurimac.nc    temperatura mínima diaria, 13 149 días
La grilla es de 0.1° (~11 km).

Indicadores por distrito (GADM nivel 3):
    heladas_anio        días al año con mínima bajo 0 °C (promedio 1981–2016)
    heladas_tend        cambio en días de helada por década (tendencia lineal 1981–2016)
    tmax_media          temperatura máxima media anual (°C)
    tmax_tend           cambio de la máxima en °C por década
    tmin_tend           cambio de la mínima en °C por década
    *_p                 valor p de cada tendencia (regresión lineal de la serie anual del distrito)

Cada píxel de 11 km se reparte entre los distritos según el área que cubre: el
distrito se rasteriza en una grilla 20 veces más fina y se usa la fracción de
cada píxel que le corresponde.

Salidas: mapas/temperatura.csv y mapas/mapa5_temperatura.png (200 ppp).
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.patches import Patch
from rasterio.features import rasterize
from scipy import stats

import estilo

RAIZ = Path(__file__).resolve().parent.parent
DATOS, MAPAS = RAIZ / "datos", RAIZ / "mapas"
GADM3 = DATOS / "gadm41_PER_3.json"
TMAX = DATOS / "pisco_tmax_mensual_apurimac.nc"
TMIN = DATOS / "pisco_tmin_diaria_apurimac.nc"
ANIOS = np.arange(1981, 2017)
FINO = 20


def leer(ruta: Path) -> tuple[np.ndarray, rasterio.Affine]:
    with rasterio.open(ruta) as src:
        a = src.read().astype("float32")
        a[a < -1e30] = np.nan
        return a, src.transform


def series_anuales():
    tmax, transform = leer(TMAX)                       # (432, 20, 20)
    assert tmax.shape[0] == len(ANIOS) * 12
    tmax_anual = np.nanmean(tmax.reshape(len(ANIOS), 12, *tmax.shape[1:]), axis=1)

    tmin, _ = leer(TMIN)                               # (13149, 20, 20)
    dias = pd.date_range("1981-01-01", periods=tmin.shape[0], freq="D")
    assert dias[-1] == pd.Timestamp("2016-12-31")
    heladas = np.stack([(tmin[dias.year == a] < 0).sum(axis=0) for a in ANIOS]).astype("float32")
    tmin_anual = np.stack([np.nanmean(tmin[dias.year == a], axis=0) for a in ANIOS])
    return {"tmax": tmax_anual, "heladas": heladas, "tmin": tmin_anual}, transform


def pesos(d: gpd.GeoDataFrame, forma, transform) -> np.ndarray:
    """Matriz (distritos × píxeles) con la fracción de cada píxel que cae en cada distrito."""
    t_fino = rasterio.Affine(transform.a / FINO, 0, transform.c, 0, transform.e / FINO, transform.f)
    ids = rasterize(((g, i + 1) for i, g in enumerate(d.geometry)),
                    out_shape=(forma[0] * FINO, forma[1] * FINO), transform=t_fino, fill=0, dtype="int32")
    bloques = ids.reshape(forma[0], FINO, forma[1], FINO).transpose(0, 2, 1, 3).reshape(forma[0] * forma[1], -1)
    W = np.stack([(bloques == i + 1).sum(axis=1) for i in range(len(d))]).astype("float64")
    return W / W.sum(axis=1, keepdims=True)


def tendencia(serie: np.ndarray) -> tuple[float, float]:
    r = stats.linregress(ANIOS, serie)
    return r.slope * 10, r.pvalue  # por década


def calcular() -> gpd.GeoDataFrame:
    d = gpd.read_file(GADM3)
    d = d[d.NAME_1 == "Apurímac"][["GID_3", "NAME_2", "NAME_3", "geometry"]].reset_index(drop=True)
    d = d.rename(columns={"GID_3": "codigo_gadm", "NAME_2": "provincia", "NAME_3": "distrito"})

    series, transform = series_anuales()
    forma = series["tmax"].shape[1:]
    W = pesos(d, forma, transform)
    por_distrito = {k: (W @ v.reshape(len(ANIOS), -1).T) for k, v in series.items()}  # (distritos, años)

    filas = []
    for i in range(len(d)):
        h, tx, tn = por_distrito["heladas"][i], por_distrito["tmax"][i], por_distrito["tmin"][i]
        ht, hp = tendencia(h)
        xt, xp = tendencia(tx)
        nt, np_ = tendencia(tn)
        filas.append({"heladas_anio": h.mean(), "heladas_tend": ht, "heladas_p": hp,
                      "tmax_media": tx.mean(), "tmax_tend": xt, "tmax_p": xp,
                      "tmin_media": tn.mean(), "tmin_tend": nt, "tmin_p": np_})
    return pd.concat([d, pd.DataFrame(filas)], axis=1)


def panel(ax, d, provincias, columna, cortes, colores, etiquetas, titulo, ley_titulo):
    clase = np.digitize(d[columna], cortes)
    d.plot(ax=ax, color=[colores[c] for c in clase], edgecolor="white", linewidth=0.4)
    provincias.boundary.plot(ax=ax, color=estilo.TINTA, linewidth=0.8)
    ax.set_title(titulo, loc="left", fontsize=11, fontweight="bold", color=estilo.TINTA)
    usados = sorted(set(clase))
    ax.legend(handles=[Patch(facecolor=colores[i], edgecolor="#c9c8c3" if colores[i] == "#eeede8" else "none",
                             label=etiquetas[i]) for i in usados],
              title=ley_titulo, loc="upper left", bbox_to_anchor=(0.0, 0.0), ncol=2, frameon=False,
              fontsize=7.5, title_fontsize=8, labelcolor=estilo.TINTA, alignment="left",
              columnspacing=1.0, handlelength=1.4)
    ax.set_axis_off()
    miny, maxy = d.total_bounds[1], d.total_bounds[3]
    ax.set_aspect(1 / np.cos(np.radians((miny + maxy) / 2)))


def dibujar(d: gpd.GeoDataFrame) -> None:
    provincias = d.dissolve("provincia").reset_index()
    provincias["geometry"] = provincias.to_crs(32718).buffer(60).buffer(-60).to_crs(4326)

    fig, ejes = plt.subplots(1, 3, figsize=(15, 6.6))
    fig.patch.set_facecolor("white")
    panel(ejes[0], d, provincias, "heladas_anio", [1, 15, 45, 90, 150], estilo.FRIO,
          ["casi ninguna (< 1)", "1 – 15", "15 – 45", "45 – 90", "90 – 150", "más de 150"],
          "Heladas", "Días de helada al año (1981–2016)")
    panel(ejes[1], d, provincias, "heladas_tend", [-10, -5, -1, 1, 5], estilo.HELADAS_CAMBIO,
          ["−10 o menos", "−10 a −5", "−5 a −1", "sin cambio (±1)", "+1 a +5", "más de +5"],
          "¿Más o menos heladas?", "Cambio en días de helada por década")
    panel(ejes[2], d, provincias, "tmax_tend", [0.31, 0.33, 0.35, 0.37], estilo.CALIDO,
          ["+0.29 a +0.31 °C", "+0.31 a +0.33 °C", "+0.33 a +0.35 °C", "+0.35 a +0.37 °C", "más de +0.37 °C"],
          "Calor", "Aumento de la máxima por década (todos significativos)")

    sig_h = (d.heladas_p < 0.05).sum()
    sig_x = ((d.tmax_p < 0.05) & (d.tmax_tend > 0)).sum()
    fig.text(0.02, 0.965, "Frío y calor en Apurímac, 1981–2016", fontsize=15, fontweight="bold",
             color=estilo.TINTA, ha="left", va="top")
    fig.text(0.02, 0.92,
             f"La máxima subió en promedio {d.tmax_tend.mean():.2f} °C por década "
             f"(significativo en {sig_x} de {len(d)} distritos). "
             f"Las heladas cambiaron {d.heladas_tend.mean():+.1f} días por década en promedio "
             f"(significativo en {sig_h} distritos).".replace("-", "−"),
             fontsize=9.5, color=estilo.TINTA_SUAVE, ha="left", va="top")
    fig.text(0.02, 0.025,
             "Fuente: SENAMHI, PISCOt v1.1 (grilla de 0.1°, temperatura mínima diaria y máxima mensual), vía IRI Data Library. "
             "Límites: GADM 4.1. Elaboración propia.\nHelada: día con temperatura mínima bajo 0 °C. "
             "Tendencias: regresión lineal de la serie anual de cada distrito.",
             fontsize=7.5, color=estilo.TINTA_SUAVE, ha="left", va="bottom", linespacing=1.4)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.84, bottom=0.2, wspace=0.04)
    fig.savefig(MAPAS / "mapa5_temperatura.png", dpi=200, facecolor="white")
    plt.close(fig)


def main() -> None:
    d = calcular()
    dibujar(d)
    t = pd.DataFrame(d.drop(columns="geometry")).sort_values(["provincia", "distrito"])
    t = t.round({c: 3 if c.endswith("_p") else 2 for c in t.columns if t[c].dtype.kind == "f"})
    t.to_csv(MAPAS / "temperatura.csv", index=False, encoding="utf-8")
    print(t.describe().round(2).T[["mean", "min", "max"]].to_string())
    print("Guardado en mapas/temperatura.csv y mapas/mapa5_temperatura.png")


if __name__ == "__main__":
    main()
