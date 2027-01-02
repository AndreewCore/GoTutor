/** Pruebas del almacenamiento del navegador cuando deja de aceptar escrituras. */
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {get, set} from '../src/datos/local.js';

test('con el almacenamiento lleno manda lo último que se escribió, no lo último que cupo', () => {
  const datos = new Map();
  let lleno = false;
  globalThis.localStorage = {
    getItem:k => datos.get(k) ?? null,
    setItem:(k, v) => { if (lleno) throw new Error('QuotaExceededError'); datos.set(k, v); }
  };
  set('a', 1);
  lleno = true;
  set('a', 2);
  assert.equal(get('a', null), 2);
  lleno = false;
  set('a', 3);
  // Si volvió a caber, también vale lo que escriba otra pestaña.
  datos.set('a', '4');
  assert.equal(get('a', null), 4);
  assert.equal(get('no-existe', 'x'), 'x');
  delete globalThis.localStorage;
});
