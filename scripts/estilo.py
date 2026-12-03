"""Paleta común de todos los mapas: verdes y azules sobrios (poco saturados).

Validada con un validador de paletas (separación para daltonismo y contraste):
  - Puntos PIP / ACTIVIDAD: ΔE 19 en visión normal y 19 en protanopia; ambos >= 3:1 sobre blanco.
  - Las rampas secuenciales van de claro a oscuro (luminosidad monótona) y pasan
    de verde azulado a azul pizarra a propósito.
  - En el mapa divergente, la pérdida de población usa un arcilla apagado: hace falta un
    color opuesto al azul para que "baja" no se confunda con "sube".
"""

# Texto y fondos
TINTA = "#1f2a2e"
TINTA_SUAVE = "#5a6569"
SIN_DATOS = "#dcdbd7"          # gris neutro (cero compromisos)

# Tipo de compromiso (mapa de puntos)
TIPOS = {"PIP": "#2b6290", "ACTIVIDAD": "#4f9a78"}

# Grupos de puntos (MarkerCluster): pequeño, mediano, grande
GRUPOS = ["#8fc1b5", "#4f979b", "#24506e"]

# Mapa de calor: de verde agua claro a azul pizarra
CALOR = {0.15: "#7fc0b2", 0.4: "#3f8f94", 0.7: "#2c6c83", 1.0: "#16384f"}

# Compromisos por departamento: 5 clases, verde azulado -> azul pizarra
SECUENCIAL = ["#b5d9cf", "#82bdb4", "#4f979b", "#2c6c83", "#1b4660"]

# Grilla de población: 7 clases de verde salvia a verde bosque
VERDES = ["#eef4e9", "#d2e6cb", "#a9d0a8", "#77b38d", "#4a9171", "#2c6e58", "#17493c"]

# Cambio de población: arcilla apagado (pierde) – gris (estable) – azul (gana)
DIVERGENTE = ["#9c5b4a", "#c48a74", "#e5c3b3", "#eeede8", "#c3dde3", "#86bccb", "#4b8fa9", "#1f5a7a"]

# Frío (días de helada): azules de claro a pizarra
FRIO = ["#eef3f6", "#c9dce6", "#9cc2d3", "#6a9fbb", "#3f7a9c", "#24506e"]

# Calor (aumento de temperatura): arena -> arcilla apagado
CALIDO = ["#f3ece4", "#e5cdb8", "#d0a68a", "#b57d63", "#8f5644"]

# Cambio en heladas: menos heladas (arcilla) – sin cambio (gris) – más heladas (azul)
HELADAS_CAMBIO = ["#9c5b4a", "#c48a74", "#e5c3b3", "#eeede8", "#9cc2d3", "#3f7a9c"]

# Interfaz del tablero
ACENTO = "#2c6c83"
FONDO = "#f3f5f4"
BORDE = "#dde3e1"
