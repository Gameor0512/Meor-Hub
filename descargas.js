(function(){var d=document.documentElement;function a(){var p;try{p=localStorage.getItem('meor-tema')}catch(e){}if(p!=='claro'&&p!=='oscuro')p='auto';var h=new Date().getHours();d.dataset.tema=p==='auto'?((h>=19||h<6)?'oscuro':'claro'):p}a();setInterval(a,60000)})();
const DESCARGAS = {
  proveedores: "https://operadorameor-my.sharepoint.com/:u:/g/personal/yleisorek_meor_com_mx/IQBuXS-KmVlpTKthyDx8Ry1jAc-aVajIQVG7NnlkKYj8vaA?e=Zmc4A4&download=1",
  recibos: "https://operadorameor-my.sharepoint.com/:u:/g/personal/yleisorek_meor_com_mx/IQBT_5R2Cs_LTa9kOPZVY3mJATTfTL5KZh9IFTkq4BeBS-w?e=nc20K2&download=1",
  // Plataforma Recibos de servicios (/recibos/): pegar aqui el enlace de SharePoint del zip "Recibos Meor.zip"
  recibosServicios: "",
  // Plataforma Viáticos (/viaticos/): pegar aqui el enlace de SharePoint del zip "Viaticos Meor.zip"
  viaticos: "",
  // Plataforma Lecturas de agua (/agua/): pegar aqui el enlace de SharePoint del zip "Lecturas de agua.zip"
  agua: "",
  // Power Meor, app de escritorio (/power-meor/): cuando exista la primera versión publicada, pegar aqui
  // https://github.com/meor-plataforma/power-meor-releases/releases/latest/download/PowerMeor-instalador.exe
  powerMeorApp: "",
  // Power Meor, versión con Python (/power-meor/, opción secundaria): enlace de SharePoint del zip "Power Meor.zip"
  powerMeor: ""
};
// Portal local (Abrir MEOR Hub.bat, 127.0.0.1): hub_local.py arma cada zip al momento desde la copia del
// repositorio; /descargas/estado.json dice cuáles hay. Solo se consulta cuando la página ya está en 127.0.0.1.
const HUB_LOCAL = /^(127\.0\.0\.1|localhost)$/.test(location.hostname);
const DESCARGAS_LOCALES = HUB_LOCAL
  ? fetch("/descargas/estado.json", {cache: "no-store"}).then(r => r.ok ? r.json() : {}).catch(() => ({}))
  : Promise.resolve({});
function activarDescarga(clave){
  const b=document.querySelector("[data-dl]"); const url=DESCARGAS[clave]; const n=document.querySelector("[data-dlnote]");
  if(url){b.href=url;}
  else if(HUB_LOCAL){
    b.classList.add("off"); b.removeAttribute("href");
    DESCARGAS_LOCALES.then(loc => {
      if(loc[clave]){b.classList.remove("off"); b.href=loc[clave];}
      else {b.style.display="none"; if(n) n.textContent="Ya la tienes en esta copia del repositorio. Instálala una vez con «Instalar MEOR Hub.bat».";}
      const z=document.getElementById("zip"); if(z && !DESCARGAS.powerMeor && loc.powerMeor){z.href=loc.powerMeor; z.hidden=false;}
    });
  }
  else {b.classList.add("off"); b.removeAttribute("href"); if(n) n.textContent="La descarga estará disponible muy pronto.";}
  if(clave==="proveedores"){
    const NOMBRE="Descarga masiva de Outlook";
    document.title=NOMBRE+" · Guía";
    const h1=document.querySelector(".hero h1"); if(h1) h1.textContent=NOMBRE;
    document.querySelectorAll("footer span").forEach(s=>{ s.textContent=s.textContent.replace("Documentos de proveedores",NOMBRE); });
    const l=document.querySelector(".hero .lead");
    if(l) l.textContent="Baja los adjuntos de los correos de Outlook y los guarda en orden: por proyecto, proveedor, año y mes. Y ahí mismo tiene su base de datos de proveedores.";
  }
  if((clave==="proveedores"||clave==="recibos") && document.querySelector("figure.win")){
    const st=document.createElement("style"); st.textContent=".fl-ctrl{gap:6px!important}.fl-btn{width:40px!important;height:40px!important}.fl-dots{gap:5px!important}"; document.head.appendChild(st);
    const s=document.createElement("script"); s.src="/flujo.js"; document.body.appendChild(s);
  }
}
