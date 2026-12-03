"""Tablero: un solo archivo index.html en la raíz del repositorio con 4 mapas folium.

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/tablero.py

Requiere haber corrido antes descargar_datos.py. El tablero tiene:
  - título y cuatro cifras clave;
  - 1) puntos de compromisos; 2) mapa de calor de esos puntos;
  - 3) coropleta por departamento con el dato al pasar el cursor;
  - 4) Apurímac: grilla de población WorldPop 2020 y cambio 2000–2020 por
       distrito, como capas que se prenden y se apagan;
  - fuentes al pie.
Cada mapa va dentro de un <iframe srcdoc>, así todo queda en un solo archivo.
Las teselas de OpenStreetMap se cargan de internet al abrirlo.
"""

import html
import json
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import rasterio
from branca.element import Element
from folium.plugins import HeatMap

import estilo
from limpiar_coordenadas import GADM1, cargar_limpio
from mapa1_puntos import crear_mapa as crear_mapa_puntos
from mapa2_coropleta import COLORES as COLORES_DEP, CORTES as CORTES_DEP, ETIQUETAS as ETIQ_DEP
from mapa2_coropleta import SIN_DATOS, contar
from mapa3_raster import calcular
from mapa4_cultivos import coberturas, distritos_apurimac, grilla_cultivo
from mapa5_temperatura import calcular as calcular_temperatura

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "index.html"
RASTER_2020 = RAIZ / "datos" / "apurimac_ppp_2020.tif"
ALTO_MAPA = 560

# Grilla de población (personas por píxel de ~0.85 km²): rampa verde, clases casi logarítmicas.
CORTES_GRILLA = [2, 5, 10, 25, 100, 500]
ETIQ_GRILLA = ["menos de 2", "2 – 5", "5 – 10", "10 – 25", "25 – 100", "100 – 500", "más de 500"]
COLORES_GRILLA = estilo.VERDES

# Cambio % por distrito: divergente arcilla (pierde) – gris (estable) – azul (gana). Igual que el PNG.
CORTES_CAMBIO = [-20, -10, -2, 2, 10, 20, 40]
ETIQ_CAMBIO = ["menos de −20 %", "−20 a −10 %", "−10 a −2 %", "−2 a 2 %", "2 a 10 %",
               "10 a 20 %", "20 a 40 %", "más de 40 %"]
COLORES_CAMBIO = estilo.DIVERGENTE


def miles(n: float) -> str:
    return f"{n:,.0f}".replace(",", " ")


def leyenda(titulo: str, etiquetas, colores, abajo: str = "24px", izquierda: bool = True,
            id_: str = "", visible: bool = True) -> Element:
    filas = "".join(
        f"<div style='display:flex;align-items:center;gap:6px;margin-top:3px'>"
        f"<span style='width:12px;height:12px;border-radius:2px;background:{c};"
        f"box-shadow:inset 0 0 0 1px rgba(0,0,0,.12)'></span>{e}</div>"
        for e, c in zip(etiquetas, colores))
    lado = "left:12px" if izquierda else "right:12px"
    return Element(
        f"<div id='{id_}' style='display:{'block' if visible else 'none'};"
        f"position:fixed;bottom:{abajo};{lado};z-index:600;background:rgba(255,255,255,.94);"
        f"padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.25);"
        f"font:12px/1.3 system-ui,sans-serif;color:{estilo.TINTA}'><b>{titulo}</b>{filas}</div>")


# ---------- Mapa 2: mapa de calor ----------
def mapa_calor(df) -> folium.Map:
    m = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    HeatMap(df[["LAT", "LON"]].values.tolist(), radius=24, blur=16, min_opacity=0.55,
            max_zoom=9, gradient=estilo.CALOR).add_to(m)
    m.get_root().html.add_child(leyenda(
        "Concentración de compromisos", ["baja", "media", "alta"], [estilo.CALOR[0.15], estilo.CALOR[0.7], estilo.CALOR[1.0]]))
    return m


# ---------- Mapa 3: coropleta interactiva ----------
def mapa_coropleta() -> folium.Map:
    deps = contar()
    deps["compromisos"] = deps.compromisos.fillna(0).astype(int)
    deps["geometry"] = deps.geometry.simplify(0.003, preserve_topology=True)
    deps["texto"] = deps.compromisos.map(
        lambda n: "Sin compromisos abiertos" if n == 0 else f"{n} compromiso{'s' if n != 1 else ''}")

    def color(n):
        return SIN_DATOS if n == 0 else COLORES_DEP[int(np.digitize(n, CORTES_DEP)) - 1]

    m = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    folium.GeoJson(
        deps[["nombre", "compromisos", "texto", "geometry"]].to_json(),
        name="Compromisos por departamento",
        style_function=lambda f: {"fillColor": color(f["properties"]["compromisos"]), "fillOpacity": 0.8,
                                  "color": "white", "weight": 1},
        highlight_function=lambda f: {"weight": 3, "color": estilo.TINTA, "fillOpacity": 0.9},
        tooltip=folium.GeoJsonTooltip(fields=["nombre", "texto"], aliases=["Departamento", "Compromisos"],
                                      sticky=True),
    ).add_to(m)
    m.get_root().html.add_child(leyenda("Compromisos", ETIQ_DEP + ["Sin compromisos abiertos"],
                                        COLORES_DEP + [SIN_DATOS]))
    return m


# ---------- Mapa 4: Apurímac, grilla + cambio por distrito ----------
def grilla_rgba() -> tuple[np.ndarray, list]:
    with rasterio.open(RASTER_2020) as src:
        a = src.read(1)
        nodata = src.nodata
        b = src.bounds
    rgba = np.zeros((*a.shape, 4), dtype=np.uint8)
    valido = (a != nodata) & (a >= 0)
    clase = np.digitize(a, CORTES_GRILLA)
    for i, hexa in enumerate(COLORES_GRILLA):
        sel = valido & (clase == i)
        rgba[sel, :3] = [int(hexa[j:j + 2], 16) for j in (1, 3, 5)]
        rgba[sel, 3] = 215
    return rgba, [[b.bottom, b.left], [b.top, b.right]]


def mapa_region() -> tuple[folium.Map, gpd.GeoDataFrame]:
    d = calcular()  # 80 distritos con pob_2000, pob_2020, cambio_pct, densidad
    d["geometry"] = d.geometry.simplify(0.001, preserve_topology=True)
    for c in ["pob_2000", "pob_2020"]:
        d[f"{c}_t"] = d[c].map(miles)
    d["cambio_t"] = d.cambio_pct.map(lambda v: f"{v:+.1f} %".replace("-", "−"))
    d["densidad_t"] = d.densidad_2020.map(lambda v: f"{v:.1f} hab/km²")

    minx, miny, maxx, maxy = d.total_bounds
    m = folium.Map(tiles="OpenStreetMap")
    m.fit_bounds([[miny, minx], [maxy, maxx]])

    rgba, limites = grilla_rgba()
    folium.raster_layers.ImageOverlay(
        rgba, bounds=limites, mercator_project=True, name="Grilla de población 2020 (WorldPop, 1 km)",
        show=True, zindex=2,
    ).add_to(m)

    def color(v):
        return COLORES_CAMBIO[int(np.digitize(v, CORTES_CAMBIO))]

    folium.GeoJson(
        d[["provincia", "distrito", "pob_2000_t", "pob_2020_t", "cambio_t", "densidad_t", "cambio_pct",
           "geometry"]].to_json(),
        name="Cambio de población 2000–2020 por distrito",
        show=False,
        style_function=lambda f: {"fillColor": color(f["properties"]["cambio_pct"]), "fillOpacity": 0.8,
                                  "color": "white", "weight": 0.8},
        highlight_function=lambda f: {"weight": 3, "color": estilo.TINTA},
        tooltip=folium.GeoJsonTooltip(
            fields=["distrito", "provincia", "pob_2000_t", "pob_2020_t", "cambio_t", "densidad_t"],
            aliases=["Distrito", "Provincia", "Población 2000", "Población 2020", "Cambio", "Densidad 2020"],
            sticky=True),
    ).add_to(m)

    # Contorno del departamento, siempre visible
    deps = gpd.read_file(GADM1)
    folium.GeoJson(deps[deps.NAME_1 == "Apurímac"].geometry.simplify(0.001).to_json(),
                   name="Límite de Apurímac", control=False,
                   style_function=lambda f: {"fill": False, "color": estilo.TINTA, "weight": 2}).add_to(m)

    folium.LayerControl(collapsed=False, position="topright").add_to(m)
    m.get_root().html.add_child(leyenda("Personas por píxel (~1 km²), 2020", ETIQ_GRILLA, COLORES_GRILLA,
                                        id_="ley-grilla"))
    m.get_root().html.add_child(leyenda("Cambio 2000 → 2020", ETIQ_CAMBIO, COLORES_CAMBIO,
                                        izquierda=False, id_="ley-cambio", visible=False))
    # Cada leyenda aparece solo cuando su capa está prendida.
    # Se ejecuta al terminar de cargar, cuando el mapa ya existe.
    m.get_root().html.add_child(Element(f"""<script>
      window.addEventListener("load", function () {{
        var mapa = window["{m.get_name()}"];
        var ids = {{"Grilla": "ley-grilla", "Cambio": "ley-cambio"}};
        function mostrar(nombre, si) {{
          for (var k in ids) if (nombre.indexOf(k) === 0)
            document.getElementById(ids[k]).style.display = si ? "block" : "none";
        }}
        mapa.on("overlayadd", function (e) {{ mostrar(e.name, true); }});
        mapa.on("overlayremove", function (e) {{ mostrar(e.name, false); }});
      }});</script>"""))
    return m, d


# ---------- Mapa 5: Apurímac, frío, calor y chacras ----------
def bloque_leyenda(id_: str, titulo: str, etiquetas, colores, visible: bool) -> str:
    filas = "".join(
        f"<div style='display:flex;align-items:center;gap:6px;margin-top:3px'>"
        f"<span style='width:12px;height:12px;border-radius:2px;background:{c};"
        f"box-shadow:inset 0 0 0 1px rgba(0,0,0,.12)'></span>{e}</div>"
        for e, c in zip(etiquetas, colores))
    return (f"<div id='{id_}' style='display:{'block' if visible else 'none'};background:rgba(255,255,255,.94);"
            f"padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.25)'><b>{titulo}</b>{filas}</div>")


def mapa_clima(poblacion: gpd.GeoDataFrame) -> folium.Map:
    d = calcular_temperatura()
    cob = coberturas(distritos_apurimac())
    d = d.merge(cob[["codigo_gadm", "cultivo"]], on="codigo_gadm")
    d = d.merge(poblacion[["codigo_gadm", "cambio_pct"]], on="codigo_gadm")
    d["geometry"] = d.geometry.simplify(0.001, preserve_topology=True)
    d["heladas_t"] = d.heladas_anio.map(lambda v: f"{v:.0f} días")
    d["heladas_tend_t"] = d.heladas_tend.map(lambda v: f"{v:+.1f} días por década".replace("-", "−"))
    d["tmax_tend_t"] = d.tmax_tend.map(lambda v: f"+{v:.2f} °C por década")
    d["cultivo_t"] = d.cultivo.map(lambda v: f"{v:.1f} %")
    d["poblacion_t"] = d.cambio_pct.map(lambda v: f"{v:+.1f} % (2000–2020)".replace("-", "−"))

    minx, miny, maxx, maxy = d.total_bounds
    m = folium.Map(tiles="OpenStreetMap")
    m.fit_bounds([[miny, minx], [maxy, maxx]])

    capas = [  # (nombre, columna, cortes, colores, etiquetas, visible, id de la leyenda)
        ("Heladas: días al año", "heladas_anio", [1, 15, 45, 90, 150], estilo.FRIO,
         ["casi ninguna (< 1)", "1 – 15", "15 – 45", "45 – 90", "90 – 150", "más de 150"], True, "ley-heladas"),
        ("Menos heladas: cambio por década", "heladas_tend", [-10, -5, -1, 1, 5], estilo.HELADAS_CAMBIO,
         ["−10 días o más", "−10 a −5", "−5 a −1", "sin cambio (±1)", "+1 a +5", "más de +5"], False, "ley-menos"),
        ("Calor: aumento de la máxima", "tmax_tend", [0.31, 0.33, 0.35, 0.37], estilo.CALIDO,
         ["+0.29 a +0.31 °C", "+0.31 a +0.33 °C", "+0.33 a +0.35 °C", "+0.35 a +0.37 °C", "más de +0.37 °C"],
         False, "ley-calor"),
    ]
    campos = ["distrito", "provincia", "heladas_t", "heladas_tend_t", "tmax_tend_t", "cultivo_t", "poblacion_t"]
    alias = ["Distrito", "Provincia", "Heladas al año", "Cambio en heladas", "Máxima", "Tierra de cultivo",
             "Población"]
    bloques, ids = [], {}
    for nombre, col, cortes, colores, etiquetas, visible, id_ in capas:
        folium.GeoJson(
            d[campos + [col, "geometry"]].to_json(), name=nombre, show=visible,
            style_function=lambda f, col=col, cortes=cortes, colores=colores: {
                "fillColor": colores[int(np.digitize(f["properties"][col], cortes))],
                "fillOpacity": 0.82, "color": "white", "weight": 0.7},
            highlight_function=lambda f: {"weight": 3, "color": estilo.TINTA},
            tooltip=folium.GeoJsonTooltip(fields=campos, aliases=alias, sticky=True),
        ).add_to(m)
        usados = sorted(set(np.digitize(d[col], cortes)))
        bloques.append(bloque_leyenda(id_, nombre, [etiquetas[i] for i in usados],
                                      [colores[i] for i in usados], visible))
        ids[nombre] = id_

    # Chacras: grilla de 300 m de ESA WorldCover
    frac, t = grilla_cultivo(distritos_apurimac())
    cortes_c = [0.02, 0.1, 0.25, 0.5]
    colores_c = estilo.VERDES[2:6]
    rgba = np.zeros((*frac.shape, 4), dtype=np.uint8)
    clase = np.digitize(np.nan_to_num(frac, nan=0), cortes_c)
    for i, hexa in enumerate(colores_c, start=1):
        sel = clase == i
        rgba[sel, :3] = [int(hexa[j:j + 2], 16) for j in (1, 3, 5)]
        rgba[sel, 3] = 235
    limites = [[t.f + t.e * frac.shape[0], t.c], [t.f, t.c + t.a * frac.shape[1]]]
    nombre_c = "Chacras 2021 (satélite, 300 m)"
    # Plano propio por encima de los distritos, sin bloquear el cursor (para que funcionen los recuadros).
    folium.map.CustomPane("chacras", z_index=450, pointer_events=False).add_to(m)
    folium.raster_layers.ImageOverlay(rgba, bounds=limites, mercator_project=True, name=nombre_c,
                                      show=False, pane="chacras").add_to(m)
    bloques.append(bloque_leyenda("ley-chacras", "Chacras: cultivo en la celda",
                                  ["2 – 10 %", "10 – 25 %", "25 – 50 %", "más de 50 %"], colores_c, False))
    ids[nombre_c] = "ley-chacras"

    deps = gpd.read_file(GADM1)
    folium.GeoJson(deps[deps.NAME_1 == "Apurímac"].geometry.simplify(0.001).to_json(),
                   name="Límite de Apurímac", control=False,
                   style_function=lambda f: {"fill": False, "color": estilo.TINTA, "weight": 2}).add_to(m)
    folium.LayerControl(collapsed=False, position="topright").add_to(m)

    # Leyendas apiladas abajo a la izquierda; cada una aparece solo con su capa.
    m.get_root().html.add_child(Element(
        "<div style='position:fixed;bottom:24px;left:12px;z-index:600;display:flex;flex-direction:column;"
        f"gap:8px;font:12px/1.3 system-ui,sans-serif;color:{estilo.TINTA}'>{''.join(bloques)}</div>"))
    m.get_root().html.add_child(Element(f"""<script>
      window.addEventListener("load", function () {{
        var mapa = window["{m.get_name()}"];
        var ids = {json.dumps(ids, ensure_ascii=False)};
        function mostrar(nombre, si) {{
          if (ids[nombre]) document.getElementById(ids[nombre]).style.display = si ? "block" : "none";
        }}
        mapa.on("overlayadd", function (e) {{ mostrar(e.name, true); }});
        mapa.on("overlayremove", function (e) {{ mostrar(e.name, false); }});
      }});</script>"""))
    return m


def incrustar(mapa: folium.Map) -> str:
    codigo = mapa.get_root().render()
    return (f'<iframe class="mapa" title="mapa" loading="lazy" '
            f'srcdoc="{html.escape(codigo, quote=True)}"></iframe>')


def pagina(cifras, secciones) -> str:
    tarjetas = "".join(
        f"<div class='cifra'><div class='valor'>{v}</div><div class='etiqueta'>{e}</div>"
        f"<div class='nota'>{n}</div></div>" for v, e, n in cifras)
    bloques = "".join(
        f"<section><h2>{n}. {t}</h2><p class='desc'>{desc}</p>{incrustar(m)}</section>"
        for n, (t, desc, m) in enumerate(secciones, 1))
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compromisos y población</title>
<style>
  :root {{
    --fondo: {estilo.FONDO}; --superficie: #ffffff; --tinta: {estilo.TINTA}; --tinta-2: {estilo.TINTA_SUAVE};
    --borde: {estilo.BORDE}; --acento: {estilo.ACENTO};
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--fondo); color: var(--tinta);
         font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }}
  main {{ max-width: 1100px; margin: 0 auto; padding: 32px 16px 48px; }}
  h1 {{ font-size: 1.75rem; line-height: 1.2; margin: 0 0 6px; }}
  .sub {{ color: var(--tinta-2); margin: 0 0 24px; }}
  .cifras {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 32px; }}
  .cifra {{ background: var(--superficie); border: 1px solid var(--borde); border-radius: 10px; padding: 14px 16px; }}
  .valor {{ font-size: 2rem; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }}
  .etiqueta {{ font-weight: 600; margin-top: 4px; }}
  .nota {{ color: var(--tinta-2); font-size: .85rem; }}
  section {{ background: var(--superficie); border: 1px solid var(--borde); border-radius: 10px;
            padding: 18px 18px 12px; margin-bottom: 20px; }}
  h2 {{ font-size: 1.15rem; margin: 0 0 4px; }}
  .desc {{ color: var(--tinta-2); margin: 0 0 12px; font-size: .92rem; }}
  iframe.mapa {{ width: 100%; height: {ALTO_MAPA}px; border: 0; border-radius: 6px; display: block; }}
  footer {{ color: var(--tinta-2); font-size: .85rem; border-top: 1px solid var(--borde);
           padding-top: 16px; margin-top: 28px; }}
  footer li {{ margin-bottom: 4px; }}
  a {{ color: var(--acento); }}
  @media (max-width: 760px) {{
    .cifras {{ grid-template-columns: repeat(2, 1fr); }}
    h1 {{ font-size: 1.4rem; }}
    iframe.mapa {{ height: 440px; }}
  }}
</style>
</head>
<body>
<main>
  <h1>Compromisos abiertos en espacios de diálogo y población</h1>
  <p class="sub">Perú, junio de 2026 · Detalle de población para Apurímac, 2000–2020</p>
  <div class="cifras">{tarjetas}</div>
  {bloques}
  <footer>
    <b>Fuentes</b>
    <ul>
      <li>Compromisos: Plataforma Nacional de Datos Abiertos, «Compromisos Abiertos en Espacios de Diálogo»
        (junio de 2026). 90 coordenadas corregidas; ver README del repositorio.</li>
      <li>Límites administrativos: GADM 4.1, niveles 1 (departamentos) y 3 (distritos).</li>
      <li>Población: WorldPop, Global 2000–2020, 1 km, sin restringir (per_ppp_2000 y per_ppp_2020).
        El total de Apurímac en 2020 (437 042) queda 1.5 % sobre la estimación del INEI (430 736).</li>
      <li>Temperatura: SENAMHI, PISCOt v1.1 (0.1°, mínima diaria y máxima mensual, 1981–2016), vía IRI Data Library.
        Helada: día con mínima bajo 0 °C.</li>
      <li>Tierra de cultivo: ESA WorldCover 2021 (10 m). Subestima las parcelas andinas pequeñas o en descanso:
        muestra dónde hay chacras, no cuántas hectáreas.</li>
      <li>Mapas base: © colaboradores de OpenStreetMap.</li>
    </ul>
    Elaboración propia.
  </footer>
</main>
</body>
</html>
"""


def main() -> None:
    df = cargar_limpio()
    m4, distritos = mapa_region()
    apurimac = int((df["REGIÓN"] == "APURÍMAC").sum())
    p0, p1 = distritos.pob_2000.sum(), distritos.pob_2020.sum()

    cifras = [
        (miles(len(df)), "Compromisos abiertos", f"en {df['NOMBRE DEL CASO'].nunique()} mesas de diálogo"),
        (str(df["REGIÓN"].nunique()), "Departamentos", "con al menos un compromiso abierto"),
        (str(apurimac), "Compromisos en Apurímac", f"{apurimac / len(df) * 100:.0f} % del total, el primero"),
        (f"{(p1 / p0 - 1) * 100:+.1f} %".replace("-", "−"), "Población de Apurímac",
         f"{miles(p0)} → {miles(p1)} hab., 2000–2020"),
    ]
    secciones = [
        ("Compromisos", "Un punto por compromiso. Los grupos se separan al acercarse; "
         "clic en un punto para ver el caso, la región y el tipo.", crear_mapa_puntos(df)),
        ("Dónde se concentran", "Mapa de calor de los mismos 506 puntos. Los compromisos comparten "
         "61 ubicaciones, así que las zonas más intensas reúnen muchos compromisos de un mismo caso.",
         mapa_calor(df)),
        ("Compromisos por departamento", "Pasa el cursor sobre un departamento para ver el dato. "
         "Gris: cero compromisos abiertos en el registro.", mapa_coropleta()),
        ("Apurímac: población", "Usa el control de capas (arriba a la derecha) para prender la grilla de "
         "población 2020 o el cambio 2000–2020 por distrito; pasa el cursor sobre un distrito para ver sus cifras.",
         m4),
        ("Apurímac: frío, calor y chacras", "Heladas y temperatura máxima 1981–2016 (SENAMHI, PISCO) y tierra de "
         "cultivo 2021 (satélite). Prende las capas en el control de arriba a la derecha; pasa el cursor sobre un "
         "distrito para ver todas sus cifras, incluido el cambio de población.", mapa_clima(distritos)),
    ]
    SALIDA.write_text(pagina(cifras, secciones), encoding="utf-8")
    print(f"Guardado en {SALIDA.relative_to(RAIZ)} ({SALIDA.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
