"""
src/parametros_demanda.py
==========================
Datos de entrada del modelo de demanda (src/demanda.py), con su fuente.

Todos los valores están aquí, y no dispersos en el código, para que se puedan
revisar, citar y reemplazar si aparece un dato mejor. Metodología y cálculo:
docs/02_demanda.md.
"""

# ---------------------------------------------------------------------------
# Población
# ---------------------------------------------------------------------------
# Censo de Población y Vivienda 2022 (INEC): cantón Cuenca.
POBLACION_CANTON_2022 = 596_101

# Proporción de la población del cantón que vive en las 15 parroquias urbanas
# (INEC, Censo 2022, según "Cuenca Cómo Vamos 2025 - Eje 1 Demografía",
# Universidad del Azuay).
PROPORCION_URBANA = 0.6064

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
# Generación per cápita urbana: 0.566 kg/hab/día (2023). EMAC EP, página del
# servicio de recolección:
# https://emac.gob.ec/servicio-de-recoleccion-de-desechos-y-residuos-solidos/
GPC_URBANA_KG = 0.566
