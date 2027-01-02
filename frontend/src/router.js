/** Router por hash: #curso[/<módulo>], #reto/<id>, #ejemplos, #libre, #guardados, #guardado/<id>, #documentacion[/<sección>], #privacidad. */
import {desmontarArbol} from './arbol/vista.js';
import {renderBar} from './barra.js';
import {ui} from './estado.js';
import {$} from './util.js';
import {bindCurso, viewCurso} from './vistas/curso.js';
import {bindDocumentacion, irASeccion, viewDocumentacion} from './vistas/documentacion.js';
import {viewEjemplos} from './vistas/ejemplos.js';
import {analizarNb, bindNotes, viewCuaderno} from './vistas/cuaderno.js';
import {viewGuardados} from './vistas/guardados.js';
import {viewPrivacidad} from './vistas/privacidad.js';
import {bindEditor, viewLibre} from './vistas/libre.js';
import {bindReto, viewReto} from './vistas/reto.js';

const TITULOS = {curso:'Curso', reto:'Reto', ejemplos:'Ejemplos', libre:'Análisis libre', guardados:'Guardados', guardado:'Cuaderno', documentacion:'Documentación', privacidad:'Aviso de privacidad'};

/** Dibuja la vista que indica el hash actual. */
export function route() {
  const [view, param] = location.hash.slice(1).split('/');
  const next = view in TITULOS ? view : 'libre';
  // De una sección a otra solo se desplaza: redibujar perdería el filtro escrito.
  if (next === 'documentacion' && ui.view === next && irASeccion(param)) { ui.param = param; return; }
  if (next !== ui.view || (param || null) !== ui.param) { ui.renaming = false; ui.nbFile = 0; }
  ui.view = next; ui.param = param || null; ui.menu = false; ui.fsel = null;
  const html = {curso:() => viewCurso(ui.param), reto:() => viewReto(ui.param), ejemplos:viewEjemplos, libre:viewLibre, guardados:viewGuardados, guardado:() => viewCuaderno(ui.param), documentacion:viewDocumentacion, privacidad:viewPrivacidad}[ui.view]();
  desmontarArbol();
  $('#view').innerHTML = html;
  $('#view').scrollTop = 0;
  renderBar();
  if (ui.view === 'curso' || ui.view === 'reto') bindCurso(route);
  if (ui.view === 'reto') bindReto();
  if (ui.view === 'libre') bindEditor();
  if (ui.view === 'guardado') { bindNotes(); analizarNb(); }
  if (ui.view === 'documentacion') bindDocumentacion(ui.param);
  document.title = `${TITULOS[ui.view]} — GoTutor`;
}
