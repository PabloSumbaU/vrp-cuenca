"""Mapa de las 8 zonas de la EMAC recortadas al límite urbano (fig_zonas.png).

Uso (en la carpeta del repositorio):
    python -X utf8 informes/fig_zonas.py
"""
import sys
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

repo = sys.argv[1] if len(sys.argv) > 1 else "."
salida = sys.argv[2] if len(sys.argv) > 2 else "fig_zonas.png"
zonas = gpd.read_file(f"{repo}/data/zonas_emac.geojson").to_crs(32717)
limite = gpd.read_file(f"{repo}/data/limite_urbano_oficial.json").to_crs(32717)
lim = limite.union_all()
from shapely.ops import polylabel
dentro = zonas.copy()
dentro["geometry"] = zonas.intersection(lim)

colores = {1: "#2F5DA8", 2: "#5C84C6", 3: "#9DB4DC", 4: "#1C3A6E",
           5: "#C08A22", 6: "#D9AC55", 7: "#EBCF93", 8: "#7E5A14"}
claro = {3, 7}

fig, ax = plt.subplots(figsize=(10, 7.2), dpi=200)
zonas.plot(ax=ax, color=[colores[z] for z in zonas.zona], alpha=0.18, edgecolor="none")
dentro.plot(ax=ax, color=[colores[z] for z in dentro.zona], edgecolor="white", linewidth=1.2)
limite.boundary.plot(ax=ax, color="#1C2B36", linewidth=0.4, alpha=0.6)
gpd.GeoSeries([lim], crs=limite.crs).boundary.plot(ax=ax, color="#1C2B36", linewidth=1.6)

for _, f in dentro.iterrows():
    g = f.geometry
    if g.geom_type == "MultiPolygon":
        g = max(g.geoms, key=lambda x: x.area)
    p = polylabel(g, tolerance=10)
    txt = f"Zona {f.zona}\n{f.dias} {f.hora_inicio:02d}–{f.hora_fin:02d}"
    ax.text(p.x, p.y, txt, ha="center", va="center", fontsize=8.5, fontweight="bold",
            color="#1C2B36" if f.zona in claro or f.zona in (6,) else "white")

x0, y0, x1, y1 = limite.total_bounds
ax.set_xlim(x0 - 600, x1 + 600)
ax.set_ylim(y0 - 600, y1 + 600)
ax.set_axis_off()
ax.set_aspect("equal")

# barra de escala de 2 km
bx, by = x0 + 200, y0 - 300
ax.plot([bx, bx + 2000], [by, by], color="#1C2B36", lw=3)
ax.text(bx + 1000, by + 180, "2 km", ha="center", fontsize=8)
ax.annotate("N", xy=(x1 + 300, y1 + 200), xytext=(x1 + 300, y1 - 700), ha="center",
            fontsize=10, fontweight="bold", arrowprops=dict(arrowstyle="-|>", color="#1C2B36"))

leyenda = [Patch(color="#2F5DA8", label="Zonas 1–4: lunes, miércoles y viernes"),
           Patch(color="#C08A22", label="Zonas 5–8: martes, jueves y sábado"),
           Patch(facecolor="#9AA5AD", alpha=0.3, label="Parte de la zona fuera del límite urbano (no se modela)"),
           Patch(facecolor="white", edgecolor="#1C2B36", label="Límite urbano (líneas finas: parroquias; en blanco: sin zona)")]
ax.legend(handles=leyenda, loc="lower right", fontsize=8, frameon=True, framealpha=0.95)
fig.tight_layout()
fig.savefig(salida, bbox_inches="tight")
