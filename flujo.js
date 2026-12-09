// Animación paso a paso: cómo se bajan los adjuntos con "Documentos de proveedores".
// Se monta sola en cualquier elemento con data-flujo.
(function () {
  const css = `
.fl{position:relative;width:100%;max-width:560px;justify-self:center;background:#fff;color:#22263e;border-radius:20px;overflow:hidden;box-shadow:0 30px 70px -20px rgba(0,0,0,.55);font:14px/1.45 Lato,system-ui,sans-serif}
.fl-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:14px 18px;background:#1a1d31;color:#fff}
.fl-head b{font:700 15px Outfit,sans-serif}
.fl-count{font:600 12px Outfit,sans-serif;color:#9ea2b5}
.fl-stage{position:relative;height:250px;background:#f4f4f5;overflow:hidden}
.fl-scene{position:absolute;inset:0;display:grid;place-items:center;padding:18px;opacity:0;transform:translateY(10px);transition:opacity .45s,transform .45s;pointer-events:none}
.fl-scene.on{opacity:1;transform:none}
.fl-cap{padding:14px 18px 6px;min-height:92px}
.fl-who{display:inline-flex;align-items:center;gap:6px;font:700 11px Lato,sans-serif;letter-spacing:.08em;text-transform:uppercase;padding:4px 10px;border-radius:999px;margin-bottom:6px}
.fl-who.tu{background:#e0e1e2;color:#22263e}.fl-who.prog{background:#d8efcf;color:#2f5f1c}.fl-who.boton{background:#ffcc03;color:#22263e}
.fl-cap h4{margin:0;font:600 18px/1.2 Outfit,sans-serif}
.fl-cap p{margin:4px 0 0;color:#4a4e62;font-size:14px}
.fl-ctrl{display:flex;align-items:center;gap:10px;padding:8px 18px 16px}
.fl-btn{width:44px;height:44px;border-radius:50%;border:1px solid #dcdde0;background:#fff;color:#22263e;display:grid;place-items:center;cursor:pointer;flex:none}
.fl-btn:hover{background:#f4f4f5}
.fl-dots{display:flex;flex-wrap:wrap;gap:6px;flex:1;justify-content:center}
.fl-dot{width:10px;height:10px;border-radius:50%;border:0;padding:0;background:#dcdde0;cursor:pointer;position:relative}
.fl-dot::after{content:"";position:absolute;inset:-8px}
.fl-dot.on{background:#22263e;width:26px;border-radius:5px}
.fl-dot.tu.on{background:#8a8ea0}.fl-dot.prog.on{background:#589132}.fl-dot.boton.on{background:#e6b800}
.fl-bar{position:absolute;left:0;bottom:0;height:3px;background:#ffcc03;width:0}
.fl.run .fl-bar{animation:flbar var(--d) linear forwards}
@keyframes flbar{to{width:100%}}
.w{width:100%;max-width:440px;background:#fff;border-radius:10px;box-shadow:0 10px 30px -12px rgba(34,38,62,.35);overflow:hidden}
.w-t{display:flex;align-items:center;gap:8px;padding:8px 12px;font:700 12px Outfit,sans-serif;color:#fff}
.w-b{padding:12px}
.ol .w-t{background:#0f6cbd}.pr .w-t{background:#1a1d31}
.f{margin-bottom:8px}.f i{display:block;font-style:normal;font:700 10px Lato,sans-serif;letter-spacing:.06em;color:#5b5f73;margin-bottom:3px}
.bx{border:1px solid #dcdde0;border-radius:6px;padding:6px 8px;color:#22263e;min-height:30px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bx.hi{border-color:#22263e;box-shadow:0 0 0 3px rgba(255,204,3,.55)}
.typ{display:inline-block;overflow:hidden;white-space:nowrap;vertical-align:bottom;width:0;border-right:2px solid #22263e;animation:typ 1.6s steps(var(--n)) .5s forwards,caret .8s step-end infinite}
@keyframes typ{to{width:calc(var(--n) * 1ch)}}
@keyframes caret{50%{border-color:transparent}}
.mono{font-family:ui-monospace,Consolas,monospace}
.chk{list-style:none;margin:0;padding:0;display:grid;gap:10px;width:100%;max-width:360px}
.chk li{display:flex;align-items:center;gap:10px;background:#fff;border-radius:10px;padding:10px 12px;box-shadow:0 4px 14px -8px rgba(34,38,62,.4);opacity:0;animation:pop .4s forwards}
.chk li::before{content:"✓";display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#589132;color:#fff;font-weight:700;font-size:12px}
@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.menu{display:grid;gap:4px;margin-top:6px}
.menu span{padding:6px 8px;border-radius:6px}
.menu .sel{background:#e6f0fb;color:#0f6cbd;font-weight:700}
.mail{display:flex;align-items:center;gap:8px;padding:7px 8px;border-bottom:1px solid #eee;opacity:0;animation:pop .35s forwards}
.mail b{flex:none;width:8px;height:8px;border-radius:50%;background:#0f6cbd}
.desk{display:grid;place-items:center;gap:8px;text-align:center}
.ico{width:72px;height:72px;border-radius:18px;background:#22263e;display:grid;place-items:center;box-shadow:0 10px 24px -10px rgba(34,38,62,.6);animation:dbl 1.6s .6s 2}
@keyframes dbl{0%,100%{transform:scale(1)}10%{transform:scale(.9)}20%{transform:scale(1)}30%{transform:scale(.9)}40%{transform:scale(1)}}
.link{display:flex;align-items:center;gap:14px}
.node{width:110px;padding:12px;border-radius:12px;color:#fff;font:700 12px Outfit,sans-serif;text-align:center}
.wire{position:relative;width:90px;height:4px;background:#d8efcf;border-radius:2px;overflow:hidden}
.wire::after{content:"";position:absolute;top:0;left:-30%;width:30%;height:100%;background:#589132;animation:flow 1s linear infinite}
@keyframes flow{to{left:100%}}
.cur{position:absolute;width:18px;height:18px;pointer-events:none;animation:cur 1.4s .4s forwards}
.run-b{display:inline-block;background:#ffcc03;color:#22263e;font:700 13px Outfit,sans-serif;padding:10px 18px;border-radius:8px;animation:press .5s 1.6s}
@keyframes press{50%{transform:scale(.92);box-shadow:0 0 0 8px rgba(255,204,3,.35)}}
.drop{display:flex;align-items:flex-start;gap:16px;width:100%;max-width:460px}
.tree{flex:1;background:#fff;border-radius:10px;padding:10px 12px;font:12px/1.8 ui-monospace,Consolas,monospace;box-shadow:0 10px 30px -12px rgba(34,38,62,.35)}
.tree div{opacity:0;animation:pop .35s forwards}
.log{flex:1;background:#1a1d31;color:#cfd3e0;border-radius:10px;padding:10px 12px;font:11px/1.7 ui-monospace,Consolas,monospace;min-height:150px}
.log div{opacity:0;animation:pop .3s forwards}.log .g{color:#9FD88B}.log .y{color:#ffcc03}
.reg{display:grid;gap:8px;width:100%;max-width:400px}
.reg .row{display:flex;justify-content:space-between;align-items:center;background:#fff;border-radius:10px;padding:10px 12px;box-shadow:0 4px 14px -8px rgba(34,38,62,.4)}
.tag{font:700 11px Lato,sans-serif;padding:3px 8px;border-radius:999px;background:#fff3c2;color:#7a5d00}
.tag.ok{background:#d8efcf;color:#2f5f1c}
@media (max-width:460px){.fl-stage{height:270px}.drop{flex-direction:column;gap:8px}.log{min-height:0}}
@media (prefers-reduced-motion:reduce){.fl *{animation:none!important;transition:none!important}.typ{width:auto;border:0}.chk li,.mail,.tree div,.log div{opacity:1}}
`;
  const OL = (t, b) => `<div class="w ol"><div class="w-t">Outlook clásico</div><div class="w-b">${b}</div></div>`;
  const PR = (b) => `<div class="w pr"><div class="w-t"><span style="color:#ffcc03">●</span> ${/recibos/.test(location.pathname) ? "Recibos Meor" : "Documentos de proveedores"}</div><div class="w-b">${b}</div></div>`;
  const typ = (s) => `<span class="typ mono" style="--n:${s.length}">${s}</span>`;
  const d = (i) => `style="animation-delay:${i}s"`;
  const PASOS_PROV = [
    { q: "tu", t: "Antes de empezar", p: "Instala Python y corre «Instalar Documentos Meor.py». Solo se hace una vez por computadora.",
      s: `<ul class="chk"><li ${d(.2)}>Windows</li><li ${d(.6)}>Python (con “Add to PATH”)</li><li ${d(1)}>Instalar Documentos Meor.py</li><li ${d(1.4)}>Outlook clásico (no el nuevo)</li></ul>` },
    { q: "tu", t: "Agrega el correo a Outlook clásico", p: "Archivo › Agregar cuenta, escribe el correo y su contraseña. Si es un buzón compartido, agrégalo desde Configuración de la cuenta.",
      s: OL("", `<div class="menu"><span>Archivo</span><span class="sel">+ Agregar cuenta</span></div><div class="f" style="margin-top:10px"><i>CORREO ELECTRÓNICO</i><div class="bx hi">${typ("correo@meor.com.mx")}</div></div>`) },
    { q: "tu", t: "Deja Outlook abierto", p: "Espera a que termine de sincronizar el buzón y no lo cierres mientras usas el programa.",
      s: OL("", `<div class="mail" ${d(.2)}><b></b>Factura noviembre · Proveedor A</div><div class="mail" ${d(.5)}><b></b>XML y PDF · Proveedor B</div><div class="mail" ${d(.8)}><b></b>Estado de cuenta · Proveedor C</div><div style="margin-top:8px;font-size:12px;color:#589132;font-weight:700">✓ Todas las carpetas están actualizadas</div>`) },
    { q: "tu", t: "Abre el programa", p: "Doble clic en el acceso directo «Documentos de proveedores» del escritorio.",
      s: `<div class="desk"><div class="ico"><svg width="30" height="36" viewBox="0 0 59 69" aria-hidden="true"><path fill="#ffcc03" d="M41.79 2.85C37.89 1.23 31.86 0 29.07 0 24.43.26 20.24 1.23 16.34 2.85 6.67 7.51 0 17.4 0 28.86c0 8.13 3.36 15.47 8.77 20.72L29.06 68.75 49.36 49.58c5.41-5.25 8.77-12.59 8.77-20.72C58.13 17.4 51.46 7.51 41.79 2.85M29.06 46.33c-9.65 0-17.47-7.82-17.47-17.47S19.41 11.38 29.06 11.38s17.48 7.83 17.48 17.48-7.83 17.47-17.48 17.47"/></svg></div><b style="font:600 13px Outfit,sans-serif">Documentos de proveedores</b></div>` },
    { q: "prog", t: "El programa se conecta a Outlook", p: "Lee los buzones que ya están en tu Outlook clásico. No pide tu contraseña.",
      s: `<div class="link"><div class="node" style="background:#0f6cbd">Outlook clásico</div><div class="wire"></div><div class="node" style="background:#22263e">Documentos de proveedores</div></div>` },
    { q: "tu", t: "En BUZÓN elige el correo", p: "Escoge el buzón del que quieres bajar los adjuntos.",
      s: PR(`<div class="f"><i>BUZÓN</i><div class="bx hi">▾ ${typ("correo@meor.com.mx")}</div></div><div class="f"><i>ACCIÓN</i><div class="bx" style="color:#8a8ea0">—</div></div>`) },
    { q: "tu", t: "En ACCIÓN elige «Descargar todo de ciertos correos»", p: "Es la opción para bajar todo lo de uno o varios proveedores.",
      s: PR(`<div class="f"><i>ACCIÓN</i><div class="bx hi">▾ Descargar todo de ciertos correos…</div></div><div class="menu"><span class="sel">Descargar todo de ciertos correos o proveedores</span><span>Proveedores de proveedores.txt</span><span>Búsquedas especiales</span></div>`) },
    { q: "tu", t: "Escribe el correo del proveedor", p: "Un correo o el @dominio para todos los de esa empresa. Ajusta Tipo y Desde el año para no bajar de más.",
      s: PR(`<div class="f"><i>CORREOS O DOMINIOS</i><div class="bx hi">${typ("@proveedor.com")}</div></div><div class="f" style="display:grid;grid-template-columns:1fr 1fr;gap:8px"><div><i>TIPO</i><div class="bx">Proveedores</div></div><div><i>DESDE EL AÑO</i><div class="bx">2025</div></div></div>`) },
    { q: "tu", t: "Elige la carpeta", p: "En GUARDAR EN escoge dónde se guardan los archivos.",
      s: PR(`<div class="f"><i>GUARDAR EN</i><div class="bx hi">📁 ${typ("…\\base de datos")}</div></div><div style="font-size:12px;color:#5b5f73">Cambiar… para elegir otra carpeta</div>`) },
    { q: "boton", t: "Pulsa EJECUTAR", p: "El programa empieza a revisar el buzón. Puedes detenerlo cuando quieras.",
      s: PR(`<div style="display:flex;align-items:center;justify-content:space-between;gap:10px"><div class="bx" style="flex:1">@proveedor.com · 2025</div><span class="run-b">EJECUTAR</span></div><div style="margin-top:12px;font-size:12px;color:#5b5f73">Revisando Bandeja de entrada…</div>`) },
    { q: "prog", t: "Baja y ordena los adjuntos", p: "Guarda cada archivo en proyecto / proveedor / año / mes, abre los ZIP y no repite lo que ya existe.",
      s: `<div class="drop"><div class="tree"><div ${d(.2)}>📁 Proyecto</div><div ${d(.5)}>&nbsp;└ 📁 Proveedor</div><div ${d(.8)}>&nbsp;&nbsp;&nbsp;└ 📁 2025</div><div ${d(1.1)}>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ 📁 11 - NOV.</div><div ${d(1.5)}>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;📄 factura.pdf</div><div ${d(1.8)}>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;📄 factura.xml</div></div><div class="log"><div class="y" ${d(.1)}>Actividad</div><div ${d(.4)}>Buscando en Bandeja…</div><div class="g" ${d(1.4)}>+ factura.pdf</div><div class="g" ${d(1.7)}>+ factura.xml</div><div ${d(2.2)}>Listo.</div></div></div>` },
    { q: "tu", t: "Revisa y registra proveedores nuevos", p: "En la pestaña Base de datos pulsa REGISTRAR PENDIENTES para dar de alta los correos nuevos.",
      s: `<div class="reg"><div class="row"><span>@proveedor.com</span><span class="tag">Pendiente</span></div><div class="row" style="opacity:0;animation:pop .4s 1.2s forwards"><span>@proveedor.com</span><span class="tag ok">✓ Registrado</span></div></div>` },
  ];
  const BR = (url, b) => `<div class="w"><div class="w-t" style="background:#e0e1e2;color:#22263e"><span style="color:#8a8ea0">●●●</span><span class="bx mono" style="flex:1;min-height:0;padding:2px 8px;font-weight:400;font-size:11px;background:#fff">${url}</span></div><div class="w-b">${b}</div></div>`;
  const PASOS_CFE = [
    { q: "tu", t: "Antes de empezar", p: "Necesitas Windows, Python, la carpeta «01. - Inmuebles» sincronizada con OneDrive y tu usuario del portal de CFE.",
      s: `<ul class="chk"><li ${d(.2)}>Windows y Python (con “Add to PATH”)</li><li ${d(.6)}>Carpeta “01. - Inmuebles” sincronizada</li><li ${d(1)}>Usuario y contraseña de CFE</li></ul>` },
    { q: "tu", t: "Descomprime y abre el programa", p: "Descomprime el zip en el Escritorio. Doble clic en Recibos Meor\\_sistema\\RecibosMeor.pyw.",
      s: `<div class="drop" style="max-width:360px"><div class="tree" style="line-height:1.9"><div ${d(.2)}>📁 Recibos Meor</div><div ${d(.6)}>&nbsp;└ 📁 _sistema</div><div ${d(1)}>&nbsp;&nbsp;&nbsp;└ 🐍 RecibosMeor.pyw</div><div ${d(1.3)}>&nbsp;└ 📁 Subir recibos aqui</div></div></div>` },
    { q: "tu", t: "Instala los requisitos (solo la primera vez)", p: "En la ventana: ⚙ Configuración › Instalar requisitos. Baja unos 150 MB y se hace una sola vez.",
      s: PR(`<div class="menu"><span>⚙ Configuración</span><span class="sel">Instalar requisitos (primera vez)</span></div><div style="margin-top:10px;height:8px;background:#e0e1e2;border-radius:4px;overflow:hidden"><div style="height:100%;width:0;background:#589132;animation:cfebar 3.2s .4s ease-out forwards"></div></div><style>@keyframes cfebar{to{width:100%}}</style>`) },
    { q: "tu", t: "Configura lo indispensable", p: "En ⚙ Configuración: la carpeta 01. - Inmuebles, tu usuario y contraseña de CFE (se guardan solo en esta computadora) y los inquilinos con su %.",
      s: PR(`<div class="f"><i>CARPETA 01. - INMUEBLES</i><div class="bx hi">${typ("…\\SharePoint\\01. - Inmuebles")}</div></div><div class="f" style="display:grid;grid-template-columns:1fr 1fr;gap:8px"><div><i>USUARIO DE CFE</i><div class="bx">••••••••</div></div><div><i>INQUILINOS Y %</i><div class="bx">inquilinos_luz.xlsx</div></div></div>`) },
    { q: "boton", t: "Pulsa «Descargar recibos de CFE»", p: "Es el botón amarillo. Se hace cada mes.",
      s: PR(`<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><span class="run-b">⬇ Descargar recibos de CFE</span><span class="tag" style="background:#e6f0fb;color:#0f6cbd">Ver prorrateo</span><span class="tag" style="background:#e0e1e2;color:#22263e">Subir recibos a mano</span></div>`) },
    { q: "prog", t: "Abre el navegador y entra a CFE", p: "Entra con tu usuario y busca cada servicio de cada inmueble. No cierres el navegador mientras trabaja.",
      s: BR("cfe.mx · Mis servicios", `<div class="mail" ${d(.2)}><b></b>Servicio · Mexicali</div><div class="mail" ${d(.6)}><b></b>Servicio · El Valle</div><div class="mail" ${d(1)}><b></b>Servicio · San Lorenzo</div>`) },
    { q: "tu", t: "Si pide CAPTCHA o código, resuélvelo tú", p: "Hazlo en la ventana del navegador. El programa espera hasta 3 minutos.",
      s: BR("cfe.mx · Verificación", `<div class="bx hi" style="display:flex;align-items:center;gap:10px"><span style="width:20px;height:20px;border:2px solid #22263e;border-radius:4px;display:grid;place-items:center;color:#589132;font-weight:700">✓</span>No soy un robot</div>`) },
    { q: "prog", t: "Baja el PDF y el XML de cada servicio", p: "Y los guarda en la carpeta de cada inmueble. OneDrive los sube solo a SharePoint.",
      s: `<div class="drop" style="max-width:420px"><div class="tree" style="line-height:1.8"><div ${d(.2)}>📁 Inmueble</div><div ${d(.5)}>&nbsp;└ 📁 04. - Recuperaciones</div><div ${d(.8)}>&nbsp;&nbsp;&nbsp;└ 📁 01. - C.F.E / 2026</div><div ${d(1.2)}>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;📄 CFE_2026_Noviembre.pdf</div><div ${d(1.5)}>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;📄 CFE_2026_Noviembre.xml</div></div></div>` },
    { q: "prog", t: "Arma el Excel de luz solo", p: "Una hoja por servicio, un bloque por mes, con el recibo completo y cada inquilino con su %.",
      s: `<div class="reg"><div class="row" ${d(.2)} style="opacity:0;animation:pop .4s .2s forwards"><span>Recibo completo · Noviembre</span><b>$ 48,200</b></div><div class="row" style="opacity:0;animation:pop .4s .7s forwards"><span>Inquilino A · 40%</span><b>$ 19,280</b></div><div class="row" style="opacity:0;animation:pop .4s 1.1s forwards"><span>Inquilino B · 60%</span><b>$ 28,920</b></div></div>` },
    { q: "tu", t: "Abre el Excel con «Ver prorrateo»", p: "Abre Tabla de consumos de luz.xlsx para revisar y mandar a cada inquilino lo que le toca.",
      s: PR(`<div style="display:flex;align-items:center;justify-content:space-between;gap:10px"><div class="bx" style="flex:1">Tabla de consumos de luz.xlsx</div><span class="tag" style="background:#e6f0fb;color:#0f6cbd;padding:9px 14px;font-size:13px">Ver prorrateo</span></div>`) },
    { q: "tu", t: "¿Un recibo guardado a mano? Súbelo", p: "Con «Subir recibos a mano» deja ahí el PDF o XML con cualquier nombre. El programa lo lee, lo guarda en su inmueble y actualiza el Excel.",
      s: `<div class="link"><div class="node" style="background:#e0e1e2;color:#22263e">📄 recibo.pdf</div><div class="wire"></div><div class="node" style="background:#22263e">Subir recibos aqui</div></div>` },
  ];
  const PASOS = /recibos/.test(location.pathname) ? PASOS_CFE : PASOS_PROV;
  const DUR = 5200;
  function montar(el) {
    const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
    el.innerHTML = `<div class="fl" role="region" aria-label="Paso a paso" style="--d:${DUR}ms">
      <div class="fl-head"><b>Cómo funciona, paso a paso</b><span class="fl-count" aria-live="polite"></span></div>
      <div class="fl-stage">${PASOS.map((p, i) => `<div class="fl-scene" data-i="${i}" aria-hidden="true"></div>`).join("")}<div class="fl-bar"></div></div>
      <div class="fl-cap"><span class="fl-who"></span><h4></h4><p></p></div>
      <div class="fl-ctrl"><button class="fl-btn" data-prev aria-label="Paso anterior"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg></button>
      <div class="fl-dots">${PASOS.map((p, i) => `<button class="fl-dot ${p.q}" data-go="${i}" aria-label="Paso ${i + 1}: ${p.t}"></button>`).join("")}</div>
      <button class="fl-btn" data-play aria-label="Pausar"></button>
      <button class="fl-btn" data-next aria-label="Paso siguiente"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg></button></div></div>`;
    const root = el.querySelector(".fl"), scenes = [...el.querySelectorAll(".fl-scene")], dots = [...el.querySelectorAll(".fl-dot")];
    const who = el.querySelector(".fl-who"), h = el.querySelector(".fl-cap h4"), p = el.querySelector(".fl-cap p"), cnt = el.querySelector(".fl-count"), bar = el.querySelector(".fl-bar"), playB = el.querySelector("[data-play]");
    const QUIEN = { tu: "Lo haces tú", prog: "Lo hace el programa", boton: "El botón" };
    const ICON_PAUSE = `<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>`;
    const ICON_PLAY = `<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>`;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let i = 0, timer = null, playing = !reduce, hover = false;
    function show(n) {
      i = (n + PASOS.length) % PASOS.length;
      scenes.forEach((s, k) => { if (k === i) { s.innerHTML = PASOS[k].s; s.classList.add("on"); } else { s.classList.remove("on"); } });
      dots.forEach((b, k) => b.classList.toggle("on", k === i));
      const P = PASOS[i]; who.className = "fl-who " + P.q; who.textContent = QUIEN[P.q]; h.textContent = P.t; p.textContent = P.p;
      cnt.textContent = `Paso ${i + 1} de ${PASOS.length}`;
      schedule();
    }
    function schedule() {
      clearTimeout(timer); root.classList.remove("run"); void bar.offsetWidth;
      playB.innerHTML = playing ? ICON_PAUSE : ICON_PLAY; playB.setAttribute("aria-label", playing ? "Pausar" : "Reproducir");
      if (playing && !hover) { root.classList.add("run"); timer = setTimeout(() => show(i + 1), DUR); }
    }
    el.querySelector("[data-prev]").onclick = () => show(i - 1);
    el.querySelector("[data-next]").onclick = () => show(i + 1);
    playB.onclick = () => { playing = !playing; schedule(); };
    dots.forEach(b => b.onclick = () => show(+b.dataset.go));
    root.addEventListener("mouseenter", () => { hover = true; schedule(); });
    root.addEventListener("mouseleave", () => { hover = false; schedule(); });
    root.addEventListener("keydown", e => { if (e.key === "ArrowRight") show(i + 1); if (e.key === "ArrowLeft") show(i - 1); });
    show(0);
  }
  function init() {
    document.querySelectorAll("figure.win").forEach(f => { const m = document.createElement("div"); m.setAttribute("data-flujo", ""); f.replaceWith(m); });
    document.querySelectorAll("[data-flujo]").forEach(montar);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
