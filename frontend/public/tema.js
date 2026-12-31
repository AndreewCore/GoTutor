/**
 * Tema claro u oscuro. Es un script clásico aparte, y no un módulo de src/, porque
 * debe correr antes del primer dibujo para que no haya destello, y la CSP prohíbe
 * el código en línea. Expone `window.tema`, que usa el selector de la barra.
 */
(() => {
  const CLAVE = 'gotutor.tema';
  const sistema = matchMedia('(prefers-color-scheme: dark)');

  /** Preferencia guardada: 'auto' si no hay, si es desconocida o si el navegador no deja leerla. */
  const leer = () => {
    try {
      const v = localStorage.getItem(CLAVE);
      return v === 'claro' || v === 'oscuro' ? v : 'auto';
    } catch { return 'auto'; }
  };

  let preferencia = leer();

  /** Pone en <html> el tema que toca; en automático, el del sistema. */
  const aplicar = () => {
    document.documentElement.dataset.tema = preferencia === 'auto' ? (sistema.matches ? 'oscuro' : 'claro') : preferencia;
  };

  aplicar();
  sistema.addEventListener('change', aplicar);
  // `key` es null cuando otra pestaña vacía todo el almacenamiento.
  window.addEventListener('storage', ev => {
    if (ev.key !== CLAVE && ev.key !== null) return;
    preferencia = leer();
    aplicar();
    window.dispatchEvent(new Event('gotutor:tema'));
  });

  window.tema = {
    get preferencia() { return preferencia; },
    /** Cambia el tema y lo recuerda; sin almacenamiento, dura lo que la página. */
    elegir(nueva) {
      preferencia = nueva;
      aplicar();
      try { localStorage.setItem(CLAVE, nueva); } catch {}
    }
  };
})();
