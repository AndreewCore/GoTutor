/** Barra superior: navegación, tema, subida de archivos y menú de perfil. */
import * as G from './datos/guardados.js';
import {usuarioActual} from './auth.js';
import {ui} from './estado.js';
import {$, esc, plural} from './util.js';

const GOOGLE = `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#4285F4" d="M22.6 12.3c0-.8-.1-1.5-.2-2.3H12v4.3h6a5.1 5.1 0 0 1-2.2 3.4v2.8h3.6c2.1-2 3.2-4.8 3.2-8.2z"/><path fill="#34A853" d="M12 23c3 0 5.5-1 7.4-2.7l-3.6-2.8c-1 .7-2.3 1.1-3.8 1.1-2.9 0-5.4-2-6.3-4.6H2v2.9A11 11 0 0 0 12 23z"/><path fill="#FBBC05" d="M5.7 14c-.2-.7-.4-1.3-.4-2s.1-1.4.4-2V7.1H2a11 11 0 0 0 0 9.8L5.7 14z"/><path fill="#EA4335" d="M12 5.4c1.6 0 3.1.6 4.2 1.7l3.2-3.2A11 11 0 0 0 2 7.1L5.7 10C6.6 7.4 9.1 5.4 12 5.4z"/></svg>`;

/** Contenido del menú de perfil según haya sesión de Google o no. */
function menuPerfil(u) {
  const n = G.todos().length;
  const who = `<div class="who"><span class="avatar">${esc(u.initials)}</span><div><b>${esc(u.name)}</b>${u.email ? `<small>${esc(u.email)}</small>` : ''}<small>${esc(u.course)}${u.group ? `, ${esc(u.group)}` : ''}</small></div></div>`;
  const privacidad = '<a role="menuitem" href="#privacidad" data-act="cerrar-menu">Aviso de privacidad</a>';
  if (u.invitado) {
    return `${who}
      <div class="stat"><b>${plural(n, 'programa guardado', 'programas guardados')}</b></div>
      <p class="note">Sin sesión, tus programas se guardan solo en este navegador.</p>
      <button role="menuitem" class="gbtn" data-act="login">${GOOGLE}Iniciar sesión con Google</button>
      ${privacidad}`;
  }
  return `${who}
    <div class="stat"><b>${plural(n, 'programa guardado', 'programas guardados')}</b> en tu cuenta</div>
    <button role="menuitem" data-act="pasar">Pasar programas de este navegador</button>
    <a role="menuitem" href="#curso" data-act="cerrar-menu">Mi progreso</a>
    <div class="sep"></div>
    <button role="menuitem" data-act="descargar-datos">Descargar mis datos</button>
    <button role="menuitem" data-act="eliminar-cuenta">Eliminar cuenta</button>
    ${privacidad}
    <div class="sep"></div>
    <button role="menuitem" data-act="logout">Cerrar sesión</button>`;
}

/** Selector de tema. Es un <select> nativo: teclado, táctil y lector de pantalla ya resueltos. */
function selectorTema() {
  const op = ([id, nombre]) => `<option value="${id}" ${window.tema.preferencia === id ? 'selected' : ''}>${nombre}</option>`;
  return `<label class="theme" title="Tema">
      <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/></svg>
      <select id="tema" aria-label="Tema">${[['auto', 'Automático'], ['claro', 'Claro'], ['oscuro', 'Oscuro']].map(op).join('')}</select><span class="car" aria-hidden="true">▾</span></label>`;
}

/**
 * Cierra el menú de perfil sin redibujar la barra: redibujarla cerraría también
 * el desplegable del tema si ese fue el control que se tocó.
 */
export function cerrarMenu() {
  ui.menu = false;
  $('.pmenu')?.remove();
  $('.pbtn').setAttribute('aria-expanded', 'false');
}

/** Dibuja la barra superior completa. */
export function renderBar() {
  const u = usuarioActual();
  const navView = {guardado:'guardados', reto:'curso'}[ui.view] || ui.view;
  const link = (id, label, extra = '') => `<a href="#${id}" ${navView === id ? 'aria-current="page"' : ''}>${label}${extra}</a>`;
  $('#appbar').innerHTML = `
    <a class="brand" href="#libre"><span class="logo" aria-hidden="true">Go</span><span class="bn">GoTutor</span></a>
    <nav class="nav" aria-label="Secciones">
      ${link('curso', 'Curso')}
      ${link('ejemplos', 'Ejemplos')}
      ${link('libre', 'Análisis libre')}
      ${link('guardados', 'Guardados', `<span class="count">${G.todos().length}</span>`)}
      ${link('documentacion', 'Documentación')}
    </nav>
    <div class="bar-end">
    ${selectorTema()}
    <button class="btn upbtn" data-act="upload" title="Subir archivos .go">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 16V4"/><path d="m6 10 6-6 6 6"/><path d="M4 20h16"/></svg><span class="ul">Subir archivos</span></button>
    <div class="profile">
      <button class="pbtn" data-act="menu" aria-expanded="${ui.menu}" aria-haspopup="menu"><span class="avatar">${esc(u.initials)}</span><span class="pn">${esc(u.name)}</span><span class="car">▾</span></button>
      ${ui.menu ? `<div class="pmenu" role="menu">${menuPerfil(u)}</div>` : ''}
    </div>
    </div>`;
}
