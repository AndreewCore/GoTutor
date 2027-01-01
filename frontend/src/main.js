/** Punto de entrada: carga estilos, guardados y arranca el router. */
import './estilos.css';
import './acciones.js';
import {recuperarSesion} from './cuenta.js';
import * as G from './datos/guardados.js';
import {route} from './router.js';
import {$} from './util.js';

await G.cargar();
$('#view').innerHTML = '<p class="page" role="status">Cargando…</p>';
await recuperarSesion();
window.addEventListener('hashchange', route);
route();

// Cerrar la página cortaría las escrituras que aún no llegan a la nube.
window.addEventListener('beforeunload', ev => { if (G.hayPendientes()) ev.preventDefault(); });
