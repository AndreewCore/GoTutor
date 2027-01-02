/** Vista de un reto: enunciado, editor, calificación y pistas. */
import * as api from '../api.js';
import {usuarioActual} from '../auth.js';
import {errorsHTML, todosLosErrores} from '../componentes.js';
import {PHASES} from '../datos/tutor.js';
import {buscarReto, guardarTrabajo, retos, trabajoDe} from '../datos/curso.js';
import {ui} from '../estado.js';
import {closeModal, openModal, toast} from '../interfaz.js';
import {codeView, gutterHTML, highlight, linesHTML} from '../resaltado.js';
import {$, esc} from '../util.js';
import {avisoProgreso, conCurso, pillFase, pillReto, texto} from './curso.js';

/** Última calificación: {uid, id, codigo, data}. `data` es la respuesta de la API. */
let ultima = null;
// Una petición a la vez: dos pistas seguidas se pisarían el pase.
let ocupado = false;

/** Qué pasó al guardar un reto aprobado, según `progreso` en la respuesta. */
const GUARDADO = {
  guardado:'Quedó guardado en tu cuenta.',
  invitado:'No se guardó, porque practicas como invitado. Inicia sesión y vuelve a comprobarlo para guardarlo.',
  no_disponible:'No se guardó: este servidor no tiene conexión con la nube.',
  eliminada:'No se guardó, porque esta cuenta se eliminó o se intentó eliminar hace menos de dos horas.',
  fallo:'No se pudo guardar en tu cuenta. Tu solución sigue aquí: vuelve a comprobarla en un momento.'
};

/** Reto abierto. */
const abierto = () => buscarReto(ui.param).reto;

/** La última calificación, si es de este reto y de esta sesión, y el código no cambió. */
const vigente = (id, codigo) => ultima && ultima.uid === usuarioActual().uid && ultima.id === id && ultima.codigo === codigo ? ultima.data : null;

/* ---------- Resultado ---------- */

/** Errores que encontró el analizador, de la primera fase que los tenga. */
function erroresHTML(data) {
  const fase = PHASES.find(p => ['error', 'fallo'].includes(data.fases[p.id].estado));
  if (!fase) return '';
  const fallo = data.fases[fase.id].estado === 'fallo';
  return `<h3 class="sec-title">Análisis ${fase.name.toLowerCase()}</h3>${fallo ? '<p class="re-texto">El analizador falló con este programa. No es un problema de tu código.</p>' : errorsHTML(data, fase.id)}`;
}

function resultadoHTML(reto, codigo) {
  const data = vigente(reto.id, codigo);
  if (!data) {
    return `<p class="re-texto">${ultima?.id === reto.id && ultima.codigo !== codigo ? 'Cambiaste el código. Compruébalo otra vez.' : 'Cuando creas que está listo, pulsa <b>Comprobar</b>.'} El programa se analiza, pero no se ejecuta.</p>`;
  }
  if (!data.aprobado) {
    return `<p class="re-texto"><b>Todavía no.</b></p><ul class="re-motivos">${data.motivos.map(m => `<li>${texto(m)}</li>`).join('')}</ul>${erroresHTML(data)}`;
  }
  const todos = retos(), sigue = todos[todos.findIndex(r => r.id === reto.id) + 1];
  return `<div class="re-ok"><b>¡Reto aprobado!</b><p>${GUARDADO[data.progreso]}</p>
      ${sigue ? `<a class="btn primary sm" href="#reto/${sigue.id}">Siguiente: ${esc(sigue.titulo)}</a>` : '<a class="btn primary sm" href="#curso">Volver al curso</a>'}</div>
    <details class="re-sol"><summary>Comparar con una solución posible</summary>${codeView(data.solucion)}</details>`;
}

/** Pistas vistas y el botón para pedir la que sigue. */
function pistasHTML(reto) {
  const {pistas, solucion} = trabajoDe(reto), n = pistas.length;
  const boton = solucion ? '' : `<button class="btn sm" data-act="reto-ayuda">${n < reto.pistas ? `Ver pista ${n + 1} de ${reto.pistas}` : 'Ver una solución'}</button>`;
  return `<ol class="re-pistas">${pistas.map(p => `<li>${texto(p)}</li>`).join('')}</ol>
    ${n === reto.pistas && !solucion ? '<p class="re-texto">Ya viste todas las pistas. Para ver una solución, comprueba antes un intento tuyo.</p>' : ''}
    ${solucion ? `<div class="re-sol"><p class="re-texto"><b>Una solución posible</b></p>${codeView(solucion)}</div>` : ''}${boton}`;
}

/* ---------- Vista ---------- */

function dibujar({modulo, reto}) {
  const pide = reto.pide.map(p => `<li>${texto(p)}</li>`).join('');
  return `<div class="page curso re">
    <p class="crumb"><a href="#curso">Curso</a> / <a href="#curso/${modulo.id}">${esc(modulo.titulo)}</a></p>
    <div class="re-tit"><h1>${esc(reto.titulo)}</h1><span id="re-estado">${pillReto(reto.id)}</span></div>
    <p class="re-enun">${texto(reto.enunciado)}</p>
    ${reto.regla ? `<p class="re-meta">${pillFase(reto.regla.fase)} Regla que hay que provocar: <b>${esc(reto.regla.nombre)}</b>. Debe ser el único error${reto.error ? ` y estar en ${texto(reto.error)}` : ''}.</p>` : ''}
    <div class="re-cols">
      <section class="panel" aria-label="Tu programa">
        <div class="ph"><h2 class="pt">Tu programa</h2>
          <div class="ed-actions"><button class="btn ghost sm" data-act="reto-reiniciar">Reiniciar</button><button class="btn primary sm" data-act="reto-comprobar" id="re-comprobar">Comprobar</button></div></div>
        <div class="ed-scroll ed" id="edscroll"><div class="ed-inner">
          <div class="gutter" id="gutter" aria-hidden="true"></div>
          <div class="ed-code"><div class="hlayer" id="hlayer" aria-hidden="true"></div>
            <textarea class="ta" id="ta" spellcheck="false" autocapitalize="off" autocomplete="off" wrap="off" aria-label="Código de tu programa" aria-describedby="re-teclas"></textarea></div>
        </div></div>
        <p class="sbar" id="re-teclas">Tab escribe una tabulación. Para salir del editor con el teclado, pulsa Esc y después Tab. Ctrl + Enter comprueba.</p>
        <details class="re-pide" open><summary>Lo que el programa debe conservar</summary><ul>${pide}</ul></details>
      </section>
      <div class="re-lado">
        <section class="panel"><div class="ph"><h2 class="pt">Resultado</h2></div><div class="pb" id="re-resultado" role="status"></div></section>
        <section class="panel"><div class="ph"><h2 class="pt">Pistas</h2></div><div class="pb" id="re-pistas" aria-live="polite">${pistasHTML(reto)}</div></section>
        ${avisoProgreso()}
      </div>
    </div>
  </div>`;
}

/** HTML de la vista. */
export const viewReto = id => conCurso(() => {
  const encontrado = buscarReto(id);
  return encontrado ? dibujar(encontrado)
    : '<div class="page"><div class="ni"><b>Ese reto no existe</b><a class="btn primary sm" href="#curso">Ir al curso</a></div></div>';
});

/** Redibuja el coloreado y el resultado sin tocar el textarea, que conserva el foco. */
function refrescar(reto) {
  const codigo = $('#ta').value;
  const {lines, errLines} = highlight(codigo, todosLosErrores(vigente(reto.id, codigo)));
  $('#hlayer').innerHTML = linesHTML(lines);
  $('#gutter').innerHTML = gutterHTML(lines.length, errLines);
  const html = resultadoHTML(reto, codigo), caja = $('#re-resultado');
  // Es una región viva: reescribirla igual en cada tecla la haría leer otra vez.
  if (caja.dataset.html !== html) { caja.innerHTML = html; caja.dataset.html = html; }
}

/** Conecta el editor con el trabajo guardado del reto. */
export function bindReto() {
  const ta = $('#ta');
  if (!ta) return;
  const reto = abierto();
  ta.value = trabajoDe(reto).codigo;
  let soltarTab = false;
  const cambio = () => { guardarTrabajo(reto.id, {codigo:ta.value}); refrescar(reto); };
  ta.addEventListener('input', cambio);
  ta.addEventListener('keydown', ev => {
    if (ev.key === 'Tab' && !ev.shiftKey && !soltarTab) {
      ev.preventDefault();
      ta.setRangeText('\t', ta.selectionStart, ta.selectionEnd, 'end');
      cambio();
    }
    soltarTab = ev.key === 'Escape';
  });
  refrescar(reto);
  bloquear(ocupado);
}

/** Activa o desactiva los botones mientras hay una petición. */
function bloquear(si) {
  ocupado = si;
  const btn = $('#re-comprobar');
  if (!btn) return;
  // aria-disabled y no disabled: un botón desactivado pierde el foco del teclado.
  document.querySelectorAll('#re-comprobar,[data-act="reto-ayuda"]').forEach(b => b.setAttribute('aria-disabled', si));
  btn.innerHTML = si ? '<span class="spin"></span>Un momento…' : 'Comprobar';
}

/** Dice si el reto `id` sigue en pantalla. */
const sigueAbierto = id => ui.view === 'reto' && ui.param === id && !!$('#ta');

/** Envía el programa a calificar. */
export async function comprobarReto() {
  if (ocupado || !$('#ta')) return;
  const reto = abierto(), codigo = $('#ta').value, {uid} = usuarioActual();
  bloquear(true);
  try {
    const data = await api.calificar(reto.id, codigo, trabajoDe(reto).pase);
    if (data.pase) guardarTrabajo(reto.id, {pase:data.pase});
    ultima = {uid, id:reto.id, codigo, data};
  } catch (err) {
    toast(err.message);
  } finally {
    bloquear(false);
    if (sigueAbierto(reto.id)) { refrescar(reto); $('#re-estado').innerHTML = pillReto(reto.id); }
  }
}

/**
 * Pide la ayuda que sigue. Si el pase ya no sirve (el servidor se reinició), el servidor
 * vuelve a la primera pista: se piden de nuevo las ya vistas hasta llegar a una nueva.
 */
export async function pedirAyuda() {
  if (ocupado) return;
  const reto = abierto();
  bloquear(true);
  try {
    for (let i = 0; i <= reto.pistas; i++) {
      const {pistas, pase} = trabajoDe(reto);
      const ayuda = await api.pedirAyuda(reto.id, pase);
      if (ayuda.tipo === 'solucion') { guardarTrabajo(reto.id, {pase:ayuda.pase, solucion:ayuda.texto}); break; }
      const nueva = ayuda.numero > pistas.length;
      guardarTrabajo(reto.id, {pase:ayuda.pase, pistas:nueva ? [...pistas, ayuda.texto] : pistas});
      if (nueva) break;
    }
  } catch (err) {
    toast(err.message);
  } finally {
    if (sigueAbierto(reto.id)) {
      // El botón se redibuja y pierde el foco; si el alumno ya volvió al editor, no se le quita.
      const enBoton = document.activeElement?.dataset.act === 'reto-ayuda';
      $('#re-pistas').innerHTML = pistasHTML(reto);
      if (enBoton) $('[data-act="reto-ayuda"]')?.focus();
    }
    bloquear(false);
  }
}

/** Vuelve al código inicial, previa confirmación si hay algo que perder. */
export function reiniciarReto() {
  const reto = abierto(), ta = $('#ta');
  if (ta.value === reto.inicial) return;
  openModal({
    title:'Reiniciar el reto',
    body:'<p>Tu código se reemplazará por el inicial. Las pistas que ya viste se conservan.</p>',
    actions:[
      {label:'Cancelar', cls:'ghost', run:closeModal},
      {label:'Reiniciar', cls:'danger', submit:true, run:() => {
        closeModal();
        ta.value = reto.inicial;
        guardarTrabajo(reto.id, {codigo:reto.inicial});
        refrescar(reto);
        ta.focus();
      }}
    ]
  });
}
