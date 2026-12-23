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
.vista { display:flex; align-items:center; gap:0; font-size:13px; color:#63706B; white-space:nowrap; }
.vista span { margin-right:8px; }
.vista button { font:600 13px Inter,sans-serif; padding:5px 12px; border:1px solid #DCE2DA; background:transparent; color:#63706B; cursor:pointer; }
.vista button:first-of-type { border-radius:6px 0 0 6px; } .vista button:last-of-type { border-radius:0 6px 6px 0; border-left:0; }
.vista button[aria-pressed="true"] { background:#4C7061; border-color:#4C7061; color:#fff; }
h1, h2, h3, h4, .num, .grande, .mini b, .reloj, .cifras dd, .embudo dd { font-family:"Plus Jakarta Sans",Inter,system-ui,sans-serif; word-spacing:.07em; }
.grande small { font-family:Inter,system-ui,sans-serif; word-spacing:normal; }
code, pre { font-family:"JetBrains Mono",ui-monospace,Consolas,monospace; }
code { font-size:.86em; background:#EEF1EC; color:#3E4C46; border:1px solid #E2E6E0; border-radius:6px; padding:1px 6px; }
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
