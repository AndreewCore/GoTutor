/**
 * El árbol que se dibuja: los nodos del sintáctico y, como hojas, los tokens.
 * Todo son funciones puras, sin DOM; las prueba pruebas/arbol.test.js.
 */

// Medidas en px con zoom 1. El texto va en una fuente monoespaciada de 13 px,
// que mide 0,6 em por carácter: así el ancho se calcula sin tocar el DOM.
export const ALTO = 24;
export const FILA = 28;
export const HUECO = 16;
const CARACTER = 7.8;
const MAX_TEXTO = 20;
// Filas que un padre puede bajar respecto a su primer hijo: en una función larga,
// centrarlo lo dejaría lejos de donde empieza su código.
const BAJADA = 7;
// Entre los troncos de hermanos cuyas ramas se cruzan; a partir de MAX_TRONCOS se repiten.
const TRONCO = 8, MAX_TRONCOS = 8;

/** Deja un texto en `max` caracteres, sin partir un emoji ni tocar sus espacios. */
export function acortar(s, max) {
  const c = [...s];
  return c.length > max ? c.slice(0, max - 1).join('') + '…' : s;
}

/** Como `acortar`, pero en una sola línea, para que quepa en un nodo. */
export const recortar = (s, max = MAX_TEXTO) => acortar(s.replace(/\s+/g, ' '), max);

/**
 * Aplana el AST en una lista y cuelga cada token del nodo más pequeño que lo abarca.
 * Un nodo sin hijos que abarca un solo token ya es ese token: no se repite debajo.
 * Devuelve {nodos, tokens, deToken}: `deToken[i]` es el id del nodo que muestra el token i.
 * Las hojas llevan `lexema` y `tipoToken`; `auto` marca los ';' que inserta el lexer.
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
    const {tipo, valor, linea, columna} = tokens[t];
    const hoja = {lexema:valor, tipoToken:tipo};
    if (!d.hijos.length && d.desde === d.hasta) return Object.assign(d, hoja).id;
    return agregar({tipo, dato:valor, linea, columna, desde:t, hasta:t, error:null, token:t, auto:esAutomatico(tokens[t]), ...hoja}, d.id).id;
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

/** Hijos que se dibujan de un nodo: sin `todos`, se omiten los ';' que el alumno no escribió. */
export function hijosVisibles(modelo, id, todos) {
  const {hijos} = modelo.nodos[id];
  return todos ? hijos : hijos.filter(h => !modelo.nodos[h].auto);
}

/** Ids del subárbol de `raiz` en preorden, bajando solo por los nodos que `abierto` acepta. */
export function recorrer(modelo, raiz, abierto = () => true, todos = true) {
  const r = [], pila = [raiz];
  while (pila.length) {
    const id = pila.pop();
    r.push(id);
    if (!abierto(id)) continue;
    const hijos = hijosVisibles(modelo, id, todos);
    for (let i = hijos.length - 1; i >= 0; i--) pila.push(hijos[i]);
  }
  return r;
}

/**
 * Texto de un nodo y el ancho que necesita. Una hoja muestra su código; un nodo, su
 * tipo, y plegado también el dato, que abierto ya se lee en sus tokens.
 */
export function etiqueta(n, abierto) {
  if (n.lexema !== undefined) {
    const tipo = recortar(n.lexema);
    return {tipo, dato:'', ancho:[...tipo].length * CARACTER + 14};
  }
  const tipo = recortar(n.tipo), dato = abierto ? '' : recortar(n.dato);
  const letras = [...tipo].length + (dato ? [...dato].length + 1 : 0);
  // A la derecha va el botón de plegar.
  return {tipo, dato, ancho:letras * CARACTER + (n.hijos.length ? 22 : 16)};
}

/**
 * Nodos abiertos al empezar: por niveles, mientras el árbol quepa sin desplazarlo en
 * `ancho` px y `filas`. La raíz se abre siempre.
 */
export function abiertosIniciales(modelo, {ancho, filas, todos = false}) {
  const {nodos} = modelo;
  const hijos = id => hijosVisibles(modelo, id, todos);
  let abiertos = new Set([0]), ocupadas = hijos(0).length;
  const cabe = a => distribuir(modelo, id => a.has(id), 0, todos).ancho <= ancho;
  const cola = [...hijos(0)];
  for (let i = 0; i < cola.length && ocupadas < filas; i++) {
    const id = cola[i], n = nodos[id], suyos = hijos(id);
    if (!suyos.length || abiertos.has(id) || ocupadas + suyos.length - 1 > filas) continue;
    let nuevos = new Set([...abiertos, id]);
    if (!cabe(nuevos)) {
      // Un nodo plegado lleva también su dato: a veces la rama solo cabe abierta del todo.
      if (ocupadas + n.hasta - n.desde > filas) continue;
      const rama = recorrer(modelo, id, () => true, todos);
      nuevos = new Set([...abiertos, ...rama.filter(h => nodos[h].hijos.length)]);
      const hojas = rama.filter(h => !nodos[h].hijos.length).length;
      if (ocupadas + hojas - 1 > filas || !cabe(nuevos)) continue;
      ocupadas += hojas - 1;
    } else {
      ocupadas += suyos.length - 1;
      cola.push(...suyos);
    }
    abiertos = nuevos;
  }
  return abiertos;
}

/** Dice si el código de un nodo ocupa más de una línea. */
export function ocupaVariasLineas(n, tokens) {
  return n.desde !== null && tokens[n.desde].linea < finDeToken(tokens[n.hasta]).linea;
}

/** Cajas abiertas al empezar: por niveles, hasta `max` elementos y `niveles` de hondo. */
export function cajasIniciales(modelo, {max, niveles, todos = false}) {
  const abiertas = new Set(), cola = [0];
  let visibles = 1;
  for (let i = 0; i < cola.length; i++) {
    const n = modelo.nodos[cola[i]], hijos = hijosVisibles(modelo, n.id, todos);
    if (!hijos.length || (n.id !== 0 && (visibles + hijos.length > max || n.nivel >= niveles))) continue;
    abiertas.add(n.id);
    visibles += hijos.length;
    for (const h of hijos) if (modelo.nodos[h].hijos.length) cola.push(h);
  }
  return abiertas;
}

/** Grupos de hermanos cuyos rangos se cruzan, como a y b en `var a, b = 1, 2`. */
function cruces(modelo, hermanos) {
  const grupos = [];
  let hasta = -1, grupo = [];
  for (const h of hermanos) {
    const n = modelo.nodos[h];
    if (!n.hijos.length) continue;
    if (n.desde > hasta) grupos.push(grupo = []);
    grupo.push(h);
    hasta = Math.max(hasta, n.hasta);
  }
  return grupos.filter(g => g.length > 1);
}

/**
 * Posición de cada nodo visible, con la raíz a la izquierda y los tokens en una
 * columna a la derecha, uno por fila y en el orden del código.
 * Devuelve {orden, pos, hijos, ancho, alto, tipoX, anchoTipos}: `pos` va de id a
 * {x, y, w}, con x en el borde izquierdo e y en el centro, `tronco`, la x de la línea vertical hacia
 * sus hijos y, en los abiertos, `y0` e `y1`, las alturas de su primer y último hijo; `hijos`, de cada nodo
 * abierto a los que se dibujan. `tipoX` es donde va el tipo de cada token.
 */
export function distribuir(modelo, abierto, raiz = 0, todos = false) {
  const {nodos} = modelo;
  const orden = recorrer(modelo, raiz, abierto, todos);
  const pos = new Map(), hijos = new Map(), hojas = [], cruce = new Map();
  const filas = [];
  let derecha = 0, hoja = 0, tipo = 0, clave = 0;
  for (const id of orden) {
    const n = nodos[id], suyos = abierto(id) ? hijosVisibles(modelo, id, todos) : [];
    const p = {x:0, y:0, w:etiqueta(n, suyos.length > 0).ancho};
    pos.set(id, p);
    if (suyos.length) {
      hijos.set(id, suyos);
      for (const grupo of cruces(modelo, suyos)) {
        const anchos = grupo.map(h => etiqueta(nodos[h], abierto(h)).ancho);
        const cual = {ancho:Math.max(...anchos), total:Math.min(grupo.length, MAX_TRONCOS)};
        grupo.forEach((h, i) => cruce.set(h, {...cual, i:i % MAX_TRONCOS}));
      }
    } else {
      // Un nodo sin texto propio (una parte omitida, o un tipo que comparten dos nombres) va tras el anterior.
      if (n.lexema !== undefined || n.hijos.length) clave = n.desde;
      filas.push({p, clave});
    }
    if (id !== raiz && n.lexema === undefined) p.x = pos.get(n.padre).xHijos;
    p.tronco = p.x + p.w + HUECO - 6;
    p.xHijos = p.x + p.w + HUECO;
    if (n.lexema !== undefined) {
      hojas.push(p);
      hoja = Math.max(hoja, p.w);
      tipo = Math.max(tipo, n.tipoToken.length * CARACTER);
      continue;
    }
    derecha = Math.max(derecha, p.x + p.w);
    const c = cruce.get(id);
    if (!c) continue;
    // Troncos e hijos a la derecha de todo el grupo: así ninguna rama pasa por encima de otra.
    p.tronco = p.x + c.ancho + 6 + c.i * TRONCO;
    p.xHijos = p.x + c.ancho + 12 + c.total * TRONCO;
    derecha = Math.max(derecha, p.xHijos - HUECO);
  }
  const columna = derecha ? derecha + HUECO : 0;
  hojas.forEach(p => { p.x = columna; });
  // En `var a, b = 1, 2` las ramas de a y b se cruzan: el orden de las filas lo da el código.
  filas.sort((a, b) => a.clave - b.clave).forEach(({p}, i) => { p.y = i * FILA + ALTO / 2; });
  for (let i = orden.length - 1; i >= 0; i--) {
    const suyos = hijos.get(orden[i]);
    if (!suyos) continue;
    const p = pos.get(orden[i]);
    p.y0 = Infinity;
    p.y1 = -Infinity;
    // Si las ramas se cruzan, dos hermanos podrían caer a la misma altura.
    let previo = null;
    for (const h of suyos) {
      if (cruce.has(h) && previo !== null) pos.get(h).y = Math.max(pos.get(h).y, previo + FILA);
      if (nodos[h].hijos.length) previo = pos.get(h).y;
    }
    for (const h of suyos) { const {y} = pos.get(h); p.y0 = Math.min(p.y0, y); p.y1 = Math.max(p.y1, y); }
    p.y = Math.min((p.y0 + p.y1) / 2, p.y0 + BAJADA * FILA);
  }
  const ancho = hojas.length ? columna + hoja : derecha;
  return {orden, pos, hijos, ancho, alto:filas.length * FILA - FILA + ALTO, tipoX:ancho + 8, anchoTipos:hojas.length ? ancho + 8 + tipo : ancho};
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

/** Dice si un token es un ';' que insertó el lexer y no está en el código. */
const esAutomatico = t => t.tipo === 'PUNTO_COMA' && t.valor !== ';';

/** Línea y columna donde termina un token; el ';' que inserta el lexer no ocupa lugar. */
export function finDeToken(t) {
  if (esAutomatico(t)) return {linea:t.linea, columna:t.columna};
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
