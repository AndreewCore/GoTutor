/** Vista Aviso de privacidad. Si cambia qué se guarda o adónde se envía, cambia también este texto. */

/** Fecha de la última revisión del texto. */
const ACTUALIZADO = '1 de enero de 2027';

/** HTML de la vista. */
export const viewPrivacidad = () => `<div class="page"><article class="texto">
  <h1>Aviso de privacidad</h1>
  <p>Actualizado el ${ACTUALIZADO}. GoTutor es un proyecto educativo personal de <a href="https://github.com/AndreewCore">AndreewCore</a>. No tiene publicidad ni vende datos.</p>

  <h2>Sin iniciar sesión</h2>
  <p>Tus programas, tus notas, el borrador, tu trabajo en los retos del curso y el tema elegido se guardan solo en este navegador. Se borran si eliminas los datos del sitio.</p>

  <h2>Con tu cuenta de Google</h2>
  <p>Al entrar, Google entrega tu nombre, tu correo, la dirección de tu foto y un identificador. GoTutor no ve tu contraseña ni accede a tu Gmail, tu Drive u otros servicios. En tu cuenta se guardan:</p>
  <ul>
    <li>esos datos, con las fechas de creación y de último ingreso;</li>
    <li>los programas que guardas, con sus nombres, notas y fechas;</li>
    <li>los retos del curso que apruebas y los ejemplos con error de la documentación que analizas, con la fecha de cada uno. El código con el que resuelves un reto no se guarda.</li>
  </ul>
  <p>Se usan solo para que encuentres tus programas y tu progreso en cualquier dispositivo y para limitar el abuso del servicio. El borrador de Análisis libre y tu trabajo en los retos no se suben, y se quedan en el navegador aunque cierres la sesión: borra los datos del sitio si usas un equipo compartido.</p>

  <h2>Al analizar un programa o resolver un reto</h2>
  <p>El código y el nombre del archivo se envían al servidor de GoTutor, que los analiza como texto y los descarta, junto con el resultado, al responder. Con sesión se envía además una credencial temporal de Firebase, que el servidor comprueba y no guarda. Si con tu cuenta apruebas un reto o analizas un ejemplo de la documentación, el servidor lo anota en ella. Para limitar las peticiones, el servidor cuenta en memoria las de cada dirección IP y de cada cuenta. El proveedor donde se publique el sitio puede llevar su propio registro de conexiones.</p>
  <p>Si ejecutas GoTutor en tu computadora con <code>python app.py</code>, cada análisis, salvo los de los retos, deja allí un registro con los tokens, el árbol y los símbolos, en <code>backend/logs/</code>.</p>

  <h2>Quién más interviene</h2>
  <ul>
    <li><b>Firebase, de Google,</b> guarda las cuentas, los programas y el progreso en sus servidores, que pueden estar fuera de tu país. También registra la dirección IP al iniciar sesión. Más en <a href="https://firebase.google.com/support/privacy" target="_blank" rel="noopener">Privacidad en Firebase</a>.</li>
    <li><b>Google Fonts</b> entrega las tipografías de la página, también sin sesión, y recibe tu dirección IP.</li>
  </ul>

  <h2>Tus datos son tuyos</h2>
  <p>Desde el menú de tu perfil puedes descargarlos en un archivo JSON o eliminar tu cuenta. Al eliminarla se borran tus programas, tu progreso y tu cuenta de GoTutor, y solo queda una marca con el identificador de la cuenta, la fecha y un código al azar de esa operación, para rechazar lo que otro dispositivo intente guardar después; Google puede tardar un tiempo en quitarlos de sus copias de respaldo. Si no la eliminas, se conservan mientras GoTutor exista. Puedes corregir tu nombre y tu foto en tu cuenta de Google.</p>

  <h2>Preguntas</h2>
  <p>Escribe en <a href="https://github.com/AndreewCore/GoTutor/issues" target="_blank" rel="noopener">los issues de GoTutor en GitHub</a>. Son públicos: no incluyas datos personales.</p>
</article></div>`;
