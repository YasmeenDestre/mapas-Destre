"""Mapa 2: coropleta de compromisos abiertos por departamento.

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/mapa2_coropleta.py

Cuenta los compromisos por departamento con un cruce espacial (geopandas.sjoin)
entre los puntos limpios (ver limpiar_coordenadas.py) y los límites de GADM
nivel 1, y guarda mapas/mapa2_coropleta.png a 200 ppp.
"""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

import estilo
from limpiar_coordenadas import GADM1, cargar_limpio, normalizar

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"
CRS_MAPA = 32718  # UTM 18S, proyección métrica para el Perú

# Clases fijas (los valores van de 2 a 141, muy sesgados) y una rampa verde azulado -> azul pizarra.
CORTES = [1, 6, 16, 31, 61, np.inf]
ETIQUETAS = ["1 – 5", "6 – 15", "16 – 30", "31 – 60", "61 o más"]
COLORES = estilo.SECUENCIAL
SIN_DATOS = estilo.SIN_DATOS
BORDE = "#ffffff"
TINTA, TINTA_SUAVE = estilo.TINTA, estilo.TINTA_SUAVE

# Nombres de GADM (sin espacios) -> nombres para mostrar
NOMBRES = {"LaLibertad": "La Libertad", "SanMartín": "San Martín", "MadredeDios": "Madre de Dios",
           "LimaProvince": "Lima Metropolitana", "Ancash": "Áncash"}


def contar() -> gpd.GeoDataFrame:
    df = cargar_limpio()
    puntos = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.LON, df.LAT), crs=4326)
    deps = gpd.read_file(GADM1)[["GID_1", "NAME_1", "geometry"]]

    cruce = gpd.sjoin(puntos, deps, how="inner", predicate="within")
    conteo = cruce.groupby("GID_1").size().rename("compromisos")

    # Control: el conteo espacial debe coincidir con la columna REGIÓN del CSV.
    por_columna = df["REGIÓN"].map(normalizar).value_counts().sort_index()
    por_espacio = cruce["NAME_1"].map(normalizar).value_counts().sort_index()
    if not por_columna.equals(por_espacio) or len(cruce) != len(df):
        raise ValueError("El conteo espacial no coincide con la columna REGIÓN; revisar coordenadas.")

    deps = deps.merge(conteo, on="GID_1", how="left")  # 0 compromisos abiertos -> NaN (gris)
    deps["nombre"] = deps.NAME_1.map(lambda n: NOMBRES.get(n, n))
    return deps


def dibujar(deps: gpd.GeoDataFrame) -> None:
    deps = deps.to_crs(CRS_MAPA)
    con = deps[deps.compromisos.notna()].copy()
    sin = deps[deps.compromisos.isna()]
    con["clase"] = np.digitize(con.compromisos, CORTES) - 1

    fig, ax = plt.subplots(figsize=(7.5, 9.5))
    fig.patch.set_facecolor("white")
    sin.plot(ax=ax, color=SIN_DATOS, edgecolor=BORDE, linewidth=0.8)
    con.plot(ax=ax, color=[COLORES[c] for c in con.clase], edgecolor=BORDE, linewidth=0.8)

    # Etiqueta con el número en cada departamento con datos
    for _, d in con.iterrows():
        p = d.geometry.representative_point()
        oscuro = d.clase >= 2
        ax.annotate(f"{int(d.compromisos)}", (p.x, p.y), ha="center", va="center", fontsize=8.5,
                    fontweight="bold", color="white" if oscuro else TINTA)
    ax.set_axis_off()
    ax.set_aspect("equal")

    leyenda = [Patch(facecolor=c, edgecolor="none", label=e) for c, e in zip(COLORES, ETIQUETAS)]
    leyenda.append(Patch(facecolor=SIN_DATOS, edgecolor="none", label="Sin compromisos abiertos"))
    ax.legend(handles=leyenda, title="Compromisos", loc="lower left", frameon=False,
              fontsize=9, title_fontsize=9.5, labelcolor=TINTA, alignment="left",
              handlelength=1.6, handleheight=1.1)

    total = int(con.compromisos.sum())
    fig.text(0.06, 0.965, "Compromisos abiertos en espacios de diálogo por departamento",
             fontsize=13, fontweight="bold", color=TINTA, ha="left", va="top")
    fig.text(0.06, 0.935, f"Perú, junio de 2026 · {total} compromisos en {len(con)} departamentos",
             fontsize=9.5, color=TINTA_SUAVE, ha="left", va="top")
    fig.text(0.06, 0.03,
             "Fuente: Plataforma Nacional de Datos Abiertos, «Compromisos Abiertos en Espacios de Diálogo» (jun. 2026).\n"
             "Límites: GADM 4.1. Coordenadas corregidas según README. Elaboración propia.",
             fontsize=7.5, color=TINTA_SUAVE, ha="left", va="bottom", linespacing=1.4)

    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.07)
    SALIDA.parent.mkdir(exist_ok=True)
    fig.savefig(SALIDA, dpi=200, facecolor="white")
    plt.close(fig)


def main() -> None:
    deps = contar()
    dibujar(deps)
    tabla = deps[["nombre", "compromisos"]].sort_values("compromisos", ascending=False)
    tabla["compromisos"] = tabla.compromisos.fillna(0).astype(int)
    print(tabla.to_string(index=False))
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
