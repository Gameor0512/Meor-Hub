# Power Meor · app de escritorio (Tauri)

Instalador de Windows que no necesita Python, Docker ni permisos de administrador. Se instala por usuario, crea su acceso en el menú Inicio y se actualiza sola cuando publicas una versión nueva.

## Cómo está hecha

```text
Power Meor.exe (Tauri, ventana WebView2)
  ├─ pagina/            pantalla de carga y de error (local, sin internet)
  └─ servidor/          powermeor-servidor.exe: API + interfaz (PyInstaller, sin Python instalado)
        └─ 127.0.0.1:8768  →  la ventana navega aquí cuando el servidor responde
```

| Pieza | Archivo | Qué hace |
| --- | --- | --- |
| Servidor | `local/servidor.py` con `--escritorio --vigilar-pid` | El mismo de la versión con Python. Se cierra solo si la app termina |
| Compilar servidor | `escritorio/compilar_servidor.py` | PyInstaller en modo carpeta y prueba de arranque en el puerto 8799 |
| App | `escritorio/src-tauri/src/main.rs` | Arranca el servidor, muestra errores, lo apaga al cerrar y busca actualizaciones |
| Instalador | `escritorio/compilar_app.py` | Servidor, app, instalador NSIS, firma y `latest.json` |
| Versión | `local/version.py` | Cambia la versión en los 4 archivos a la vez |
| Publicación | `.github/workflows/power-meor-escritorio.yml` | Compila en GitHub y publica en el repositorio de versiones |

Datos: `%LOCALAPPDATA%\MeorHub\PowerMeor\datos`, la misma carpeta que la versión con Python. Quien pase del zip a la app conserva todo. Respaldos diarios en `Documentos\Power Meor\Respaldos`.

Si ya hay un Power Meor abierto en el puerto 8768 (por ejemplo la versión con Python), la app lo usa en vez de abrir otro.

## Compilar en esta PC

Requisitos (una vez): Python 3.12 o superior, Node 20 o superior, Rust (`rustup`, perfil minimal) y Microsoft C++ Build Tools 2022 con la carga "Desarrollo de escritorio con C++".

```powershell
py escritorio\compilar_app.py                 instalador firmado (usa la llave de %USERPROFILE%\.meor)
py escritorio\compilar_app.py --sin-firma     prueba local, sin archivos de actualización
py escritorio\compilar_app.py --reusar-servidor   no recompila el servidor
```

Todo se compila en `%LOCALAPPDATA%\MeorHub\PowerMeor\compilacion` (fuera de OneDrive). El resultado queda en `dist\escritorio\`.

La primera compilación tarda de 10 a 15 minutos (Rust descarga y compila sus dependencias). Las siguientes, de 2 a 4.

## Publicar una versión

```powershell
py local\version.py menor                     1.0.0 → 1.1.0  (o parche, mayor, o 1.2.3)
git commit -am "Power Meor 1.1.0"
git tag -a power-meor-v1.1.0 -m "Nuevo: …  Corregido: …"
git push origin main power-meor-v1.1.0
```

GitHub Actions corre las pruebas del servidor, compila el instalador y lo publica en `meor-plataforma/power-meor-releases`. El mensaje de la etiqueta es lo que verán los usuarios en el aviso de actualización.

En las PCs con la app, el aviso aparece al abrirla o en las siguientes 6 horas. Si eligen Actualizar ahora, la app se cierra, instala y vuelve a abrir con sus datos intactos. Si eligen Más tarde, se les vuelve a preguntar la siguiente vez que abran la app.

Reglas:

- La versión solo sube. Una app instalada nunca baja de versión.
- Si una versión sale mal, publica otra mayor con la corrección. No borres versiones publicadas.
- Los cambios de base de datos van siempre como migración de Alembic. El servidor las aplica al arrancar.

## Configuración única

1. **Repositorio público de versiones.** Crea `meor-plataforma/power-meor-releases`, público y con un README. Solo guarda instaladores y `latest.json`, nunca código. Debe ser público para que las apps descarguen las actualizaciones sin contraseña.
2. **Token para publicar.** En GitHub ve a Settings > Developer settings > Fine-grained tokens. Crea uno con acceso solo a `power-meor-releases` y el permiso Contents: Read and write.
3. **Secretos en `meor-hub`** (Settings > Secrets and variables > Actions):
   - `TAURI_SIGNING_PRIVATE_KEY`: el contenido de `%USERPROFILE%\.meor\power-meor-updater.key`
   - `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`: el contenido de `%USERPROFILE%\.meor\power-meor-updater.password`
   - `POWER_MEOR_RELEASES_TOKEN`: el token del paso 2
4. **Respaldo de la llave.** Guarda los dos archivos de `%USERPROFILE%\.meor\` en un lugar seguro y privado, por ejemplo una bóveda de contraseñas. No los pongas en OneDrive compartido ni en el repositorio. Sin esa llave, las apps instaladas no aceptan actualizaciones nuevas y habría que reinstalar a mano en cada PC.

La llave pública ya está en `src-tauri/tauri.conf.json`, así que las apps verifican la firma de cada actualización antes de instalarla.

## Enlace de descarga para MEOR Hub

El instalador también se publica con un nombre fijo, así que este enlace siempre baja la versión más reciente:

```text
https://github.com/meor-plataforma/power-meor-releases/releases/latest/download/PowerMeor-instalador.exe
```

## Avisos de Windows

El instalador no tiene firma de código, porque eso requiere un certificado de pago. La primera vez, SmartScreen muestra "Windows protegió su PC". Se elige Más información y luego Ejecutar de todas formas. Sin costo, se puede evitar así:

- Instalarlo desde Intune o Configuration Manager, si MEOR los usa. Así el área de sistemas lo distribuye sin avisos.
- Con el tiempo, cuando muchas PCs lo descargan, SmartScreen deja de avisar.

## Si algo falla

| Síntoma | Qué revisar |
| --- | --- |
| "No fue posible abrir Power Meor" | El texto del error, y `%LOCALAPPDATA%\MeorHub\PowerMeor\datos\plataforma.log` |
| El puerto 8768 está ocupado | Otro programa lo usa. Cerrarlo o reiniciar la PC |
| No llega el aviso de actualización | Que exista la versión en power-meor-releases con `latest.json`, y que la versión sea mayor |
| La compilación falla en `tauri build` por la llave | Que existan `%USERPROFILE%\.meor\power-meor-updater.key` y `.password`, o usar `--sin-firma` |
