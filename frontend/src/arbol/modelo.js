/**
 * El árbol que se dibuja: los nodos del sintáctico y, como hojas, los tokens.
 * Todo son funciones puras, sin DOM; las prueba pruebas/arbol.test.js.
 */

// Medidas en px con zoom 1. El texto va en una fuente monoespaciada de 12 px,
// que mide 0,6 em por carácter: así el ancho se calcula sin tocar el DOM.
export const ALTO = 42;
export const NIVEL = 84;
const CARACTER = 7.2;
const HUECO = 12;
const MAX_TEXTO = 20;

/** Recorta un texto para que quepa en un nodo, sin partir un emoji. */
export function recortar(s, max = MAX_TEXTO) {
  const c = [...s.replace(/\s+/g, ' ')];
  return c.length > max ? c.slice(0, max - 1).join('') + '…' : c.join('');
}

/**
 * Aplana el AST en una lista y cuelga cada token del nodo más pequeño que lo abarca.
 * Un nodo sin hijos que abarca un solo token ya es ese token: no se repite debajo.
 * Devuelve {nodos, tokens, deToken}: `deToken[i]` es el id del nodo que muestra el token i.
 */
export function crearModelo(ast, tokens) {
  const nodos = [];
  const agregar = (datos, padre) => {
    const n = {id:nodos.length, padre, nivel:padre === null ? 0 : nodos[padre].nivel + 1, hijos:[], token:null, ...datos};
    nodos.push(n);
    return n;
  };
  // Con una pila y no con recursión: el árbol puede tener mil niveles.
  const pila = [[ast, null]];
  while (pila.length) {
    const [a, padre] = pila.pop();
    const n = agregar({tipo:a.tipo, dato:a.dato, linea:a.linea, columna:a.columna, desde:a.desde, hasta:a.hasta, error:a.error}, padre);
    if (padre !== null) nodos[padre].hijos.push(n.id);
    for (let i = a.hijos.length - 1; i >= 0; i--) pila.push([a.hijos[i], n.id]);
  }

  const duenos = new Array(tokens.length).fill(null);
  const mejor = (n, m, t) => {
    // En `a, b int = 1, 2` los rangos de a y b se cruzan: cada nombre va con el nodo que empieza en él.
    if ((n.desde === t) !== (m.desde === t)) return n.desde === t;
    const dif = (n.hasta - n.desde) - (m.hasta - m.desde);
    return dif < 0 || (dif === 0 && n.nivel > m.nivel);
  };
  for (const n of nodos) {
    if (n.desde === null) continue;
    for (let t = n.desde; t <= n.hasta; t++) if (duenos[t] === null || mejor(n, duenos[t], t)) duenos[t] = n;
  }
  const deToken = duenos.map((d, t) => {
    if (!d) return null;
    if (!d.hijos.length && d.desde === d.hasta) return d.id;
    const {tipo, valor, linea, columna} = tokens[t];
    return agregar({tipo, dato:valor, linea, columna, desde:t, hasta:t, error:null, token:t}, d.id).id;
  });

  const sueltos = new Map();
  deToken.forEach(id => {
    if (id === null || nodos[id].token === null) return;
    const {padre} = nodos[id];
    if (!sueltos.has(padre)) sueltos.set(padre, []);
    sueltos.get(padre).push(id);
  });
  for (const [padre, ids] of sueltos) {
    // Un nodo sin texto (una parte opcional omitida) se queda junto a su hermano anterior.
    let clave = nodos[padre].desde;
    const claves = new Map(nodos[padre].hijos.map(h => [h, clave = nodos[h].desde ?? clave]));
    ids.forEach(h => claves.set(h, nodos[h].desde));
    nodos[padre].hijos = [...claves.keys()].sort((a, b) => claves.get(a) - claves.get(b));
  }
  return {nodos, tokens, deToken};
}

/** Ids desde `id` hasta la raíz, sin incluir `id`. */
export function ancestros(modelo, id) {
  const r = [];
  for (let p = modelo.nodos[id].padre; p !== null; p = modelo.nodos[p].padre) r.push(p);
  return r;
}

/** Ids del subárbol de `raiz` en preorden, bajando solo por los nodos que `abierto` acepta. */
export function recorrer(modelo, raiz, abierto = () => true) {
  const r = [], pila = [raiz];
  while (pila.length) {
    const id = pila.pop();
    r.push(id);
    if (!abierto(id)) continue;
    const {hijos} = modelo.nodos[id];
    for (let i = hijos.length - 1; i >= 0; i--) pila.push(hijos[i]);
  }
  return r;
}

/** Nodos abiertos al empezar: por niveles, mientras se vean pocos a la vez. */
export function abiertosIniciales(modelo, max = 40) {
  const abiertos = new Set();
  let visibles = 1;
  const cola = [0];
  for (let i = 0; i < cola.length; i++) {
    const {id, hijos} = modelo.nodos[cola[i]];
    if (!hijos.length || (id !== 0 && visibles + hijos.length > max)) continue;
    abiertos.add(id);
    visibles += hijos.length;
    cola.push(...hijos.slice(0, max));
  }
  return abiertos;
}

/** Textos de un nodo (tipo y dato recortados) y el ancho que necesitan. */
export function etiqueta(n) {
  const tipo = recortar(n.tipo), dato = recortar(n.dato);
  return {tipo, dato, ancho:Math.max(44, Math.max([...tipo].length, [...dato].length) * CARACTER + 20)};
}

/**
 * Posición de cada nodo visible, con la raíz arriba.
 * Devuelve {orden, pos, ancho, alto}; `pos` va de id a {x, y, w}, con x en el centro.
 */
export function distribuir(modelo, abierto, raiz = 0) {
  const {nodos} = modelo;
  const orden = recorrer(modelo, raiz, abierto);
  const hijosDe = id => abierto(id) ? nodos[id].hijos : [];
  const pos = new Map(), total = new Map(), bloque = new Map();
  for (let i = orden.length - 1; i >= 0; i--) {
    const id = orden[i], hijos = hijosDe(id);
    const w = etiqueta(nodos[id]).ancho;
    let b = hijos.length ? (hijos.length - 1) * HUECO : 0;
    for (const h of hijos) b += total.get(h);
    pos.set(id, {x:0, y:(nodos[id].nivel - nodos[raiz].nivel) * NIVEL, w});
    bloque.set(id, b);
    total.set(id, Math.max(w, b));
  }
  const izquierda = new Map([[raiz, 0]]);
  let hondo = 0;
  for (const id of orden) {
    let x = izquierda.get(id) + (total.get(id) - bloque.get(id)) / 2;
    for (const h of hijosDe(id)) { izquierda.set(h, x); x += total.get(h) + HUECO; }
    pos.get(id).x = izquierda.get(id) + total.get(id) / 2;
    hondo = Math.max(hondo, pos.get(id).y);
  }
  return {orden, pos, ancho:total.get(raiz), alto:hondo + ALTO};
}

/**
 * Pasos de la construcción de `raiz`: sus nodos de las hojas hacia arriba, cada
 * uno cuando ya están sus hijos. Es un recorrido para enseñar, no la traza de PLY,
 * que crea algunos nodos auxiliares más tarde. `nace` dice en qué paso aparece cada id.
 */
export function construccion(modelo, raiz = 0) {
  const {nodos} = modelo;
  const pre = recorrer(modelo, raiz);
  // Preorden visitando los hijos al revés y luego invertido = postorden.
  const pila = [raiz], post = [];
  while (pila.length) { const id = pila.pop(); post.push(id); for (const h of nodos[id].hijos) pila.push(h); }
  const orden = post.reverse().filter(id => nodos[id].token === null && nodos[id].desde !== null);
  const nace = new Map(orden.map((id, i) => [id, i]));
  // Un token aparece con el primer nodo que llega hasta él, y un nodo sin texto, con su padre.
  const leido = [];
  orden.forEach((id, i) => { for (let t = leido.length; t <= nodos[id].hasta; t++) leido.push(i); });
  for (const id of pre) {
    if (nodos[id].token !== null) nace.set(id, leido[nodos[id].token]);
    else if (nodos[id].desde === null) nace.set(id, nace.get(nodos[id].padre));
  }
  return {orden, nace};
}

/** Línea y columna donde termina un token; el ';' que inserta el lexer no ocupa lugar. */
export function finDeToken(t) {
  if (t.tipo === 'PUNTO_COMA' && t.valor !== ';') return {linea:t.linea, columna:t.columna};
  const partes = t.valor.split('\n');
  return {linea:t.linea + partes.length - 1, columna:partes.length > 1 ? partes.at(-1).length + 1 : t.columna + t.valor.length};
}

/** Compara dos posiciones del código. */
export const comparar = (a, b) => a.linea - b.linea || a.columna - b.columna;

/** Índice del token que toca esa posición del código, o null si cae en un espacio o comentario. */
export function tokenEn(tokens, linea, columna) {
  const p = {linea, columna};
  let a = 0, b = tokens.length;
  while (a < b) { const m = (a + b) >> 1; if (comparar(tokens[m], p) <= 0) a = m + 1; else b = m; }
  // El último que empieza antes puede ser un ';' insertado, que no se ve: vale el anterior.
  for (let i = a - 1; i >= Math.max(0, a - 2); i--) {
    const fin = finDeToken(tokens[i]);
    if (comparar(fin, tokens[i]) === 0) continue;
    return comparar(p, fin) <= 0 ? i : null;
  }
  return null;
}

/** El trozo de código que va del token `desde` al token `hasta`. */
export function textoDe(code, tokens, desde, hasta) {
  const lineas = code.split('\n');
  const ini = tokens[desde], fin = finDeToken(tokens[hasta]);
  if (ini.linea === fin.linea) return lineas[ini.linea - 1].slice(ini.columna - 1, fin.columna - 1);
  return [lineas[ini.linea - 1].slice(ini.columna - 1), ...lineas.slice(ini.linea, fin.linea - 1), lineas[fin.linea - 1].slice(0, fin.columna - 1)].join('\n');
}
