/**
 * Progreso del curso de punta a punta: el SDK real, los emuladores y el servidor Flask.
 * Comprueba que solo el servidor puede marcar un reto como aprobado.
 */
import assert from 'node:assert/strict';
import {execFileSync, spawn} from 'node:child_process';
import {existsSync, readFileSync} from 'node:fs';
import {after, before, test} from 'node:test';
import {fileURLToPath} from 'node:url';
import {RAIZ, comoAdmin, comoDueno, entrarCon, montar} from './apoyo.js';

const BACKEND = fileURLToPath(new URL('../../../backend/', import.meta.url));
const VENV = `${BACKEND}.venv/bin/python`;
const PYTHON = existsSync(VENV) ? VENV : 'python3';
const API = 'http://127.0.0.1:8017';
const CASOS = JSON.parse(readFileSync(new URL('../../src/datos/catalogo.json', import.meta.url)));
const RETO = 'declaraciones-saldo', OTRO = 'tokens-moneda';

let vite, nube, almacen, conexion, servidor, soluciones;

const entrar = sub => entrarCon(conexion, sub);
const token = () => conexion.auth.currentUser.getIdToken();
const doc = ruta => conexion.F.doc(conexion.db, ruta);
const rechaza = (promesa, caso) => assert.rejects(promesa, {code:'permission-denied'}, caso);

/** Progreso de una cuenta visto como administrador, o null si no existe. */
async function enLaNube(uid) {
  const r = await comoAdmin(`usuarios/${uid}/curso/progreso`);
  return r.status === 404 ? null : r.json();
}

/** Envía un intento y da {status, ...respuesta}. */
async function intentar(reto, codigo, autorizacion) {
  const r = await fetch(`${API}/api/curso/retos/${reto}`, {
    method:'POST', headers:{'Content-Type':'application/json', ...(autorizacion && {Authorization:`Bearer ${autorizacion}`})},
    body:JSON.stringify({codigo})
  });
  return {status:r.status, ...await r.json()};
}

before(async () => {
  soluciones = JSON.parse(execFileSync(PYTHON, ['-c', 'import curso, json; print(json.dumps({r.id: r.solucion for r in curso.RETOS.values()}))'], {cwd:BACKEND}));
  servidor = spawn(PYTHON, ['app.py'], {cwd:BACKEND, stdio:['ignore', 'ignore', 'inherit'], env:{
    ...process.env, PORT:'8017', GOTUTOR_LOGS:'0', GOTUTOR_FIREBASE_PROYECTO:'demo-gotutor',
    FIREBASE_AUTH_EMULATOR_HOST:'127.0.0.1:9099', FIRESTORE_EMULATOR_HOST:'127.0.0.1:8080'
  }});
  vite = await montar();
  nube = await vite.ssrLoadModule('/src/nube/firebase.js');
  almacen = await vite.ssrLoadModule('/src/datos/almacen-firestore.js');
  conexion = await nube.conectar();
  conexion.F.setLogLevel('silent');
  for (let i = 0; i < 100; i++) {
    if (await fetch(`${API}/api/salud`).then(r => r.ok, () => false)) return;
    await new Promise(r => setTimeout(r, 200));
  }
  throw new Error('Flask no arrancó');
});

after(async () => { servidor?.kill(); await vite?.close(); });

test('el servidor guarda los retos aprobados y el navegador los lee', async () => {
  const uid = await entrar('elsa');
  assert.deepEqual(await almacen.leerProgreso(uid), {retos:{}, casos:{}});
  const fallido = await intentar(RETO, 'package main\n\nfunc main() {}\n', await token());
  assert.deepEqual([fallido.aprobado, fallido.progreso], [false, null]);
  assert.equal(await enLaNube(uid), null, 'un intento fallido no escribe nada');

  assert.equal((await intentar(RETO, soluciones[RETO], await token())).progreso, 'guardado');
  const {retos} = await almacen.leerProgreso(uid);
  assert.deepEqual(Object.keys(retos), [RETO]);
  assert.ok(Math.abs(Date.now() - new Date(retos[RETO])) < 60_000);

  // Repetirlo conserva la primera fecha, y otro reto se suma.
  await intentar(RETO, soluciones[RETO], await token());
  await intentar(OTRO, soluciones[OTRO], await token());
  const despues = (await almacen.leerProgreso(uid)).retos;
  assert.deepEqual(Object.keys(despues).sort(), [RETO, OTRO].sort());
  assert.equal(despues[RETO], retos[RETO]);
});

test('analizar un caso del catálogo lo deja como visto en la cuenta', async () => {
  const uid = await entrar('kira'), caso = CASOS[0];
  const analizar = async codigo => (await fetch(`${API}/api/analizar`, {
    method:'POST', headers:{'Content-Type':'application/json', Authorization:`Bearer ${await token()}`}, body:JSON.stringify({codigo})
  })).headers.get('X-GoTutor-Caso');
  assert.equal(await analizar(caso.corregido), null);
  assert.equal(await enLaNube(uid), null);
  assert.equal(await analizar(caso.codigo), caso.id);
  const {retos, casos} = await almacen.leerProgreso(uid);
  assert.deepEqual([retos, Object.keys(casos)], [{}, [caso.id]]);
  // Un caso y un reto comparten documento sin pisarse.
  await intentar(RETO, soluciones[RETO], await token());
  assert.deepEqual(Object.keys((await almacen.leerProgreso(uid)).casos), [caso.id]);
});

test('la interfaz refleja lo que guardó el servidor, y solo en la cuenta que lo hizo', async () => {
  const auth = await vite.ssrLoadModule('/src/auth.js'), api = await vite.ssrLoadModule('/src/api.js');
  const progreso = await vite.ssrLoadModule('/src/datos/progreso.js');
  const real = globalThis.fetch;
  // En la página las rutas son relativas; aquí hay que decir dónde está Flask.
  globalThis.fetch = (ruta, op) => real(typeof ruta === 'string' && ruta.startsWith('/api') ? API + ruta : ruta, op);
  const vistos = () => [Object.keys(progreso.progreso().retos), Object.keys(progreso.progreso().casos)];
  try {
    auth.fijarUsuario(null);
    assert.equal((await api.calificar(RETO, soluciones[RETO], null)).progreso, 'invitado');
    assert.deepEqual([vistos(), progreso.faltaProgreso()], [[[], []], false]);

    await entrar('lina');
    auth.fijarUsuario(conexion.auth.currentUser);
    await progreso.cargarProgreso();
    assert.equal((await api.calificar(RETO, soluciones[RETO], null)).progreso, 'guardado');
    await api.analizar(CASOS[0].codigo, 'main.go');
    assert.deepEqual(vistos(), [[RETO], [CASOS[0].id]]);
    progreso.olvidarProgreso();
    assert.equal(progreso.faltaProgreso(), true);
    const primera = progreso.cargarProgreso();
    assert.equal(progreso.cargarProgreso(), primera, 'dos vistas comparten la misma lectura');
    await primera;
    assert.deepEqual([vistos(), progreso.faltaProgreso()], [[[RETO], [CASOS[0].id]], false]);

    // Al entrar otra cuenta no se ve nada de la anterior, ni se anota lo que llegue tarde.
    await entrar('mario');
    auth.fijarUsuario(conexion.auth.currentUser);
    assert.deepEqual([vistos(), progreso.faltaProgreso()], [[[], []], true]);
    progreso.anotar('otra-cuenta', 'retos', RETO);
    assert.deepEqual(vistos(), [[], []]);
  } finally {
    globalThis.fetch = real;
    auth.fijarUsuario(null);
  }
});

test('dos retos aprobados a la vez no se pisan', async () => {
  const uid = await entrar('fabio'), t = await token();
  const r = await Promise.all([intentar(RETO, soluciones[RETO], t), intentar(OTRO, soluciones[OTRO], t)]);
  assert.deepEqual(r.map(x => x.progreso), ['guardado', 'guardado']);
  assert.equal(Object.keys((await almacen.leerProgreso(uid)).retos).length, 2);
});

test('un invitado practica sin que se guarde nada', async () => {
  const r = await intentar(RETO, soluciones[RETO]);
  assert.deepEqual([r.aprobado, r.progreso], [true, 'invitado']);
  assert.equal((await intentar(RETO, soluciones[RETO], 'inventado')).status, 401);
});

test('el navegador no puede escribir ni borrar progreso, ni el propio ni el de otra cuenta', async () => {
  const {F} = conexion, ana = await entrar('gina');
  await intentar(RETO, soluciones[RETO], await token());
  const antes = await enLaNube(ana);
  const beto = await entrar('hugo');
  for (const uid of [beto, ana]) {
    const ruta = `usuarios/${uid}/curso/progreso`, mio = uid === beto;
    const aprobado = {retos:{[RETO]:F.serverTimestamp()}};
    await rechaza(F.setDoc(doc(ruta), aprobado), 'crear o reemplazar');
    await rechaza(F.setDoc(doc(ruta), aprobado, {merge:true}), 'combinar');
    await rechaza(F.updateDoc(doc(ruta), {[`retos.${OTRO}`]:F.serverTimestamp()}), 'actualizar');
    await rechaza(F.deleteDoc(doc(ruta)), 'borrar');
    await rechaza(F.setDoc(doc(`usuarios/${uid}/curso/otro`), aprobado), 'otro documento');
    if (!mio) await rechaza(almacen.leerProgreso(uid), 'leer el de otra cuenta');
  }
  await rechaza(F.getDocs(F.collectionGroup(conexion.db, 'curso')), 'buscar en todas las cuentas');
  assert.equal(await enLaNube(beto), null);
  assert.deepEqual(await enLaNube(ana), antes);
  // Tampoco la dueña, sobre un progreso que ya existe.
  await entrar('gina');
  await rechaza(F.updateDoc(doc(`usuarios/${ana}/curso/progreso`), {[`retos.${OTRO}`]:F.serverTimestamp()}), 'sumarse un reto');
  await rechaza(F.deleteDoc(doc(`usuarios/${ana}/curso/progreso`)), 'borrarlo sin eliminar la cuenta');
  await nube.cerrarSesionGoogle();
  await rechaza(almacen.leerProgreso(ana), 'sin sesión');
});

test('eliminar la cuenta borra el progreso, y un token que aún sirve no lo vuelve a crear', async () => {
  const uid = await entrar('iris'), viejo = await token();
  await intentar(RETO, soluciones[RETO], viejo);
  await almacen.cerrarCuenta(uid, 'op-1');
  assert.equal((await intentar(OTRO, soluciones[OTRO], viejo)).progreso, 'eliminada', 'mientras se elimina');
  await almacen.eliminarTodo(uid, 'op-1');
  assert.equal(await enLaNube(uid), null);
  await nube.eliminarUsuario(conexion.auth.currentUser);
  const r = await intentar(RETO, soluciones[RETO], viejo);
  assert.deepEqual([r.status, r.aprobado, r.progreso], [200, true, 'eliminada'], 'ya eliminada');
  assert.equal(await enLaNube(uid), null);

  // Con ese token tampoco se puede quitar la marca, y reabrir la cuenta no convence al servidor.
  const marca = `usuarios/${uid}/estado/eliminacion`;
  assert.equal((await comoDueno(marca, viejo, {method:'DELETE'})).status, 403);
  const {por} = (await (await comoAdmin(marca)).json()).fields;
  const reabrir = await comoDueno(':commit', viejo, {method:'POST', body:JSON.stringify({writes:[{
    update:{name:`${RAIZ}/${marca}`, fields:{por, nueva:{booleanValue:false}, reabierta:{booleanValue:true}}},
    updateTransforms:[{fieldPath:'desde', setToServerValue:'REQUEST_TIME'}]
  }]})});
  assert.equal(reabrir.status, 200);
  assert.equal((await intentar(RETO, soluciones[RETO], viejo)).progreso, 'eliminada', 'reabierta con un token viejo');
  assert.equal(await enLaNube(uid), null);
});
