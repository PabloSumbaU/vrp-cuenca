"""
src/parametros_demanda.py
==========================
Datos de entrada del modelo de demanda por población (src/demanda.py), con su fuente.

Todos los valores están aquí, y no dispersos en el código, para que se puedan
revisar, citar en el informe y reemplazar si aparece un dato mejor. Detalle de la
metodología y de cada decisión: docs/13_demanda_poblacion.md.
"""

# ---------------------------------------------------------------------------
# Población
# ---------------------------------------------------------------------------
# Censo de Población y Vivienda 2022 (INEC): cantón Cuenca.
POBLACION_CANTON_2022 = 596_101

# Proporción de la población del cantón que vive en las 15 parroquias urbanas
# (INEC, Censo 2022, según "Cuenca Cómo Vamos 2025 - Eje 1 Demografía",
# Universidad del Azuay). La proporción rural es 0.3935.
PROPORCION_URBANA = 0.6064
PROPORCION_RURAL = 0.3935

# Densidad poblacional por parroquia urbana (hab/ha), Dirección de Planificación
# Territorial del GAD Municipal de Cuenca, 2024 (misma fuente que arriba).
# Se usa SOLO para repartir la población urbana del censo entre parroquias
# (proporcional a densidad x área), no como población absoluta.
DENSIDAD_HAB_HA_2024 = {
    'CANARIBAMBA': 105,
    'EL VECINO': 89,
    'GIL RAMIREZ DAVALOS': 88,
    'TOTORACOCHA': 87,
    'SAN BLAS': 72,
    'YANUNCAY': 67,
    'BELLAVISTA': 66,
    'EL SAGRARIO': 63,
    'SUCRE': 61,
    'EL BATAN': 57,
    'SAN SEBASTIAN': 55,
    'MONAY': 46,
    'HUAYNA CAPAC': 42,
    'HERMANO MIGUEL': 33,
    'MACHANGARA': 24,
}

# ---------------------------------------------------------------------------
# Generación de residuos
# ---------------------------------------------------------------------------
# Generación per cápita domiciliaria: 0.576 kg/hab/día, promedio 2019-2022.
# EMAC EP, Plan Estratégico 2024-2053.
GPC_URBANA_KG = 0.576

# Generación per cápita domiciliaria rural: 0.403 kg/hab/día (muestreo 2018).
# Fiallo, R. (2020), trabajo de titulación, Universidad del Azuay. Se usa solo
# para descontar la parte rural del total recolectado por la EMAC.
GPC_RURAL_KG = 0.403

# Total recolectado por la EMAC: promedio de 475 t/día en todo el cantón.
# EMAC EP, página del servicio de recolección (consultada en octubre de 2026).
RECOLECCION_EMAC_T_DIA = 475.0

# ---------------------------------------------------------------------------
# Demanda no domiciliaria
# ---------------------------------------------------------------------------
# Tasa por tipo de establecimiento, heredada del proyecto anterior
# (PESOS_RESIDUO en pipeline_demanda.py). Sus magnitudes son coherentes con kg/día
# por establecimiento, pero su fuente no está documentada en el código heredado;
# por eso se documentan como supuesto. En el modo 'tasas' (por defecto) se usan
# como kg/día por establecimiento; en el modo 'residual', como pesos relativos para
# repartir el total no domiciliario estimado con datos de la EMAC (ver docs/13).
PESOS_NO_DOMICILIARIOS = {
    'mercado_grande': 7208.96,
    'mercado_pequeno': 1149.25,
    'universidad': 111.19,
    'escuela': 37.09,
    'restaurante': 8.50,
    'hotel': 5.69,
    'bar': 4.06,
    'comercio': 1.00,
}

# Grandes generadores: la EMAC los atiende con un servicio aparte, de lunes a
# domingo, con contenedores en sus predios (mercados, centros comerciales,
# industrias, centros educativos; >= 1 t/mes). Página del servicio de recolección
# de la EMAC EP. Su basura NO se acumula entre días de recolección.
GRANDES_GENERADORES = {'mercado_grande', 'mercado_pequeno', 'universidad', 'escuela'}

# Un mercado se clasifica como grande si su polígono en OSM tiene al menos esta
# área (m2). Los mercados representados solo como punto se consideran pequeños.
AREA_MERCADO_GRANDE_M2 = 2000.0

# Etiquetas de OSM a descargar.
TAGS_POI = {
    'amenity': ['restaurant', 'cafe', 'fast_food', 'bar', 'pub', 'marketplace',
                'school', 'college', 'university'],
    'shop': True,
    'tourism': ['hotel', 'hostel', 'guest_house'],
}
