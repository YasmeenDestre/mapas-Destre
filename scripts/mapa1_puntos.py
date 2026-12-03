"""Mapa 1: un punto por compromiso abierto en espacios de diálogo (folium).

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/mapa1_puntos.py

Usa las coordenadas corregidas por scripts/limpiar_coordenadas.py (ver README.md)
y guarda mapas/mapa1_puntos.html.
"""

import html
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import MarkerCluster

import estilo
from limpiar_coordenadas import cargar_limpio

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"

COLORES = estilo.TIPOS

# Grupos de puntos con la paleta sobria (los de MarkerCluster por defecto son amarillo/naranja).
ICONO_GRUPO = """
function (cluster) {
  var n = cluster.getChildCount();
  var t = n < 10 ? 30 : (n < 50 ? 36 : 44);
  var c = n < 10 ? "%s" : (n < 50 ? "%s" : "%s");
  return L.divIcon({
    html: '<div style="width:' + t + 'px;height:' + t + 'px;line-height:' + t + 'px;border-radius:50%%;' +
          'background:' + c + ';color:white;font:600 12px system-ui,sans-serif;text-align:center;' +
          'box-shadow:0 0 0 4px rgba(255,255,255,.65)">' + n + '</div>',
    className: "", iconSize: L.point(t, t)
  });
}""" % tuple(estilo.GRUPOS)


def popup(fila) -> folium.Popup:
    def e(valor):
        return html.escape(str(valor)) if pd.notna(valor) and str(valor) != "" else "—"

    texto = (
        f"<b>Caso:</b> {e(fila['NOMBRE DEL CASO'])}<br>"
        f"<b>Región:</b> {e(fila['REGIÓN'])}<br>"
        f"<b>Tipo de compromiso:</b> {e(fila['TIPO DE COMPROMISO'])}"
    )
    if fila["CORRECCION"]:
        texto += "<br><i style='color:#777'>Nota: coordenada corregida (ver README)</i>"
    return folium.Popup(texto, max_width=320)


def crear_mapa(df: pd.DataFrame) -> folium.Map:
    validos = df[df.LON.notna() & df.LAT.notna()]
    mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    grupo = MarkerCluster(name="Compromisos", options={"maxClusterRadius": 40},
                          icon_create_function=ICONO_GRUPO).add_to(mapa)

    for _, fila in validos.iterrows():
        color = COLORES.get(fila["TIPO DE COMPROMISO"], "#555555")
        folium.CircleMarker(
            location=[fila.LAT, fila.LON],
            radius=6, color="white", weight=1, fill=True, fill_color=color, fill_opacity=0.9,
            popup=popup(fila), tooltip=str(fila["NOMBRE DEL CASO"])[:60],
        ).add_to(grupo)

    leyenda = "".join(
        f"<div><span style='display:inline-block;width:11px;height:11px;border-radius:50%;"
        f"background:{c};margin-right:6px'></span>{t}</div>" for t, c in COLORES.items()
    )
    mapa.get_root().html.add_child(folium.Element(
        "<div style='position:fixed;bottom:24px;left:12px;z-index:9999;background:white;"
        "padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:13px sans-serif'>"
        f"<b>Tipo de compromiso</b>{leyenda}</div>"
    ))
    return mapa


def main() -> None:
    df = cargar_limpio()
    validos = df[df.LON.notna() & df.LAT.notna()]
    mapa = crear_mapa(df)
    SALIDA.parent.mkdir(exist_ok=True)
    mapa.save(SALIDA)

    print(f"Filas en el CSV:      {len(df)}")
    print(f"Puntos en el mapa:    {len(validos)}")
    print(f"Con coordenada corregida: {(validos.CORRECCION != '').sum()}")
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
