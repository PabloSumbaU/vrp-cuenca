"""Imagen PNG de las rutas de una zona y un día, a partir de su reporte HTML.

Uso (en la carpeta del repositorio):
    python -X utf8 informes/fig_rutas.py resultados/final/reporte_rutas_zona4_otro_seed1.html --zona 4
Genera fig_rutas_zona.png. No necesita el grafo: lee los datos que el reporte ya trae.
"""
import argparse
import json
import math
import re

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from shapely.geometry import shape


def decodificar(enteros):
    """Inverso de reporte_rutas._codificar: diferencias de enteros (1e-5 grados)."""
    xs, ys, x, y = [], [], 0, 0
    for i in range(0, len(enteros), 2):
        x += enteros[i]
        y += enteros[i + 1]
        xs.append(x / 1e5)
        ys.append(y / 1e5)
    return xs, ys


def dibujar_poligono(ax, geom, **kw):
    polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    for p in polys:
        x, y = p.exterior.xy
        ax.fill(x, y, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("reporte", help="reporte_rutas_zona..._seed....html")
    ap.add_argument("--zona", type=int, default=None, help="Número de zona (para dibujar su polígono)")
    ap.add_argument("--zonas", default="data/zonas_emac.geojson")
    ap.add_argument("--salida", default="fig_rutas_zona.png")
    a = ap.parse_args()

    html = open(a.reporte, encoding="utf-8").read()
    m = re.search(r"const D = (\{.*?\});\s*\n", html, re.S)
    if not m:
        raise SystemExit("No se encontraron los datos de rutas en el HTML (¿es un reporte de rutas?)")
    D = json.loads(m.group(1))

    fig, ax = plt.subplots(figsize=(10, 7.5), dpi=200)
    xs_all, ys_all = [], []

    # Límite urbano (parroquias) y zona
    for f in (D.get("limite") or {}).get("features", []):
        g = shape(f["geometry"])
        dibujar_poligono(ax, g, facecolor="#F5F7F8", edgecolor="#9AA5AD", linewidth=0.5)
    if a.zona is not None:
        zonas = json.load(open(a.zonas, encoding="utf-8"))
        for f in zonas["features"]:
            if f["properties"]["zona"] == a.zona:
                g = shape(f["geometry"])
                dibujar_poligono(ax, g, facecolor="#9DB4DC", alpha=0.25, edgecolor="#2F5DA8",
                                 linewidth=1.5)
                x0, y0, x1, y1 = g.bounds
                xs_all += [x0, x1]
                ys_all += [y0, y1]

    # Rutas: recolección continua; traslados (garaje, relleno) en línea fina discontinua
    leyenda = []
    for c in D["camiones"]:
        col = c["color"]
        for tipo, _nv, enteros in c["lineas"]:
            x, y = decodificar(enteros)
            if tipo == 1:
                ax.plot(x, y, color=col, lw=1.7, solid_capstyle="round", zorder=3)
            else:
                ax.plot(x, y, color=col, lw=0.9, ls=(0, (4, 3)), alpha=0.8, zorder=2)
        px = [p[0] for p in c["paradas"]]
        py = [p[1] for p in c["paradas"]]
        ax.scatter(px, py, s=5, color=col, zorder=4, linewidths=0)
        xs_all += px
        ys_all += py
        viajes = len(c["viajes"])
        leyenda.append(Line2D([0], [0], color=col, lw=2.5, label=(
            f"Ruta {c['id']}: {c['clientes']} paradas, {c['kg'] / 1000:.1f} t, "
            f"{c['km']['total']:.0f} km, {c['horas']:.1f} h"
            + (f", {viajes} viajes" if viajes > 1 else ""))))

    # Garaje y relleno
    gx, gy = D["garaje"]
    rx, ry = D["relleno"]
    xs_all.append(gx)
    ys_all.append(gy)
    pad = 0.006
    x0, x1 = min(xs_all) - pad, max(xs_all) + pad
    y0, y1 = min(ys_all) - pad, max(ys_all) + pad
    ax.scatter([gx], [gy], marker="s", s=70, color="#1C2B36", zorder=5)
    ax.annotate("Garaje", (gx, gy), xytext=(6, 6), textcoords="offset points", fontsize=9,
                fontweight="bold")
    if x0 <= rx <= x1 and y0 <= ry <= y1:
        ax.scatter([rx], [ry], marker="^", s=90, color="#C08A22", zorder=5)
        ax.annotate("Relleno de Pichacay", (rx, ry), xytext=(6, 6), textcoords="offset points",
                    fontsize=9, fontweight="bold")
    else:
        # flecha en el borde, en la dirección del relleno
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        dx, dy = rx - cx, ry - cy
        t = min((x1 - cx) / dx if dx > 0 else (x0 - cx) / dx if dx < 0 else math.inf,
                (y1 - cy) / dy if dy > 0 else (y0 - cy) / dy if dy < 0 else math.inf) * 0.93
        bx, by = cx + dx * t, cy + dy * t
        n = math.hypot(dx, dy)
        ux, uy = dx / n * (x1 - x0) * 0.06, dy / n * (x1 - x0) * 0.06
        ax.annotate("", xy=(bx, by), xytext=(bx - ux, by - uy),
                    arrowprops=dict(arrowstyle="-|>", color="#C08A22", lw=2.5))
        km = math.hypot(dx * 111.32 * math.cos(math.radians(cy)), dy * 110.57)
        ax.text(bx - ux * 1.15, by - uy * 1.15, f"hacia el relleno de\nPichacay ({km:.0f} km en línea recta)",
                fontsize=8.5, color="#7E5A14", ha="right" if dx > 0 else "left", va="center",
                fontweight="bold")

    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect(1 / math.cos(math.radians((y0 + y1) / 2)))
    ax.set_axis_off()

    # Escala de 1 km
    km_lon = 1 / (111.32 * math.cos(math.radians(y0)))
    sx, sy = x0 + (x1 - x0) * 0.03, y0 + (y1 - y0) * 0.03
    ax.plot([sx, sx + km_lon], [sy, sy], color="#1C2B36", lw=3)
    ax.text(sx + km_lon / 2, sy + (y1 - y0) * 0.012, "1 km", ha="center", fontsize=8)

    leyenda += [Line2D([0], [0], color="#5B6B76", lw=1.7, label="Recolección (3.8 km/h)"),
                Line2D([0], [0], color="#5B6B76", lw=0.9, ls=(0, (4, 3)),
                       label="Traslados: garaje, relleno (13.9–20.4 km/h)")]
    ax.legend(handles=leyenda, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2,
              fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(a.salida, bbox_inches="tight")
    print(f"Guardado {a.salida}")


if __name__ == "__main__":
    main()
