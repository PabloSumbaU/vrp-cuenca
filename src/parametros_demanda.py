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
# Demanda no domiciliaria -- versión con fuentes (por defecto desde noviembre 2026)
# ---------------------------------------------------------------------------
# Detalle y cálculo de cada valor: docs/18_demanda_esquinas.md, sección 3.
#
# 1) Grandes generadores: NO entran en la demanda. La EMAC los atiende con un
#    servicio aparte (contenedores en sus predios, recolección diaria), así que sus
#    camiones no los recogen en las rutas domiciliarias. Indicación del ingeniero
#    (noviembre 2026): se excluyen mercados, universidades, colegios, hospitales y
#    similares. Se descargan igual de OSM, para mostrarlos en el mapa y contarlos.
GRANDES_GENERADORES_EXCLUIDOS = {
    'mercado', 'universidad', 'escuela', 'hospital', 'centro_comercial', 'supermercado',
}

# 2) Tasas por establecimiento (kg/día) de los que SÍ entran.
#    Fuente principal: Municipalidad Provincial de Puno (2013), Estudio de
#    caracterización física de residuos sólidos en el distrito de Puno, cuadros 14
#    y 17 (muestreo del 3 al 28 de junio de 2013; publicado en SINIA, MINAM Perú).
#    Se eligió porque es una ciudad andina con una generación domiciliaria parecida
#    a la de Cuenca (0.53 frente a 0.576 kg/hab/día), con muestras por tipo y por
#    tamaño de local. El valor es el promedio ponderado por número de locales:
#      restaurante = 4,660.49 kg/día / 686 restaurantes            = 6.79
#      hotel       = 1,716.65 kg/día / 296 hospedajes              = 5.80
#      bar         = bar, karaoke, video pub (1 muestra)           = 5.32
#      panaderia   = (309.12 + 246.00) kg/día / (48 + 15) locales  = 8.81
#      comercio    = bodegas, cabinas, locutorios y peluquerías:
#                    (268.48 + 195.03 + 190.00 + 67.85) / 1,795    = 0.40
#    Contraste (docs/18): Segunda Jerusalén, Perú, 2019 (restaurantes 8.87,
#    bodegas 1.35); Riobamba, Ecuador, 2025 (restaurantes turísticos 18.48, todo el
#    residuo). Las tasas heredadas (8.50, 5.69, 4.06, 1.00) caen en esos rangos.
TASAS_NO_DOMICILIARIAS = {
    'restaurante': 6.79,
    'hotel': 5.80,
    'bar': 5.32,
    'panaderia': 8.81,
    'comercio': 0.40,
}

# Datos de Puno 2013 de los que sale cada tasa: generación total del tipo en el
# distrito (kg/día) y número de locales (cuadros 14 y 17). La tasa es kg / locales,
# redondeada a 2 decimales (tests/test_esquinas.py lo verifica). El bar tiene una
# sola muestra: su tasa es la de ese local.
PUNO_2013 = {
    'restaurante': {'kg_dia': 4660.49, 'locales': 686, 'muestras': 24},
    'hotel': {'kg_dia': 1716.65, 'locales': 296, 'muestras': 11},
    'bar': {'kg_dia': 5.32, 'locales': 1, 'muestras': 1},
    'panaderia': {'kg_dia': 309.12 + 246.00, 'locales': 48 + 15, 'muestras': None},
    'comercio': {'kg_dia': 268.48 + 195.03 + 190.00 + 67.85, 'locales': 1795, 'muestras': None},
}

# Valores de contraste por tipo (kg/día por establecimiento), para el informe y la
# presentación. 'rango' es el mínimo y máximo por tamaño de local en Puno 2013.
REFERENCIAS_TASAS = {
    'restaurante': {'rango_puno': (4.15, 24.80), 'Segunda Jerusalén 2019': 8.87,
                    'Riobamba 2025 (turísticos)': 18.48, 'heredada': 8.50},
    'hotel': {'rango_puno': (2.68, 17.65), 'heredada': 5.69},
    'bar': {'rango_puno': (5.32, 5.32), 'heredada': 4.06},
    'panaderia': {'rango_puno': (6.44, 16.40), 'heredada': 1.00},
    'comercio': {'rango_puno': (0.32, 0.76), 'Segunda Jerusalén 2019': 1.35,
                 'heredada': 1.00},
}

# Referencia de arriba hacia abajo (no se usa en el cálculo, solo para contrastar):
# EMASEO Quito (2012), Estudio de caracterización de residuos sólidos urbanos
# domésticos y asimilables a domésticos en el DMQ: generación comercial de
# 0.138 kg/hab/día frente a 0.525 domiciliaria.
GPC_COMERCIAL_QUITO_KG = 0.138
GPC_DOMICILIARIA_QUITO_KG = 0.525

# ---------------------------------------------------------------------------
# Demanda no domiciliaria -- versión heredada (main.py --no-domiciliaria heredada)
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

# Etiquetas de OSM a descargar. hospital, clinic y kindergarten se agregaron en
# noviembre de 2026 para identificar grandes generadores excluidos, y pharmacy
# porque en OSM las farmacias son amenity (no shop): cuentan como comercio. El modo
# heredado no las clasifica (cuentan como descartadas), así que su demanda no cambia.
TAGS_POI = {
    'amenity': ['restaurant', 'cafe', 'fast_food', 'bar', 'pub', 'marketplace',
                'school', 'college', 'university', 'kindergarten', 'hospital', 'clinic',
                'pharmacy'],
    'shop': True,
    'tourism': ['hotel', 'hostel', 'guest_house'],
}
