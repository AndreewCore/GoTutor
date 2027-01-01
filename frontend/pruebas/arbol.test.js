/** Pruebas del modelo del árbol y del SVG exportado: `pnpm test`. */
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {svgCompleto} from '../src/arbol/dibujo.js';
import {
  ALTO, FILA, HUECO, abiertosIniciales, acortar, ancestros, cajasIniciales, construccion, crearModelo, distribuir, finDeToken, ocupaVariasLineas, recortar, recorrer, textoDe, tokenEn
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
  // La hoja guarda su código y su tipo de token, sea del AST o no.
  assert.deepEqual([m.deToken[2], m.deToken[3]].map(id => [m.nodos[id].lexema, m.nodos[id].tipoToken]), [['2', 'ENTERO'], ['+', 'MAS']]);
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
  // Las ramas se cruzan, pero los tokens se leen en el orden del código.
  const {pos} = distribuir(m, () => true);
  assert.deepEqual(tokens.map((_, t) => pos.get(m.deToken[t]).y), tokens.map((_, t) => t * FILA + ALTO / 2));
  const [a, b] = m.nodos.filter(n => n.tipo === 'VarDecl').map(n => pos.get(n.id));
  assert.deepEqual([a.y0, a.y1], [1, 5].map(t => t * FILA + ALTO / 2));
  assert.ok(b.y - a.y >= FILA && b.tronco > a.tronco, 'cada rama con su altura y su tronco');
  for (const plegada of m.nodos.filter(n => n.tipo === 'VarDecl')) {
    const d = distribuir(m, id => id !== plegada.id);
    const [p, q] = m.nodos.filter(n => n.tipo === 'VarDecl').map(n => d.pos.get(n.id));
    assert.ok(q.y - p.y >= FILA, 'separadas también con una plegada');
  }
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

test('los tokens van en una columna, uno por fila y en el orden del código', () => {
  const m = crearModelo(AST, TOKENS);
  const {orden, pos, ancho, alto, tipoX, anchoTipos} = distribuir(m, () => true);
  assert.equal(orden.length, m.nodos.length);
  const hojas = TOKENS.slice(0, 7).map((_, t) => pos.get(m.deToken[t]));
  assert.deepEqual(hojas.map(p => p.y), hojas.map((_, i) => i * FILA + ALTO / 2));
  assert.ok(hojas.every(p => p.x === hojas[0].x && p.x + p.w <= ancho));
  assert.equal(alto, 6 * FILA + ALTO);
  assert.ok(tipoX > ancho && anchoTipos > tipoX);
  for (const id of orden) {
    const n = m.nodos[id], p = pos.get(id);
    if (n.padre === null) continue;
    const padre = pos.get(n.padre);
    assert.ok(p.x >= padre.x + padre.w + HUECO, `${nombre(n)} a la derecha de su padre`);
  }
});

test('un padre queda entre sus hijos, pero cerca del primero si son muchos', () => {
  const m = crearModelo(AST, TOKENS);
  const {pos} = distribuir(m, () => true);
  const [primero, ultimo] = [m.nodos[0].hijos[0], m.nodos[0].hijos.at(-1)].map(h => pos.get(h).y);
  assert.equal(pos.get(0).y, (primero + ultimo) / 2);

  const tokens = Array.from({length:100}, (_, i) => tok('ENTERO', '1', i * 2 + 1));
  const largo = crearModelo(nodo('CompositeLit', '', 0, 99, tokens.map((_, i) => nodo('BasicLit', '1', i, i))), tokens);
  assert.ok(distribuir(largo, () => true).pos.get(0).y < 10 * FILA);
});

test("los ';' automáticos solo se dibujan si se piden", () => {
  const tokens = [tok('BREAK', 'break', 1), tok('PUNTO_COMA', '\\n', 6), tok('ID', 'x', 1, 2), tok('PUNTO_COMA', ';', 2, 2)];
  const m = crearModelo(nodo('Block', '', 0, 3), tokens);
  const textos = todos => distribuir(m, () => true, 0, todos).orden.slice(1).map(id => m.nodos[id].lexema);
  assert.deepEqual(textos(false), ['break', 'x', ';']);
  assert.deepEqual(textos(true), ['break', '\\n', 'x', ';']);
});

test('una rama plegada no ocupa lugar y muestra su dato', () => {
  const m = crearModelo(AST, TOKENS);
  const cerrado = distribuir(m, () => false);
  assert.deepEqual(cerrado.orden, [0]);
  assert.ok(cerrado.pos.get(0).w > distribuir(m, () => true).pos.get(0).w);
  const dentro = distribuir(m, () => true, m.nodos[0].hijos.at(-1));
  assert.equal(dentro.pos.get(dentro.orden[0]).x, 0);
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
  const abiertos = abiertosIniciales(ancho, {ancho:500, filas:20});
  const d = distribuir(ancho, id => abiertos.has(id));
  assert.ok(svgCompleto(ancho, d, 'ancho', () => 'red').length > 1e6);
});

test('al empezar se abre lo que cabe en el panel, y siempre la raíz', () => {
  const m = crearModelo(AST, TOKENS);
  const abre = (ancho, filas) => abiertosIniciales(m, {ancho, filas});
  const conHijos = m.nodos.filter(n => n.hijos.length).map(n => n.id);
  assert.deepEqual([...abre(1000, 20)].sort(), conHijos);
  assert.deepEqual([...abre(100, 20)], [0]);
  assert.deepEqual([...abre(1000, 3)], [0]);
  // Justo el ancho del árbol entero: alcanza, aunque plegado un nodo sea más ancho.
  assert.equal(abre(distribuir(m, () => true).ancho, 7).size, conHijos.length);
  const parcial = abre(1000, 5);
  assert.ok(distribuir(m, id => parcial.has(id)).alto <= 5 * FILA);
});

test('las cajas empiezan abiertas hasta un máximo de elementos y de niveles', () => {
  const m = crearModelo(AST, TOKENS);
  const conHijos = m.nodos.filter(n => n.hijos.length).map(n => n.id);
  assert.deepEqual([...cajasIniciales(m, {max:300, niveles:12})], conHijos);
  assert.deepEqual([...cajasIniciales(m, {max:2, niveles:12})], [0]);
  assert.equal(cajasIniciales(m, {max:300, niveles:2}).size, 2);
});

test('un nodo ocupa varias líneas según dónde termina su último token', () => {
  const tokens = [tok('ID', 'x', 1), tok('CADENA', '`a\nb`', 3), tok('PUNTO_COMA', '\\n', 3, 2)];
  assert.equal(ocupaVariasLineas({desde:0, hasta:0}, tokens), false);
  assert.equal(ocupaVariasLineas({desde:0, hasta:1}, tokens), true);
  assert.equal(ocupaVariasLineas({desde:null, hasta:null}, tokens), false);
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
  const m = crearModelo(nodo('BasicLit', '', 0, 0), [tok('CADENA', '"<a&b>\u0001\ud800"', 1)]);
  const svg = svgCompleto(m, distribuir(m, () => true), 'a<b.go', () => 'red');
  assert.ok(svg.includes('&quot;&lt;a&amp;b&gt;��&quot;'));
  assert.ok(svg.includes('<title>a&lt;b.go</title>'));
});

test('recortar no parte un emoji', () => {
  assert.equal(recortar('😀😀😀', 2), '😀…');
  assert.equal(recortar('a\n\tb'), 'a b');
  assert.equal(acortar('"a  b\n c"', 40), '"a  b\n c"');
  assert.equal(acortar('a  bcd', 4), 'a  …');
});
