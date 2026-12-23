"""
src/vista.py
=============
Las dos vistas de las páginas (Hito 15): Usuario, la que se abre por defecto, pensada
para el personal de la EMAC, y Experto, que muestra todo (fórmulas, parámetros y
algoritmo). No se quita nada: lo técnico lleva la clase solo-experto y la vista
Usuario lo oculta.

La vista elegida se recuerda en el navegador y vale para la portada y para las páginas
de rutas. También se puede fijar con ?vista=experto en la dirección.
"""

CSS = '''
body:not(.experto) .solo-experto { display:none !important; }
body.experto .solo-usuario { display:none !important; }
.vista { display:flex; align-items:center; gap:0; font-size:13px; color:var(--tenue); white-space:nowrap; }
.vista span { margin-right:8px; }
.vista button { font:600 13px "Public Sans",sans-serif; padding:5px 12px; border:1px solid var(--linea); background:var(--blanco); color:var(--tenue); cursor:pointer; }
.vista button:first-of-type { border-radius:4px 0 0 4px; } .vista button:last-of-type { border-radius:0 4px 4px 0; border-left:0; }
.vista button[aria-pressed="true"] { background:var(--tinta); border-color:var(--tinta); color:#fff; }
'''

BOTONES = ('<div class="vista" role="group" aria-label="Vista"><span>Vista</span>'
           '<button type="button" data-vista="usuario" aria-pressed="true">Usuario</button>'
           '<button type="button" data-vista="experto" aria-pressed="false">Experto</button></div>')

# Va antes de los demás guiones. ponerVista(v, recordar) cambia la vista y avisa con el
# evento 'vista', para que cada página salga de una pestaña que ya no se ve.
GUION = '''<script>
function ponerVista(v, recordar) {
  document.body.classList.toggle('experto', v === 'experto');
  document.querySelectorAll('.vista button').forEach(b => b.setAttribute('aria-pressed', b.dataset.vista === v));
  if (recordar) { try { localStorage.setItem('vrp-vista', v); } catch (e) { /* sin almacenamiento */ } }
  document.dispatchEvent(new CustomEvent('vista', { detail: v }));
}
const esExperto = () => document.body.classList.contains('experto');
(function () {
  let v = new URLSearchParams(location.search).get('vista');
  if (!v) { try { v = localStorage.getItem('vrp-vista'); } catch (e) { /* sin almacenamiento */ } }
  ponerVista(v === 'experto' ? 'experto' : 'usuario', false);
  document.querySelectorAll('.vista button').forEach(b => b.addEventListener('click', () => ponerVista(b.dataset.vista, true)));
})();
</script>
'''
