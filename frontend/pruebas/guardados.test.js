/** Cola, recarga y conflictos de datos/guardados.js, con un almacén falso. */
import assert from 'node:assert/strict';
import {beforeEach, test} from 'node:test';
import {comprobar, diferencias} from '../src/datos/conflicto.js';
import * as G from '../src/datos/guardados.js';

// Los avisos se dibujan en la página; aquí solo estorban.
globalThis.document = {createElement:() => ({setAttribute() {}, remove() {}}), querySelectorAll:() => [], body:{appendChild() {}}};
console.error = () => {};

const programa = (cambios = {}) => ({id:'s-1', name:'Uno', files:[{name:'main.go', code:'a'}], notes:'', created:1, updated:1, ...cambios});

/** Almacén en memoria; `fallar` y `pausa` simulan la red. */
function almacenFalso(...programas) {
  const a = {
    datos:new Map(programas.map(p => [p.id, structuredClone(p)])), fallar:false, pausa:null, llamadas:[],
    async listar() { const foto = structuredClone([...a.datos.values()]); await a.pausa; if (a.fallar) throw new Error('sin red'); return foto; },
    async guardar(p) { if (a.fallar) throw new Error('sin red'); a.llamadas.push('guardar'); a.datos.set(p.id, structuredClone(p)); },
    async actualizar(id, cambios, base) {
      if (a.fallar) throw new Error('sin red');
      comprobar(a.datos.get(id), base, cambios);
      a.llamadas.push(Object.keys(cambios).sort().join());
      Object.assign(a.datos.get(id), structuredClone(cambios));
    },
    async eliminar(id) { if (a.fallar) throw new Error('sin red'); a.datos.delete(id); }
  };
  return a;
}

let a;
beforeEach(async () => {
  a = almacenFalso(programa());
  await G.usarAlmacen(a, 'ana');
});

test('solo se envían los campos que cambiaron', async () => {
  assert.equal(await G.actualizar('s-1', {notes:'n'}), true);
  assert.equal(await G.actualizar('s-1', {notes:'n'}), true);
  assert.deepEqual(a.llamadas, ['notes']);
});

test('unas notas viejas no devuelven el código anterior', async () => {
  a.datos.get('s-1').files = [{name:'main.go', code:'de otra pestaña'}];
  assert.equal(await G.actualizar('s-1', {notes:'n'}), true);
  assert.equal(a.datos.get('s-1').files[0].code, 'de otra pestaña');
  assert.equal(await G.actualizar('s-1', {files:[{name:'main.go', code:'mío'}]}), false);
  assert.equal(a.datos.get('s-1').files[0].code, 'de otra pestaña');
});

test('un cambio que falla sigue marcado y se envía al reintentar', async () => {
  a.fallar = true;
  assert.equal(await G.actualizar('s-1', {notes:'n'}), false);
  assert.equal(G.falloAlGuardar('s-1'), true);
  assert.equal(G.hayPendientes(), true);
  a.fallar = false;
  assert.equal(await G.actualizar('s-1', {notes:'n'}), true);
  assert.equal(G.falloAlGuardar('s-1'), false);
  assert.equal(G.hayPendientes(), false);
  assert.equal(a.datos.get('s-1').notes, 'n');
});

test('un programa nuevo que no se guardó se crea al reintentar y sobrevive a una recarga', async () => {
  a.fallar = true;
  assert.equal(await G.crear(programa({id:'s-2'})), false);
  a.fallar = false;
  await G.cargar();
  assert.deepEqual(G.todos().map(p => p.id), ['s-1', 's-2']);
  assert.equal(await G.actualizar('s-2', {notes:'n'}), true);
  assert.equal(a.datos.get('s-2').notes, 'n');
});

test('los cambios hechos durante una lectura no se pierden ni reviven', async () => {
  a.datos.set('s-2', programa({id:'s-2'}));
  await G.cargar();
  let seguir;
  a.pausa = new Promise(r => { seguir = r; });
  const lectura = G.cargar();
  G.eliminar('s-2');
  G.crear(programa({id:'s-3'}));
  const hecho = G.actualizar('s-1', {notes:'durante'});
  seguir();
  await Promise.all([lectura, hecho]);
  assert.deepEqual(G.todos().map(p => [p.id, p.notes]), [['s-1', 'durante'], ['s-3', '']]);
  assert.deepEqual([...a.datos.keys()], ['s-1', 's-3']);
});

test('una recarga con código nuevo no se deshace al guardar notas pendientes', async () => {
  a.datos.get('s-1').files = [{name:'main.go', code:'remoto'}];
  const lectura = G.cargar();
  await Promise.all([lectura, G.actualizar('s-1', {notes:'n'})]);
  assert.equal(a.datos.get('s-1').files[0].code, 'remoto');
  await G.cargar();
  assert.equal(G.buscar('s-1').files[0].code, 'remoto');
});

test('al cambiar de cuenta, lo pendiente llega a la cuenta anterior y no a la nueva', async () => {
  const b = almacenFalso();
  const pendiente = G.actualizar('s-1', {notes:'de ana'});
  await G.usarAlmacen(b, 'beto');
  assert.equal(await pendiente, true);
  assert.equal(a.datos.get('s-1').notes, 'de ana');
  assert.deepEqual([G.todos(), b.datos.size, G.cuenta()], [[], 0, 'beto']);
});

test('un fallo de lectura se distingue de una cuenta vacía', async () => {
  a.fallar = true;
  await G.cargar();
  assert.equal(G.errorDeCarga(), 'sin red');
  a.fallar = false;
  await G.cargar();
  assert.equal(G.errorDeCarga(), null);
});

test('el orden de las claves no cuenta como cambio', () => {
  assert.deepEqual(diferencias({files:[{name:'a', code:'b'}]}, {files:[{code:'b', name:'a'}]}), {});
});

test('editar durante una recarga no tapa el cambio ajeno de las mismas notas', async () => {
  a.datos.get('s-1').notes = 'de otro dispositivo';
  const lectura = G.cargar();
  assert.equal(await G.actualizar('s-1', {notes:'mías'}), false);
  await lectura;
  assert.equal(a.datos.get('s-1').notes, 'de otro dispositivo');
  assert.equal(G.buscar('s-1').notes, 'mías');
});

test('guardar un programa que otro dispositivo eliminó es un fallo, aunque se recargue antes', async () => {
  a.datos.delete('s-1');
  const lectura = G.cargar();
  assert.equal(await G.actualizar('s-1', {notes:'n'}), false);
  await lectura;
  assert.equal(G.buscar('s-1').notes, 'n');
});

test('sincronizado dice si todo quedó guardado', async () => {
  assert.equal(await G.sincronizado(), true);
  a.fallar = true;
  G.actualizar('s-1', {notes:'n'});
  assert.equal(await G.sincronizado(), false);
  a.fallar = false;
  G.actualizar('s-1', {notes:'n'});
  assert.equal(await G.sincronizado(), true);
  let seguir;
  a.pausa = new Promise(r => { seguir = r; });
  const lectura = G.cargar();
  G.actualizar('s-1', {notes:'otra'});
  assert.equal(await G.sincronizado(20), false);
  seguir();
  await lectura;
  assert.equal(await G.sincronizado(), true);
});

test('si no se pudo eliminar, el programa vuelve al recargar', async () => {
  a.fallar = true;
  assert.equal(await G.eliminar('s-1'), false);
  assert.deepEqual(G.todos(), []);
  a.fallar = false;
  await G.cargar();
  assert.deepEqual(G.todos().map(p => p.id), ['s-1']);
});
