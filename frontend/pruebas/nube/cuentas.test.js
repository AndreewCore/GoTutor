/**
 * Cuentas con el SDK real contra los emuladores de Firebase: `pnpm test:nube`.
 * Cubre las reglas de firestore.rules, el almacén de la nube y el paso de programas.
 */
import assert from 'node:assert/strict';
import {after, before, beforeEach, test} from 'node:test';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';

Object.assign(process.env, {
  VITE_FIREBASE_API_KEY:'demo', VITE_FIREBASE_AUTH_DOMAIN:'demo-gotutor.firebaseapp.com',
  VITE_FIREBASE_PROJECT_ID:'demo-gotutor', VITE_FIREBASE_APP_ID:'demo', VITE_FIREBASE_EMULADOR:'1'
});

// localStorage mínimo: el modo invitado guarda allí sus programas.
const datos = new Map();
Object.defineProperty(globalThis, 'localStorage', {configurable:true, value:{
  getItem:k => datos.has(k) ? datos.get(k) : null, setItem:(k, v) => datos.set(k, String(v))
}});

let vite, nube, almacen, migracion, conexion, navegador, local, semilla, ana, beto;

/** Entra como un usuario de Google inventado (el emulador acepta tokens sin firma) y da su uid. */
async function entrar(sub) {
  const {auth, A} = conexion;
  const token = JSON.stringify({sub, email:`${sub}@example.com`, email_verified:true});
  return (await A.signInWithCredential(auth, A.GoogleAuthProvider.credential(token))).user.uid;
}

/** Programa válido, con los cambios dados. */
const programa = (cambios = {}) => ({
  id:'s-uno', name:'Uno', files:[{name:'main.go', code:'package main\n'}], notes:'', created:1, updated:2, ...cambios
});

/** Escribe un documento tal cual, sin pasar por el almacén. */
const escribir = (ruta, doc) => conexion.F.setDoc(conexion.F.doc(conexion.db, ruta), doc);

/** Los datos del programa como documento: sin id. */
const documento = cambios => { const {id, ...d} = programa(cambios); return d; };

/** Comprueba que las reglas lo rechazan, y no que falló por otra causa. */
const rechaza = (promesa, caso) => assert.rejects(promesa, {code:'permission-denied'}, caso);

before(async () => {
  vite = await createServer({
    root:fileURLToPath(new URL('../..', import.meta.url)), appType:'custom', logLevel:'error',
    server:{middlewareMode:true, ws:false}, optimizeDeps:{noDiscovery:true},
    // La versión de Firebase para Node no incluye la ventana de Google: se carga la del navegador.
    ssr:{noExternal:[/firebase/], resolve:{conditions:['browser', 'module', 'import', 'default']}}
  });
  nube = await vite.ssrLoadModule('/src/nube/firebase.js');
  almacen = await vite.ssrLoadModule('/src/datos/almacen-firestore.js');
  migracion = await vite.ssrLoadModule('/src/datos/migracion.js');
  navegador = await vite.ssrLoadModule('/src/datos/almacen-local.js');
  local = await vite.ssrLoadModule('/src/datos/local.js');
  ({semilla} = await vite.ssrLoadModule('/src/datos/semilla.js'));
  conexion = await nube.conectar();
  // Cada rechazo esperado volcaría la petición entera en la salida.
  conexion.F.setLogLevel('silent');
  ana = await entrar('ana');
  beto = await entrar('beto');
});

after(() => vite.close());

beforeEach(async () => {
  local.set('gotutor.saved', semilla());
  for (const [sub, uid] of [['beto', beto], ['ana', ana]]) {
    await entrar(sub);
    for (const p of await almacen.listar(uid)) await almacen.eliminar(p.id, uid);
  }
});

test('cada cuenta guarda, reemplaza, lista y elimina sus programas', async () => {
  await almacen.guardar(programa(), ana);
  await almacen.guardar(programa({name:'Otro nombre', notes:'nota'}), ana);
  await almacen.guardar(programa({id:'s-dos'}), ana);
  assert.deepEqual((await almacen.listar(ana)).find(p => p.id === 's-uno'), programa({name:'Otro nombre', notes:'nota'}));
  await almacen.eliminar('s-uno', ana);
  assert.deepEqual((await almacen.listar(ana)).map(p => p.id), ['s-dos']);
});

test('una cuenta no puede leer ni escribir datos de otra', async () => {
  await almacen.guardar(programa(), ana);
  await entrar('beto');
  await rechaza(almacen.listar(ana), 'listar');
  await rechaza(conexion.F.getDoc(conexion.F.doc(conexion.db, `usuarios/${ana}/guardados/s-uno`)), 'leer uno');
  await rechaza(almacen.guardar(programa({name:'robado'}), ana), 'reemplazar');
  await rechaza(almacen.guardar(programa({id:'s-nuevo'}), ana), 'crear');
  await rechaza(almacen.eliminar('s-uno', ana), 'eliminar');
  await rechaza(conexion.F.getDocs(conexion.F.collectionGroup(conexion.db, 'guardados')), 'buscar en todas las cuentas');
  await entrar('ana');
  assert.deepEqual(await almacen.listar(ana), [programa()]);
});

test('sin sesión no hay acceso a ninguna cuenta', async () => {
  await almacen.guardar(programa(), ana);
  await nube.cerrarSesionGoogle();
  await rechaza(almacen.listar(ana), 'listar');
  await rechaza(almacen.guardar(programa(), ana), 'guardar');
  await rechaza(almacen.eliminar('s-uno', ana), 'eliminar');
});

test('fuera de los guardados no se puede escribir, ni siquiera en la cuenta propia', async () => {
  for (const ruta of [`usuarios/${ana}`, `usuarios/${ana}/progreso/s-uno`, `usuarios/${ana}/guardados/s-uno/x/y`, 'otros/s-uno']) {
    await rechaza(escribir(ruta, documento()), ruta);
  }
});

test('las reglas comprueban los campos del programa en sus valores límite', async () => {
  const ruta = `usuarios/${ana}/guardados/s-uno`;
  const archivos = n => Array.from({length:n}, (_, i) => ({name:`${i}.go`, code:''}));
  for (const cambios of [{name:'a'}, {name:'a'.repeat(80)}, {files:archivos(1)}, {files:archivos(50)}, {notes:'a'.repeat(100000)}]) {
    await escribir(ruta, documento(cambios));
  }
  for (const cambios of [
    {name:''}, {name:'a'.repeat(81)}, {name:1}, {files:[]}, {files:archivos(51)}, {files:'x'}, {files:[{name:'main.go'}]},
    {files:['x']}, {notes:'a'.repeat(100001)}, {notes:null}, {created:'hoy'}, {updated:null}, {aprobado:true}
  ]) {
    await rechaza(escribir(ruta, documento(cambios)), JSON.stringify(cambios).slice(0, 60));
  }
  const {notes, ...incompleto} = documento();
  await rechaza(escribir(ruta, incompleto), 'sin notas');
});

test('el id solo admite letras minúsculas, números y guiones', async () => {
  const id = n => 's-' + 'a'.repeat(n);
  for (const bueno of [id(1), id(40), 's-m1abc-0']) await almacen.guardar(programa({id:bueno}), ana);
  for (const malo of [id(0), id(41), 'x-uno', 's-A', 's-"><b>']) await rechaza(almacen.guardar(programa({id:malo}), ana), malo);
});

test('las muestras sin cambios no se ofrecen; las editadas y los programas propios sí', async () => {
  assert.deepEqual(await migracion.porPasar(), []);
  const [muestra] = await navegador.listar();
  await navegador.guardar({...muestra, notes:'mi nota'});
  await navegador.guardar(programa());
  assert.deepEqual((await migracion.porPasar()).map(p => p.id), [muestra.id, 's-uno']);
});

test('pasar programas no pisa los de la cuenta y los quita del navegador', async () => {
  await almacen.guardar(programa({name:'De la nube'}), ana);
  await navegador.guardar(programa({name:'Del navegador'}));
  await navegador.guardar(programa({id:'viejo', name:'x'.repeat(90)}));
  const {ids, ...r} = await migracion.pasar(ana);
  assert.deepEqual(r, {pasados:2, fallidos:0, error:null});
  assert.deepEqual([...ids.keys()], ['s-uno', 'viejo']);
  assert.notEqual(ids.get('s-uno'), 's-uno');
  const nombres = (await almacen.listar(ana)).map(p => p.name).sort();
  assert.deepEqual(nombres, ['De la nube', 'Del navegador', 'x'.repeat(80)]);
  assert.deepEqual(await migracion.porPasar(), []);
});

test('un programa que la nube rechaza se queda en el navegador', async () => {
  await navegador.guardar(programa({id:'s-grande', files:[{name:'main.go', code:'a'.repeat(1_100_000)}]}));
  await navegador.guardar(programa());
  const r = await migracion.pasar(ana);
  assert.deepEqual([r.pasados, r.fallidos], [1, 1]);
  assert.deepEqual((await migracion.porPasar()).map(p => p.id), ['s-grande']);
  assert.deepEqual((await almacen.listar(ana)).map(p => p.name), ['Uno']);
});

test('actualizar no pisa lo que cambió en otro dispositivo', async () => {
  const base = programa();
  await almacen.guardar(base, ana);
  await almacen.actualizar('s-uno', {files:[{name:'main.go', code:'nuevo'}], updated:3}, base, ana);
  // Esta "pestaña" todavía tiene la versión anterior: sus notas entran sin devolver el código viejo.
  await almacen.actualizar('s-uno', {notes:'nota', updated:4}, base, ana);
  const [actual] = await almacen.listar(ana);
  assert.deepEqual(actual, programa({files:[{name:'main.go', code:'nuevo'}], notes:'nota', updated:4}));
  await assert.rejects(almacen.actualizar('s-uno', {notes:'otra'}, base, ana), {conflicto:true});
  await almacen.eliminar('s-uno', ana);
  await assert.rejects(almacen.actualizar('s-uno', {notes:'otra'}, base, ana), {conflicto:true});
  await entrar('beto');
  await rechaza(almacen.actualizar('s-uno', {notes:'otra'}, base, ana), 'otra cuenta');
});

test('un programa editado en otra pestaña durante el paso no se borra del navegador', async () => {
  await navegador.guardar(programa());
  const paso = migracion.pasar(ana);
  // Con el id ya reservado, la subida está en camino: la edición llega antes del borrado.
  let reservado;
  while (!reservado?.idNube) [reservado] = (await navegador.listar()).filter(p => p.id === 's-uno');
  await navegador.guardar({...reservado, notes:'edición tardía'});
  const r = await paso;
  const quedan = await migracion.porPasar();
  assert.deepEqual([r.pasados, r.fallidos, quedan.map(p => p.notes)], [0, 1, ['edición tardía']]);
});

test('reintentar el paso no pisa lo que cambió en la nube desde el primer intento', async () => {
  await navegador.guardar(programa());
  const {idNube} = navegador.conIdNube('s-uno');
  await almacen.crear(programa({id:idNube}), ana);
  // Mismo contenido: el intento anterior ya lo había creado.
  assert.equal(await almacen.crear(programa({id:idNube}), ana), true);
  await almacen.actualizar(idNube, {notes:'editado en la nube'}, programa(), ana);
  const r = await migracion.pasar(ana);
  assert.deepEqual([r.pasados, r.fallidos], [1, 0]);
  assert.deepEqual((await almacen.listar(ana)).map(p => p.notes).sort(), ['', 'editado en la nube']);
});

test('pasar dos veces a la vez, o reintentar, no crea duplicados', async () => {
  await navegador.guardar(programa());
  await navegador.guardar(programa({id:'s-dos', name:'Dos'}));
  await Promise.all([migracion.pasar(ana), migracion.pasar(ana)]);
  assert.deepEqual((await almacen.listar(ana)).map(p => p.name).sort(), ['Dos', 'Uno']);
  assert.deepEqual(await migracion.porPasar(), []);
});

test('eliminar la cuenta borra todos sus programas y los de nadie más', async () => {
  await entrar('beto');
  await almacen.guardar(programa({name:'De Beto'}), beto);
  const uid = await entrar('carla');
  for (const id of ['s-uno', 's-dos', 's-tres']) await almacen.guardar(programa({id}), uid);
  await assert.rejects(almacen.eliminarTodo(beto, 'op-0'));
  await rechaza(escribir(`usuarios/${beto}/estado/eliminacion`, {desde:conexion.F.serverTimestamp(), por:'op-0', nueva:true}), 'cerrar otra cuenta');
  await almacen.cerrarCuenta(uid, 'op-1');
  await almacen.eliminarTodo(uid, 'op-1');
  assert.deepEqual(await almacen.listar(uid), []);
  assert.equal((await nube.datosDeCuenta()).correo, 'carla@example.com');
  await rechaza(almacen.guardar(programa(), uid), 'guardar durante la eliminación');
  // Otro dispositivo no puede empezar a la vez, ni quitar la marca si falla.
  await assert.rejects(almacen.cerrarCuenta(uid, 'op-2'), /ya se está eliminando/);
  await almacen.reabrirCuenta(uid, 'op-2');
  await rechaza(almacen.guardar(programa(), uid), 'la marca sigue');
  await almacen.reabrirCuenta(uid, 'op-1');
  await almacen.guardar(programa(), uid);
  // Una pestaña que despierta con la cuenta ya reabierta no borra lo nuevo.
  await assert.rejects(almacen.eliminarTodo(uid, 'op-1'), /ya se está eliminando/);
  assert.equal((await almacen.listar(uid)).length, 1);
  await rechaza(escribir(`usuarios/${uid}/estado/eliminacion`, {desde:new Date(0), por:'x', nueva:true}), 'una fecha inventada');
  await almacen.cerrarCuenta(uid, 'op-3');
  // Quien perdió la operación no sigue borrando.
  await assert.rejects(almacen.eliminarTodo(uid, 'op-1'), /ya se está eliminando/);
  assert.equal((await almacen.listar(uid)).length, 1);
  await almacen.eliminarTodo(uid, 'op-3');
  const carla = conexion.auth.currentUser;
  // Otra pestaña entra con Beto antes de terminar: se elimina a Carla, no a él.
  await entrar('beto');
  await rechaza(almacen.reabrirCuenta(uid, 'op-3'), 'la marca de otra cuenta');
  await nube.eliminarUsuario(carla);
  assert.notEqual(await entrar('carla'), uid, 'al volver a entrar, la cuenta es otra');
  assert.equal(await entrar('beto'), beto);
  assert.deepEqual((await almacen.listar(beto)).map(p => p.name), ['De Beto']);
});

/** Pone la marca de eliminación de `uid` con `minutos` de antigüedad, como administrador del emulador. */
async function marcaDeHace(minutos, uid, por) {
  const url = `http://127.0.0.1:8080/v1/projects/demo-gotutor/databases/(default)/documents/usuarios/${uid}/estado/eliminacion`;
  const desde = {timestampValue:new Date(Date.now() - minutos * 60000).toISOString()};
  const r = await fetch(url, {
    method:'PATCH', headers:{Authorization:'Bearer owner', 'Content-Type':'application/json'},
    body:JSON.stringify({fields:{desde, por:{stringValue:por}}})
  });
  assert.equal(r.status, 200);
}

test('la marca de eliminación vence: a los 5 minutos cambia de operación y a las 2 horas deja guardar', async () => {
  const uid = await entrar('dora');
  await almacen.guardar(programa(), uid);
  await marcaDeHace(4, uid, 'vieja');
  await assert.rejects(almacen.cerrarCuenta(uid, 'nueva'), /ya se está eliminando/);
  for (const minutos of [6, 119, 121]) {
    await marcaDeHace(minutos, uid, 'vieja');
    await assert.rejects(almacen.eliminarTodo(uid, 'vieja'), /ya se está eliminando/, `${minutos} min`);
    assert.equal((await almacen.listar(uid)).length, 1);
  }
  await almacen.guardar(programa({notes:'tras dos horas'}), uid);
  // A se suspende, B toma la marca y también se interrumpe: el lote viejo de A no entra.
  await assert.rejects(almacen.eliminarTodo(uid, 'de-A'), /ya se está eliminando/);
  assert.equal((await almacen.listar(uid))[0].notes, 'tras dos horas');
  // Con 4 minutos, su dueña sí continúa.
  await marcaDeHace(4, uid, 'vieja');
  await almacen.eliminarTodo(uid, 'vieja');
  assert.deepEqual(await almacen.listar(uid), []);
  await almacen.reabrirCuenta(uid, 'vieja');
  await almacen.guardar(programa(), uid);
  await marcaDeHace(119, uid, 'vieja');
  await rechaza(almacen.guardar(programa(), uid), 'antes de dos horas');
  await almacen.cerrarCuenta(uid, 'nueva');
  await almacen.eliminarTodo(uid, 'nueva');
  assert.deepEqual(await almacen.listar(uid), []);
  await almacen.reabrirCuenta(uid, 'nueva');
});

/** Analiza como Ana con una API falsa que responde `estados` en orden. Da los tokens que se enviaron. */
async function analizarCon(estados, {invitado = false, renovable = true} = {}) {
  const auth = await vite.ssrLoadModule('/src/auth.js'), api = await vite.ssrLoadModule('/src/api.js');
  const usuario = conexion.auth.currentUser, real = globalThis.fetch, enviados = [];
  auth.fijarUsuario(invitado ? null : usuario);
  usuario.getIdToken = async renovar => {
    if (renovar && !renovable) throw new Error('sin red');
    return renovar ? 'nuevo' : 'viejo';
  };
  globalThis.fetch = async (_, {headers}) => {
    enviados.push(headers.Authorization);
    const status = estados.shift();
    return new Response(JSON.stringify(status === 200 ? {ok:true} : {error:'Tu sesión venció.'}), {status});
  };
  try {
    return {enviados, error:await api.analizar('', 'main.go').then(() => null, err => err.message)};
  } finally {
    globalThis.fetch = real;
    delete usuario.getIdToken;
  }
}

test('el análisis lleva el token, y un 401 se reintenta una sola vez con uno nuevo', async () => {
  assert.deepEqual(await analizarCon([200], {invitado:true}), {enviados:[undefined], error:null});
  assert.deepEqual(await analizarCon([200]), {enviados:['Bearer viejo'], error:null});
  assert.deepEqual(await analizarCon([401, 200]), {enviados:['Bearer viejo', 'Bearer nuevo'], error:null});
  assert.deepEqual(await analizarCon([401, 401]), {enviados:['Bearer viejo', 'Bearer nuevo'], error:'Tu sesión venció.'});
  // Sin token nuevo, repetir como invitado ocultaría que la sesión ya no sirve.
  assert.deepEqual(await analizarCon([401, 200], {renovable:false}), {enviados:['Bearer viejo'], error:'Tu sesión venció.'});
});
