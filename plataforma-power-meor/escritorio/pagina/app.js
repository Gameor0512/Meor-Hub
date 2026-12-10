// Pantalla de carga de la app de escritorio. La app (Rust) indica un error con
// #error=<texto> en la dirección; Reintentar le pide volver a arrancar el servidor.
(function () {
  var cuerpo = document.body;
  var detalle = document.getElementById("detalle");
  var nota = document.getElementById("nota");
  var espera = null;

  function esperarNota() {
    nota.hidden = true;
    clearTimeout(espera);
    espera = setTimeout(function () { nota.hidden = false; }, 8000);
  }

  function revisar() {
    var h = location.hash;
    if (h.indexOf("#error=") === 0) {
      var texto;
      try { texto = decodeURIComponent(h.slice(7)); } catch (e) { texto = h.slice(7); }
      detalle.textContent = texto;
      cuerpo.className = "error";
      document.getElementById("reintentar").focus();
    } else {
      cuerpo.className = "";
      esperarNota();
    }
  }

  document.getElementById("reintentar").addEventListener("click", function () {
    history.replaceState(null, "", location.pathname);
    revisar();
    window.__TAURI__.core.invoke("reintentar");
  });
  window.addEventListener("hashchange", revisar);
  revisar();
})();
