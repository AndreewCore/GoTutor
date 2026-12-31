/** Pruebas del modelo del árbol y del SVG exportado: `pnpm test`. */
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {svgCompleto} from '../src/arbol/dibujo.js';
import {
  NIVEL, abiertosIniciales, ancestros, construccion, crearModelo, distribuir, finDeToken, recortar, recorrer, textoDe, tokenEn
} from '../src/arbol/modelo.js';

const tok = (tipo, valor, columna, linea = 1) => ({tipo, valor, linea, columna});
const nodo = (tipo, dato, desde, hasta, hijos = [], linea = 1) => ({tipo, dato, linea, columna:1, desde, hasta, hijos, error:null});

const CODIGO = 'total := 2 + 3 * x';
const TOKENS = [tok('ID', 'total', 1), tok('ASIGNA_CORTA', ':=', 7), tok('ENTERO', '2', 10), tok('MAS', '+', 12),
  tok('ENTERO', '3', 14), tok('POR', '*', 16), tok('ID', 'x', 18), tok('PUNTO_COMA', '\\n', 19)];
const AST = nodo('ShortVarDecl', ':=', 0, 6, [
  nodo('Ident', 'total', 0, 0),
  nodo('BinaryExpr', '+', 2, 6, [nodo('BasicLit', '2', 2, 2),
    nodo('BinaryExpr', '*', 4, 6, [nodo('BasicLit', '3', 4, 4), nodo('Ident', 'x', 6, 6)])])
]);
const nombre = n => `${n.tipo} ${n.dato}`;

test('cada token cuelga del nodo más pequeño que lo abarca, en el orden del código', () => {
  const m = crearModelo(AST, TOKENS);
  assert.deepEqual(m.nodos[0].hijos.map(h => nombre(m.nodos[h])), ['Ident total', 'ASIGNA_CORTA :=', 'BinaryExpr +']);
  assert.deepEqual(ancestros(m, m.deToken[5]).map(h => nombre(m.nodos[h])), ['BinaryExpr *', 'BinaryExpr +', 'ShortVarDecl :=']);
  // Un literal ya es su token: no se repite debajo.
  assert.equal(nombre(m.nodos[m.deToken[2]]), 'BasicLit 2');
  // El ';' final queda fuera del rango de la raíz.
  assert.equal(m.deToken[7], null);
});

test('con rangos cruzados, cada nombre va con su declaración', () => {
  // var a, b = 1, 2
  const tokens = ['var', 'a', ',', 'b', '=', '1', ',', '2'].map((v, i) => tok('T', v, i * 2 + 1));
  const m = crearModelo(nodo('Block', '', 0, 7, [
    nodo('VarDecl', 'a', 1, 5, [nodo('BasicLit', '1', 5, 5)]), nodo('VarDecl', 'b', 3, 7, [nodo('BasicLit', '2', 7, 7)])]), tokens);
  const padre = t => nombre(m.nodos[m.nodos[m.deToken[t]].padre]);
  assert.deepEqual([padre(0), padre(1), padre(3)], ['Block ', 'VarDecl a', 'VarDecl b']);
});

test('un nodo sin texto conserva su lugar entre los hermanos', () => {
  const tokens = ['for', ';', ';', '{', '}'].map((v, i) => tok('T', v, i + 1));
  const m = crearModelo(nodo('ForStmt', 'clásico', 0, 4, [
    nodo('Empty', '1', null, null), nodo('Empty', '2', null, null), nodo('Block', '', 3, 4)]), tokens);
  const hijos = m.nodos[0].hijos.map(h => m.nodos[h]);
  assert.deepEqual(hijos.filter(h => h.token === null).map(nombre), ['Empty 1', 'Empty 2', 'Block ']);
  const {orden, nace} = construccion(m);
  assert.equal(orden.length, 2);
  assert.ok(hijos.every(h => nace.has(h.id)));
});

test('la distribución no encima nodos y centra cada padre', () => {
  const m = crearModelo(AST, TOKENS);
  const {orden, pos, ancho} = distribuir(m, () => true);
  assert.equal(orden.length, m.nodos.length);
  const filas = new Map();
  for (const id of orden) {
    const p = pos.get(id);
    assert.equal(p.y, m.nodos[id].nivel * NIVEL);
    assert.ok(p.x - p.w / 2 >= -0.01 && p.x + p.w / 2 <= ancho + 0.01);
    if (!filas.has(p.y)) filas.set(p.y, []);
    filas.get(p.y).push(p);
  }
  for (const fila of filas.values()) {
    fila.sort((a, b) => a.x - b.x);
    for (let i = 1; i < fila.length; i++) assert.ok(fila[i - 1].x + fila[i - 1].w / 2 < fila[i].x - fila[i].w / 2);
  }
});

test('una rama plegada no ocupa lugar', () => {
  const m = crearModelo(AST, TOKENS);
  assert.deepEqual(distribuir(m, () => false).orden, [0]);
  const dentro = distribuir(m, () => true, m.nodos[0].hijos.at(-1));
  assert.equal(dentro.pos.get(dentro.orden[0]).y, 0);
});

test('los pasos van de las hojas a la raíz y los tokens aparecen al leerse', () => {
  const m = crearModelo(AST, TOKENS);
  const {orden, nace} = construccion(m);
  assert.deepEqual(orden.map(id => nombre(m.nodos[id])),
    ['Ident total', 'BasicLit 2', 'BasicLit 3', 'Ident x', 'BinaryExpr *', 'BinaryExpr +', 'ShortVarDecl :=']);
  for (const id of recorrer(m, 0)) {
    const {padre} = m.nodos[id];
    if (padre !== null) assert.ok(nace.get(id) <= nace.get(padre));
  }
  assert.equal(nace.get(m.deToken[5]), 3);
  // También funciona con una rama que no empieza en el primer token.
  assert.equal(construccion(m, m.nodos[0].hijos.at(-1)).orden.length, 5);
});

test('un árbol muy hondo o muy ancho no desborda la pila', () => {
  let hondo = nodo('Ident', 'x', 0, 0);
  for (let i = 0; i < 20000; i++) hondo = nodo('ParenExpr', '()', 0, 0, [hondo]);
  assert.equal(distribuir(crearModelo(hondo, [tok('ID', 'x', 1)]), () => true).orden.length, 20001);

  const tokens = Array.from({length:150000}, (_, i) => tok('ENTERO', '1', i * 2 + 1));
  const ancho = crearModelo(nodo('CompositeLit', '', 0, tokens.length - 1, tokens.map((_, i) => nodo('BasicLit', '1', i, i))), tokens);
  assert.equal(construccion(ancho).orden.length, tokens.length + 1);
  const d = distribuir(ancho, id => abiertosIniciales(ancho).has(id) || id === 0);
  assert.ok(svgCompleto(ancho, d, 'ancho', () => 'red').length > 1e6);
});

test('al empezar se ven pocos nodos, pero siempre los hijos de la raíz', () => {
  const m = crearModelo(AST, TOKENS);
  assert.equal(distribuir(m, id => abiertosIniciales(m).has(id)).orden.length, m.nodos.length);
  assert.deepEqual([...abiertosIniciales(m, 2)], [0]);
});

test('posición del cursor a token', () => {
  assert.equal(tokenEn(TOKENS, 1, 1), 0);
  assert.equal(tokenEn(TOKENS, 1, 6), 0);
  assert.equal(tokenEn(TOKENS, 1, 13), 3);
  // Al final de la línea está el ';' insertado, que no se ve: vale el último token escrito.
  assert.equal(tokenEn(TOKENS, 1, 19), 6);
  assert.equal(tokenEn(TOKENS, 2, 1), null);
  assert.equal(tokenEn([tok('ID', 'a', 5)], 1, 2), null);
  assert.equal(tokenEn([], 1, 1), null);
});

test('una cadena de varias líneas termina en su última línea', () => {
  const t = tok('CADENA', '`a\nbc`', 6);
  assert.deepEqual(finDeToken(t), {linea:2, columna:4});
  assert.equal(tokenEn([t], 2, 2), 0);
  assert.equal(textoDe('s := `a\nbc` + t', [t], 0, 0), '`a\nbc`');
  assert.equal(textoDe(CODIGO, TOKENS, 4, 7), '3 * x');
});

test('el SVG exportado escapa el código y no lleva caracteres que XML prohíbe', () => {
  const m = crearModelo(nodo('BasicLit', '"<a&b>\u0001\ud800"', 0, 0), [tok('CADENA', 'x', 1)]);
  const svg = svgCompleto(m, distribuir(m, () => true), 'a<b.go', () => 'red');
  assert.ok(svg.includes('&quot;&lt;a&amp;b&gt;��&quot;'));
  assert.ok(svg.includes('<title>a&lt;b.go</title>'));
});

test('recortar no parte un emoji', () => {
  assert.equal(recortar('😀😀😀', 2), '😀…');
  assert.equal(recortar('a\n\tb'), 'a b');
});
