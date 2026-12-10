//! Power Meor: app de escritorio.
//!
//! La app es una ventana (WebView2) y un proceso interno: el servidor de Power Meor
//! compilado con PyInstaller (carpeta `servidor/` dentro de la instalación). Al abrir:
//!
//! 1. Muestra la pantalla de carga (`pagina/index.html`).
//! 2. Si ya hay un Power Meor respondiendo en 127.0.0.1:8768 (por ejemplo la versión con
//!    Python), lo usa; si no, arranca el servidor con `--escritorio --vigilar-pid <pid>`.
//! 3. Cuando responde, la ventana navega a la interfaz. Si falla, la pantalla de carga
//!    muestra el motivo y un botón Reintentar.
//! 4. Busca actualizaciones firmadas y, si hay una, pregunta antes de instalarla.
//!
//! Al cerrar la app, el servidor se apaga de forma ordenada (y por si la app termina
//! de golpe, el servidor vigila este proceso y se cierra solo).

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant, SystemTime};

use tauri::{AppHandle, Manager, RunEvent, Url};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogKind};
use tauri_plugin_updater::UpdaterExt;

const PUERTO: u16 = 8768;
const ESPERA_MAXIMA: Duration = Duration::from_secs(120);
const REVISAR_ACTUALIZACIONES_CADA: Duration = Duration::from_secs(6 * 3600);
/// Dirección de la pantalla de carga en Windows (protocolo propio de Tauri), por si aún no ha cargado.
const PAGINA_INICIO: &str = "http://tauri.localhost/index.html";

#[derive(Default)]
struct Estado {
    /// Servidor iniciado por esta app (None si se reutilizó uno que ya estaba abierto).
    servidor: Mutex<Option<Child>>,
    /// Dirección de la pantalla de carga, tomada cuando carga (al arrancar la ventana aún no tiene página).
    inicio: Mutex<Option<Url>>,
    arrancando: AtomicBool,
    cerrando: AtomicBool,
    buscando_actualizaciones: AtomicBool,
}

/// Petición HTTP mínima a 127.0.0.1 (sin dependencias extra). Devuelve código y respuesta.
fn pedir(metodo: &str, ruta: &str, espera: Duration) -> Option<(u16, String)> {
    let direccion = SocketAddr::from(([127, 0, 0, 1], PUERTO));
    let mut s = TcpStream::connect_timeout(&direccion, espera).ok()?;
    s.set_read_timeout(Some(espera)).ok()?;
    s.set_write_timeout(Some(espera)).ok()?;
    let cuerpo = if metodo == "POST" { "{}" } else { "" };
    let peticion = format!(
        "{metodo} {ruta} HTTP/1.1\r\nHost: 127.0.0.1:{PUERTO}\r\nX-Requested-With: studio\r\n\
         Content-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    s.write_all(peticion.as_bytes()).ok()?;
    let mut respuesta = Vec::new();
    s.read_to_end(&mut respuesta).ok()?;
    let texto = String::from_utf8_lossy(&respuesta).into_owned();
    let codigo = texto.split_whitespace().nth(1)?.parse().ok()?;
    Some((codigo, texto))
}

/// True si en el puerto responde Power Meor (y no otro programa).
fn power_meor_responde() -> bool {
    matches!(
        pedir("GET", "/api/health", Duration::from_millis(1500)),
        Some((200, t)) if t.contains("\"runMode\"")
    )
}

fn carpeta_datos() -> PathBuf {
    std::env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(std::env::temp_dir)
        .join("MeorHub")
        .join("PowerMeor")
        .join("datos")
}

/// Motivo que dejó el servidor en datos\ultimo-error.txt, si lo escribió después de `desde`.
fn ultimo_error(desde: SystemTime) -> Option<String> {
    let archivo = carpeta_datos().join("ultimo-error.txt");
    let modificado = std::fs::metadata(&archivo).and_then(|m| m.modified()).ok()?;
    if modificado < desde {
        return None;
    }
    let texto = std::fs::read_to_string(&archivo).ok()?.trim().to_string();
    (!texto.is_empty()).then_some(texto)
}

fn codificar(texto: &str) -> String {
    texto
        .bytes()
        .map(|b| {
            if b.is_ascii_alphanumeric() {
                (b as char).to_string()
            } else {
                format!("%{b:02X}")
            }
        })
        .collect()
}

/// Regresa a la pantalla de carga mostrando el motivo (va en el #fragmento de la dirección,
/// así se muestra aunque la página todavía no termine de cargar).
fn mostrar_error(app: &AppHandle, texto: &str) {
    let inicio = app.state::<Estado>().inicio.lock().unwrap().clone();
    let mut url = inicio.unwrap_or_else(|| Url::parse(PAGINA_INICIO).expect("dirección fija"));
    url.set_fragment(None);
    if let (Some(ventana), Ok(destino)) = (
        app.get_webview_window("main"),
        Url::parse(&format!("{url}#error={}", codificar(texto))),
    ) {
        let _ = ventana.navigate(destino);
    }
}

fn iniciar_servidor(app: &AppHandle) -> Result<Child, String> {
    let exe = app
        .path()
        .resource_dir()
        .map_err(|e| e.to_string())?
        .join("servidor")
        .join("powermeor-servidor.exe");
    if !exe.is_file() {
        return Err(format!(
            "Falta un componente de Power Meor ({}). Instala de nuevo la app desde MEOR Hub; tu información se conserva.",
            exe.display()
        ));
    }
    let mut cmd = Command::new(&exe);
    cmd.arg("--escritorio")
        .arg("--vigilar-pid")
        .arg(std::process::id().to_string());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }
    cmd.spawn()
        .map_err(|e| format!("Windows no permitió iniciar Power Meor: {e}"))
}

fn servidor_termino(app: &AppHandle) -> bool {
    match app.state::<Estado>().servidor.lock().unwrap().as_mut() {
        Some(hijo) => matches!(hijo.try_wait(), Ok(Some(_))),
        None => true,
    }
}

fn preparar(app: &AppHandle) -> Result<(), String> {
    let estado = app.state::<Estado>();
    estado.cerrando.store(false, Ordering::SeqCst);
    if power_meor_responde() {
        return Ok(());
    }
    let lanzado = SystemTime::now() - Duration::from_secs(2);
    let hijo = iniciar_servidor(app)?;
    *estado.servidor.lock().unwrap() = Some(hijo);
    let limite = Instant::now() + ESPERA_MAXIMA;
    loop {
        if power_meor_responde() {
            return Ok(());
        }
        if servidor_termino(app) {
            estado.servidor.lock().unwrap().take();
            return Err(ultimo_error(lanzado).unwrap_or_else(|| {
                format!(
                    "Power Meor se cerró al iniciar. El detalle técnico está en {}.",
                    carpeta_datos().join("plataforma.log").display()
                )
            }));
        }
        if Instant::now() > limite {
            detener_servidor(app);
            return Err("Power Meor tardó demasiado en iniciar. Cierra la app y vuelve a abrirla; si sigue igual, reinicia la PC.".into());
        }
        std::thread::sleep(Duration::from_millis(300));
    }
}

fn arrancar(app: AppHandle) {
    if app.state::<Estado>().arrancando.swap(true, Ordering::SeqCst) {
        return;
    }
    std::thread::spawn(move || {
        let resultado = preparar(&app);
        app.state::<Estado>().arrancando.store(false, Ordering::SeqCst);
        match resultado {
            Ok(()) => {
                if let Some(ventana) = app.get_webview_window("main") {
                    let interfaz = Url::parse(&format!("http://127.0.0.1:{PUERTO}/")).expect("dirección fija");
                    let _ = ventana.navigate(interfaz);
                }
                vigilar(app.clone());
                actualizaciones(app);
            }
            Err(motivo) => mostrar_error(&app, &motivo),
        }
    });
}

/// Si el servidor se detiene mientras la app está abierta, vuelve a la pantalla de carga
/// con un aviso (en vez de dejar una página en blanco).
fn vigilar(app: AppHandle) {
    std::thread::spawn(move || {
        let propio = app.state::<Estado>().servidor.lock().unwrap().is_some();
        let mut fallas = 0;
        loop {
            std::thread::sleep(Duration::from_secs(2));
            if app.state::<Estado>().cerrando.load(Ordering::SeqCst) {
                return;
            }
            let detenido = if propio {
                servidor_termino(&app)
            } else {
                fallas = if power_meor_responde() { 0 } else { fallas + 1 };
                fallas >= 3
            };
            if detenido {
                app.state::<Estado>().servidor.lock().unwrap().take();
                mostrar_error(
                    &app,
                    "Power Meor se detuvo de forma inesperada. Lo que ya guardaste está a salvo. Elige Reintentar para abrirlo de nuevo.",
                );
                return;
            }
        }
    });
}

/// Apaga el servidor iniciado por la app: primero ordenado (termina de escribir en la base
/// de datos) y, si no responde en 10 s, lo detiene.
fn detener_servidor(app: &AppHandle) {
    let estado = app.state::<Estado>();
    estado.cerrando.store(true, Ordering::SeqCst);
    let hijo = estado.servidor.lock().unwrap().take();
    if let Some(mut hijo) = hijo {
        let _ = pedir("POST", "/api/local/apagar", Duration::from_secs(2));
        let limite = Instant::now() + Duration::from_secs(10);
        while Instant::now() < limite {
            if let Ok(Some(_)) = hijo.try_wait() {
                return;
            }
            std::thread::sleep(Duration::from_millis(150));
        }
        let _ = hijo.kill();
        let _ = hijo.wait();
    }
}

fn actualizaciones(app: AppHandle) {
    if app.state::<Estado>().buscando_actualizaciones.swap(true, Ordering::SeqCst) {
        return;
    }
    let mut pospuesta: Option<String> = None;
    std::thread::sleep(Duration::from_secs(8));
    loop {
        if app.state::<Estado>().cerrando.load(Ordering::SeqCst) {
            return;
        }
        revisar_actualizacion(&app, &mut pospuesta);
        std::thread::sleep(REVISAR_ACTUALIZACIONES_CADA);
    }
}

fn revisar_actualizacion(app: &AppHandle, pospuesta: &mut Option<String>) {
    let para_cerrar = app.clone();
    let Ok(updater) = app
        .updater_builder()
        .timeout(Duration::from_secs(30))
        .on_before_exit(move || detener_servidor(&para_cerrar))
        .build()
    else {
        return;
    };
    // Sin internet o sin versión publicada: no se avisa nada.
    let Ok(Some(nueva)) = tauri::async_runtime::block_on(updater.check()) else {
        return;
    };
    if pospuesta.as_deref() == Some(nueva.version.as_str()) {
        return;
    }
    let novedades = nueva
        .body
        .clone()
        .filter(|n| !n.trim().is_empty())
        .map(|n| format!("\n\nNovedades:\n{}", n.trim()))
        .unwrap_or_default();
    let texto = format!(
        "Hay una versión nueva de Power Meor: {} (tienes la {}).{novedades}\n\n\
         Tu información se conserva. Power Meor se cerrará unos segundos para actualizarse y se abrirá de nuevo.",
        nueva.version, nueva.current_version
    );
    let mut aviso = app
        .dialog()
        .message(texto)
        .title("Actualización disponible")
        .kind(MessageDialogKind::Info)
        .buttons(MessageDialogButtons::OkCancelCustom(
            "Actualizar ahora".into(),
            "Más tarde".into(),
        ));
    if let Some(ventana) = app.get_webview_window("main") {
        aviso = aviso.parent(&ventana);
    }
    if !aviso.blocking_show() {
        *pospuesta = Some(nueva.version.clone());
        return;
    }
    if let Err(e) = tauri::async_runtime::block_on(nueva.download_and_install(|_, _| {}, || {})) {
        app.dialog()
            .message(format!(
                "No se pudo instalar la actualización. Puedes intentarlo más tarde o descargar el instalador desde MEOR Hub.\n\nDetalle: {e}"
            ))
            .title("Actualización")
            .kind(MessageDialogKind::Error)
            .blocking_show();
    }
}

/// Lo llama el botón Reintentar de la pantalla de carga.
#[tauri::command]
fn reintentar(app: AppHandle) {
    arrancar(app);
}

fn main() {
    let app = tauri::Builder::default()
        // Una sola ventana: abrirla otra vez (o el botón Abrir del Hub) solo la trae al frente.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(ventana) = app.get_webview_window("main") {
                let _ = ventana.unminimize();
                let _ = ventana.show();
                let _ = ventana.set_focus();
            }
        }))
        .plugin(tauri_plugin_deep_link::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .manage(Estado::default())
        .invoke_handler(tauri::generate_handler![reintentar])
        // Guarda la dirección real de la pantalla de carga la primera vez que carga.
        .on_page_load(|webview, carga| {
            let url = carga.url();
            if url.scheme() != "about" && url.host_str() != Some("127.0.0.1") {
                let mut limpia = url.clone();
                limpia.set_fragment(None);
                *webview.app_handle().state::<Estado>().inicio.lock().unwrap() = Some(limpia);
            }
        })
        .setup(|app| {
            // Vínculo meor-powermeor:// del botón Abrir de MEOR Hub, apuntando a esta app.
            #[cfg(windows)]
            {
                use tauri_plugin_deep_link::DeepLinkExt;
                let _ = app.deep_link().register_all();
            }
            // Al frente y visible aunque Windows la haya abierto en segundo plano.
            if let Some(ventana) = app.get_webview_window("main") {
                let _ = ventana.unminimize();
                let _ = ventana.set_focus();
            }
            arrancar(app.handle().clone());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("No se pudo iniciar Power Meor");

    app.run(|app, evento| {
        if let RunEvent::Exit = evento {
            detener_servidor(app);
        }
    });
}
