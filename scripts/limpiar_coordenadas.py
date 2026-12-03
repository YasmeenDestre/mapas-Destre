"""Limpia las coordenadas del CSV de compromisos abiertos.

Uso (desde la raíz del proyecto):
    .venv/bin/python scripts/limpiar_coordenadas.py

Lee  datos/Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv (latin-1, ";")
Crea datos/compromisos_limpio.csv (UTF-8, ","), con todas las columnas originales
sin tocar y tres columnas nuevas:
    LON, LAT     coordenadas corregidas (números)
    CORRECCION   qué se cambió en esa fila; vacío si no se cambió nada

Cada regla está explicada en README.md (sección "Corrección de coordenadas").
Otros scripts pueden usar `cargar_limpio()` para trabajar con los datos limpios.
"""

import unicodedata
from pathlib import Path

import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CSV_ORIGINAL = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
CSV_LIMPIO = RAIZ / "datos" / "compromisos_limpio.csv"
GADM1 = RAIZ / "datos" / "gadm41_PER_1.json"
GADM3 = RAIZ / "datos" / "gadm41_PER_3.json"

# Ciudad de Atalaya (capital de la provincia de Atalaya, Ucayali), aprox. 10°43'S 73°45'W.
ATALAYA_CIUDAD = (-73.7556, -10.7294)


def normalizar(texto) -> str:
    sin_tildes = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return sin_tildes.upper().replace(" ", "")


def punto_de_distritos(distritos: gpd.GeoDataFrame, region: str, provincia: str, nombres: list[str]):
    """Punto interior (siempre dentro del polígono) de uno o varios distritos de GADM."""
    sel = distritos[
        (distritos.NAME_1.map(normalizar) == normalizar(region))
        & (distritos.NAME_2.map(normalizar) == normalizar(provincia))
        & (distritos.NAME_3.map(normalizar).isin([normalizar(n) for n in nombres]))
    ]
    if len(sel) != len(nombres):
        raise ValueError(f"No se encontraron en GADM: {region}/{provincia}/{nombres}")
    p = gpd.GeoSeries([sel.to_crs(32718).union_all()], crs=32718).representative_point().to_crs(4326).iloc[0]
    return round(p.x, 5), round(p.y, 5)


def limpiar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    distritos = gpd.read_file(GADM3)
    notas = pd.Series([[] for _ in range(len(df))], index=df.index)

    def corregir(mascara, lon, lat, nota):
        df.loc[mascara, "LON"] = lon
        df.loc[mascara, "LAT"] = lat
        for i in df.index[mascara]:
            notas[i].append(nota)

    # Regla 1: caracteres que no son número en la latitud (p. ej. "?-14.8818").
    texto_lat = df["LATITUD"].astype(str).str.strip()
    limpio_lat = texto_lat.str.replace(r"[^0-9.\-]", "", regex=True)
    df["LON"] = pd.to_numeric(df["LONGITUD"], errors="coerce")
    df["LAT"] = pd.to_numeric(limpio_lat, errors="coerce")
    for i in df.index[texto_lat != limpio_lat]:
        notas[i].append(f"regla 1: se quitó un carácter no numérico de la latitud ('{texto_lat[i]}')")

    # Regla 2: latitud positiva. Todo el Perú está al sur del ecuador.
    positivas = df["LAT"] > 0
    df.loc[positivas, "LAT"] *= -1
    for i in df.index[positivas]:
        notas[i].append("regla 2: latitud positiva, se cambió el signo")

    region, prov, dist = df["REGIÓN"].map(normalizar), df["PROVINCIA"].map(normalizar), df["DISTRITO(S)"].map(normalizar)
    caso = df["NOMBRE DEL CASO"].map(normalizar)

    # Regla 3: Coporaque (Espinar, Cusco) tenía la coordenada del Coporaque de Caylloma (Arequipa).
    m = (region == "CUSCO") & (prov == "ESPINAR") & (dist == "COPORAQUE")
    corregir(m, *punto_de_distritos(distritos, "Cusco", "Espinar", ["Coporaque"]),
             "regla 3: tenía la coordenada de Coporaque (Caylloma, Arequipa); punto interior del distrito correcto")

    # Regla 4: Asillo (Azángaro, Puno) tenía una coordenada en Áncash.
    m = (region == "PUNO") & (prov == "AZANGARO") & (dist == "ASILLO")
    corregir(m, *punto_de_distritos(distritos, "Puno", "Azángaro", ["Asillo"]),
             "regla 4: la coordenada caía en Áncash; punto interior del distrito de Asillo")

    # Regla 5: Atalaya "TODOS" (Ucayali) caía en Río Tambo (Junín). Se usa la capital provincial,
    # como en los demás casos de alcance provincial del CSV.
    m = (region == "UCAYALI") & (prov == "ATALAYA") & (dist == "TODOS")
    corregir(m, *ATALAYA_CIUDAD,
             "regla 5: la coordenada caía en Junín; se usa la ciudad de Atalaya, capital provincial")

    # Regla 6: Aymaraes (Apurímac) caía en la provincia de Abancay. El caso trata de los
    # distritos de Tapairihua y Pocohuanca.
    m = (region == "APURIMAC") & (prov == "AYMARAES")
    corregir(m, *punto_de_distritos(distritos, "Apurímac", "Aymaraes", ["Tapairihua", "Pocohuanca"]),
             "regla 6: la coordenada caía en Abancay; punto interior de Tapairihua + Pocohuanca")

    # Regla 7: filas sin provincia cuyo caso tiene otras filas con coordenada específica.
    sin_prov = prov == ""
    for nombre_caso in df.loc[sin_prov, "NOMBRE DEL CASO"].unique():
        hermanas = df[(df["NOMBRE DEL CASO"] == nombre_caso) & ~sin_prov]
        coords = hermanas[["LON", "LAT"]].drop_duplicates()
        if len(coords) == 1:  # una sola ubicación en el resto del caso -> se usa esa
            lon, lat = coords.iloc[0]
            lugar = f"{hermanas['PROVINCIA'].iloc[0]} / {hermanas['DISTRITO(S)'].iloc[0]}"
            corregir(sin_prov & (df["NOMBRE DEL CASO"] == nombre_caso), lon, lat,
                     f"regla 7: sin provincia y con coordenada genérica; se usa la del mismo caso ({lugar})")

    df["CORRECCION"] = notas.map(" | ".join)
    return df


def validar(df: pd.DataFrame) -> pd.DataFrame:
    """Devuelve las filas que siguen fuera del Perú o fuera de su región."""
    gdf = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.LON, df.LAT), crs=4326)
    deps = gpd.read_file(GADM1)[["NAME_1", "geometry"]]
    cruce = gpd.sjoin(gdf, deps, how="left", predicate="within")
    cruce = cruce[~cruce.index.duplicated()]
    problema = cruce["LAT"].isna() | cruce["NAME_1"].isna() | (cruce["REGIÓN"].map(normalizar) != cruce["NAME_1"].map(normalizar))
    return cruce[problema]


def cargar_limpio() -> pd.DataFrame:
    df = pd.read_csv(CSV_ORIGINAL, sep=";", encoding="latin-1", dtype=str, keep_default_na=False)
    return limpiar(df)


def main() -> None:
    df = cargar_limpio()
    df.to_csv(CSV_LIMPIO, index=False, encoding="utf-8")

    cambiadas = df[df.CORRECCION != ""]
    print(f"Filas: {len(df)} | corregidas: {len(cambiadas)} | sin cambios: {len(df) - len(cambiadas)}")
    resumen = cambiadas.groupby(["REGIÓN", "PROVINCIA", "DISTRITO(S)", "LONGITUD", "LATITUD", "LON", "LAT"]).agg(
        filas=("ID", "size"), ids=("ID", lambda s: ",".join(s)))
    print(resumen.to_string())

    problemas = validar(df)
    print(f"\nFuera del Perú o de su región después de limpiar: {len(problemas)}")
    if len(problemas):
        print(problemas[["ID", "REGIÓN", "PROVINCIA", "LON", "LAT", "NAME_1"]].to_string())
    print(f"Guardado en {CSV_LIMPIO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
