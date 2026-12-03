# mapas-Destre

Mapas del Perú hechos con Python y datos abiertos. Muestran dónde están los
**compromisos abiertos en espacios de diálogo** (junio de 2026) y cómo cambió la
**población de Apurímac** entre 2000 y 2020.

**Tablero en línea:** https://yasmeendestre.github.io/mapas-Destre/

---

## Qué hay en este repositorio

```
index.html                   tablero: los cinco mapas interactivos en una página
mapas/
  mapa1_puntos.html          mapa 1: un punto por compromiso (interactivo)
  mapa2_coropleta.png        mapa 2: compromisos por departamento (imagen, 200 ppp)
  mapa3_raster.png           mapa 3: cambio de población por distrito de Apurímac (imagen, 200 ppp)
  indicadores.csv            tabla de población, cambio y densidad de los 80 distritos de Apurímac
  mapa4_cultivos.png         mapa 4: chacras (tierra de cultivo) de Apurímac (imagen, 200 ppp)
  cultivos.csv               cobertura del suelo por distrito de Apurímac (% cultivo, pastizal, bosque…)
  mapa5_temperatura.png      mapa 5: heladas y calor en Apurímac, 1981–2016 (imagen, 200 ppp)
  temperatura.csv            heladas, temperatura y sus tendencias por distrito de Apurímac
scripts/
  descargar_datos.py         baja los datos a datos/
  limpiar_coordenadas.py     corrige las coordenadas del CSV de compromisos
  mapa1_puntos.py            genera el mapa 1
  mapa2_coropleta.py         genera el mapa 2
  mapa3_raster.py            recorta WorldPop a Apurímac, calcula indicadores y genera el mapa 3
  mapa4_cultivos.py          calcula la tierra de cultivo por distrito y genera el mapa 4
  mapa5_temperatura.py       calcula heladas y tendencias de temperatura y genera el mapa 5
  tablero.py                 genera index.html
  estilo.py                  paleta común de colores (verdes y azules sobrios)
requirements.txt             librerías de Python con versión exacta
```

La carpeta `datos/` no se sube al repositorio: se descarga con el script.

### El tablero (`index.html`)

Una sola página con un título, cuatro cifras clave y cinco mapas interactivos,
uno debajo del otro. Todos tienen zoom y fondo de OpenStreetMap.

- **Cifras clave:**
  - 506 compromisos abiertos, en 27 mesas de diálogo;
  - 16 departamentos con compromisos;
  - 141 compromisos en Apurímac (el 28 % del total);
  - +11.7 % de población en Apurímac entre 2000 y 2020.
- **1. Compromisos:** un punto por compromiso. Los puntos se agrupan y se
  separan al acercarse. Al hacer clic en uno se ve el caso, la región y el
  tipo (PIP o ACTIVIDAD).
- **2. Dónde se concentran:** mapa de calor de los mismos puntos.
- **3. Compromisos por departamento:** coropleta. Al pasar el cursor muestra
  el dato de cada departamento.
- **4. Apurímac:** dos capas que se prenden y se apagan.
  - *Grilla de población 2020* de WorldPop, con píxeles de 1 km.
  - *Cambio 2000–2020 por distrito.* Al pasar el cursor muestra la población
    de 2000 y de 2020, el cambio y la densidad.
- **5. Apurímac, frío, calor y chacras:** cuatro capas que se prenden y se apagan.
  - *Heladas:* días al año con temperatura mínima bajo 0 °C.
  - *Menos heladas:* cambio en días de helada por década.
  - *Calor:* aumento de la temperatura máxima por década.
  - *Chacras:* tierra de cultivo, en una grilla de 300 m.

  Al pasar el cursor sobre un distrito se ven todas sus cifras, incluido el
  cambio de población. Cada leyenda aparece solo con su capa.
- **Al pie:** las fuentes.

Cada mapa va dentro de un `<iframe srcdoc>`, así que todo cabe en un solo
archivo de 2.3 MB.

### Los mapas

| Mapa | Qué muestra | Cómo se hizo |
|---|---|---|
| **1. Puntos** (`mapas/mapa1_puntos.html`) | Los 506 compromisos sobre OpenStreetMap, en azul pizarra (PIP) y verde (ACTIVIDAD) | folium, con los puntos agrupados (MarkerCluster) y un popup en cada uno |
| **2. Coropleta** (`mapas/mapa2_coropleta.png`) | Número de compromisos por departamento, en 5 clases: 1–5, 6–15, 16–30, 31–60 y 61 o más. En gris, los departamentos sin compromisos abiertos | Cruce espacial (`geopandas.sjoin`) entre los puntos y GADM nivel 1, comprobado contra la columna `REGIÓN` del CSV. Imagen hecha con matplotlib a 200 ppp |
| **3. Raster de Apurímac** (`mapas/mapa3_raster.png`) | Cambio de población 2000–2020 en los 80 distritos. Arcilla si pierden población, gris si se mantienen estables, azul si ganan | Recorte de WorldPop con `rasterio.mask`; suma por distrito con `rasterstats`, repartiendo según el área los píxeles que quedan entre dos distritos |
| **4. Chacras de Apurímac** (`mapas/mapa4_cultivos.png`) | Dónde está la tierra de cultivo (grilla de 300 m) y qué porcentaje de cada distrito es cultivo | Cobertura del suelo ESA WorldCover 2021 (10 m, clase 40 «cultivo»), contada por distrito con `rasterio.mask` |
| **5. Frío y calor en Apurímac** (`mapas/mapa5_temperatura.png`) | Tres paneles: días de helada al año (1981–2016), cambio en heladas por década y aumento de la temperatura máxima por década | PISCOt v1.1 del SENAMHI (grilla de 0.1°). Cada píxel se reparte entre los distritos según el área; tendencias con regresión lineal de la serie anual de cada distrito, con su valor p en `temperatura.csv` |

`mapas/indicadores.csv` tiene estas columnas para cada distrito: `pob_2000`,
`pob_2020`, `cambio_pct`, `area_km2`, `densidad_2000` y `densidad_2020`. El
área se calcula en una proyección de igual área (EPSG:6933).

---

## Fuentes

Todos los archivos se descargaron el **3 de diciembre de 2026** con
`scripts/descargar_datos.py`.

| Dato | Fuente | Dirección de descarga |
|---|---|---|
| Compromisos abiertos en espacios de diálogo (junio de 2026) | Plataforma Nacional de Datos Abiertos del Perú | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| Límites de departamentos (nivel 1) | GADM 4.1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| Límites de distritos (nivel 3) | GADM 4.1 | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| Población 2000, 1 km | WorldPop, Global 2000–2020, sin restringir | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| Población 2020, 1 km | WorldPop, Global 2000–2020, sin restringir | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |
| Cobertura del suelo 2021, 10 m (bloque S15W075) | ESA WorldCover v200 | https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_S15W075_Map.tif |
| Temperatura máxima mensual 1981–2016 (74–72°W, 15–13°S) | SENAMHI, PISCOt v1.1, vía IRI Data Library | https://iridl.ldeo.columbia.edu/SOURCES/.SENAMHI/.HSR/.PISCO/.Temp/.v1p1/.tmax/.stable/.monthly/.tmax/X/-74/-72/RANGEEDGES/Y/-15/-13/RANGEEDGES/data.nc |
| Temperatura mínima diaria 1981–2016 (74–72°W, 15–13°S) | SENAMHI, PISCOt v1.1, vía IRI Data Library | https://iridl.ldeo.columbia.edu/SOURCES/.SENAMHI/.HSR/.PISCO/.Temp/.v1p1/.tmin/.stable/.daily/.tmin/X/-74/-72/RANGEEDGES/Y/-15/-13/RANGEEDGES/data.nc |
| Mapa de fondo | © colaboradores de OpenStreetMap | https://www.openstreetmap.org/copyright |

Para comparar con WorldPop se usaron estas cifras del INEI (consultadas el 3 de
diciembre de 2026):
- población estimada de Apurímac en 2020, en la [carpeta georreferencial del
  Congreso](https://www.congreso.gob.pe/Docs/DGP/GestionInformacionEstadistica/files/geo-2020/31-01-20-apurimac.pdf);
- censos de 2007 y 2017, en los [resultados definitivos del Censo
  2017](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Lib1541/resumen.pdf).

---

## Errores encontrados al verificar

### En el CSV de compromisos

**Formato.** El archivo está en Latin-1, no en UTF-8, y separa las columnas
con `;`. Si se lee sin indicarlo, las tildes y la Ó dan error. Se lee con
`pd.read_csv(ruta, sep=";", encoding="latin-1")`.

**Coordenadas.** Se revisaron las 506 filas contra los límites de GADM. Hay
**90 filas con errores**. `scripts/limpiar_coordenadas.py` las corrige en una
copia (`datos/compromisos_limpio.csv`), sin tocar el archivo original. La
copia guarda en la columna `CORRECCION` qué se cambió en cada fila.

| # | Caso | Filas | Coordenada original (lon, lat) | Error | Corrección |
|---|---|---|---|---|---|
| 1 | Puno / Melgar / Umachiri-Ayaviri-Cupi-Llalli | 29 | `-70.59`, `?-14.8818` | La latitud empieza con `?`, así que no se lee como número | Se quita el `?`. El punto cae en Ayaviri |
| 2 | Loreto / Loreto / Tigre | 13 | `-74.7817`, `3.48972` | La latitud es positiva: el punto cae en Colombia, a 393 km de la frontera | Se cambia el signo (−3.48972) |
| 3 | Cusco / Espinar / Coporaque | 1 | `-71.6461`, `-15.6272` | Es la coordenada de **otro Coporaque**, el de Caylloma (Arequipa), que tiene el mismo nombre | Punto interior del Coporaque de Espinar (−71.69094, −14.77005) |
| 4 | Puno / Azángaro / Asillo | 3 | `-77.145`, `-10.0744` | El punto cae en Aquia (Áncash), a más de 700 km | Punto interior de Asillo (−70.3591, −14.72837) |
| 5 | Ucayali / Atalaya / TODOS | 20 | `-73.65`, `-10.96` | El punto cae en Río Tambo (Junín), a 8.5 km de Atalaya | Ciudad de Atalaya, capital de la provincia (−73.7556, −10.7294) |
| 6 | Apurímac / Aymaraes | 20 | `-72.9493`, `-14.0082` | El punto cae en la provincia de Abancay | Punto interior de Tapairihua y Pocohuanca, los distritos del caso (−73.10712, −14.16351) |
| 7 | La Libertad, sin provincia (Mesa de Pataz) | 2 | `-78.47519`, `-8.1435` | Coordenada genérica de la región | La de las otras 13 filas del mismo caso: Tayabamba (−77.2961, −8.275) |
| 7 | Piura, sin provincia (La Brea-Negritos) | 2 | `-80.6571`, `-5.1819` | Coordenada de la ciudad de Piura | La de las otras 10 filas del mismo caso: La Brea (−81.3058, −4.65472) |

Después de corregir:
- las 506 filas tienen coordenadas numéricas;
- ninguna cae fuera del Perú ni fuera de su región;
- cada fila corregida cae en su distrito.

**No se corrigió:**
- **Provincia equivocada en La Brea.** Esas filas dicen `PARIÑAS` como
  provincia, pero La Brea y Pariñas son distritos de la provincia de
  **Talara**.
- **Rondas campesinas de La Libertad (2 filas).** No tienen provincia, pero es
  un caso de toda la región y su punto ya cae en La Libertad.
- **Coordenadas aproximadas en general.** Son puntos de referencia, como la
  capital del distrito o de la provincia, no la ubicación de cada obra. Los
  506 compromisos comparten solo 61 ubicaciones.

### En los límites de GADM

- **Límites anteriores a 2005 en Loreto.** GADM no tiene la provincia de
  **Datem del Marañón**, creada en 2005; muestra esa zona como Alto Amazonas.
  Las 21 filas de Andoas y Datem del Marañón están bien ubicadas según los
  límites actuales, así que no se cambiaron.
- **Faltan distritos recientes.** GADM tiene **80 distritos** en Apurímac,
  menos que la división actual. Los distritos nuevos aparecen dentro del
  distrito del que se separaron.
- **Lima dividida en tres.** GADM separa **Lima Metropolitana** y **Callao**
  del departamento de Lima, por eso tiene 26 polígonos y no 25.
- **Nombres sin espacios.** Los nombres vienen sin espacios (`LaLibertad`,
  `SanJuandeChacña`) y a veces con tildes distintas al CSV (`Ancash` /
  `ÁNCASH`). Por eso los compromisos se asignan a cada departamento según la
  ubicación del punto y no por el nombre: uniendo por nombre se habrían
  perdido 42 compromisos sin ningún aviso.

### En ESA WorldCover (tierra de cultivo)

- **Subestima las chacras andinas.** El satélite detecta 39 113 ha de cultivo
  en Apurímac, el 1.9 % del departamento, y clasifica el 80 % como pastizal.
  Las parcelas pequeñas, en ladera o en descanso (barbecho) suelen
  confundirse con pastizal. La superficie agrícola oficial (CENAGRO 2012 y el
  Mapa Nacional de Superficie Agrícola del MIDAGRI) es probablemente varias
  veces mayor; falta comprobar la cifra exacta. Sirve para ver **dónde** se
  concentran las chacras, no **cuántas hectáreas** hay.

### En PISCO (temperatura)

- **La serie termina en 2016.** Es la última versión pública de PISCOt
  (v1.1) en el IRI Data Library.
- **Grilla gruesa.** Cada píxel mide unos 11 km, más que muchos distritos,
  así que las diferencias entre distritos vecinos están suavizadas. Por eso
  la máxima sube en todos casi igual: entre +0.29 y +0.38 °C por década.
- **Lo que muestran las tendencias.** La máxima sube en los 80 distritos y en
  todos la tendencia es significativa (p < 0.05). Las heladas bajan en
  promedio 2.7 días por década, con tendencia significativa en 72 distritos,
  y ningún distrito gana heladas. Son tendencias descriptivas, no prueban
  qué las causa.

### En WorldPop

- **El total de Apurímac se parece al del INEI.** WorldPop estima 437 042
  habitantes en 2020 y el INEI 430 736: un 1.5 % de diferencia. Para 2000,
  WorldPop da 391 096 y la interpolación entre los censos de 1993 y 2007 da
  unos 393 000. (La cifra del censo de 1993, 381 997, no está comprobada en
  una fuente.)
- **El crecimiento sale algo exagerado.** WorldPop da +11.7 % entre 2000 y
  2020, frente a entre +7 % y +10 % con las cifras del INEI.
- **En distritos pequeños el cambio es poco fiable.** En los distritos de
  menos de 1 500 habitantes (Capaya, Virundo, San Juan de Chacña), unos pocos
  cientos de personas de diferencia en el modelo ya producen cambios del
  50 % o más.
- **Píxeles partidos entre dos distritos.** Si cada píxel se asignara entero
  al distrito donde está su centro, distritos pequeños como Tamburco variarían
  hasta un 15 %. Por eso se divide cada píxel en 10 × 10 partes y se reparte
  su población según el área.

---

## Cómo reproducirlo

```bash
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/descargar_datos.py
.venv/bin/python scripts/limpiar_coordenadas.py
.venv/bin/python scripts/mapa1_puntos.py
.venv/bin/python scripts/mapa2_coropleta.py
.venv/bin/python scripts/mapa3_raster.py
.venv/bin/python scripts/mapa4_cultivos.py
.venv/bin/python scripts/mapa5_temperatura.py
.venv/bin/python scripts/tablero.py
```

Se probó con Python 3.12 y las versiones de `requirements.txt` (geopandas
1.2.1, folium 1.0.0, rasterio 1.5.2, rasterstats 0.22.0, mapclassify 2.11.0 y
matplotlib 3.11.2).

## Colores

La paleta está en `scripts/estilo.py`. Usa verdes y azules sobrios, poco
saturados. Se comprobó con un validador que los dos colores de los puntos se
distinguen bien también con daltonismo y que contrastan bien sobre fondo
blanco. En el mapa de cambio de población, la pérdida va en un arcilla
apagado: hace falta un color cálido opuesto al azul para que "baja" y "sube"
no se confundan.
