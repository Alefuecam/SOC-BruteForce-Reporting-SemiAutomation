"""
NOTE: CODE WILL NOT WORK BECAUSE URL WAS REDACTED FOR SECURITY AND CONFIDENTIALITY REASONS
falcon_screenshots.py
─────────────────────────────────────────────────────────────
Captura automatica de widgets del dashboard de CrowdStrike Falcon.
Widgets: ID 4740, ID 4776, ID 4625

COMO USAR:
  1. Ejecuta el script .bat antes
  2. La primera vez te pregunta que perfil de Chrome usar (se guarda en config.json)
  3. Si Falcon pide login, hazlo con tu MFA — el script detecta cuando entras
  4. Las capturas se guardan en esta misma carpeta con timestamp
─────────────────────────────────────────────────────────────
"""

import io
import json
import msvcrt
import os
import socket
import subprocess
import sys
import time
import shutil
import winreg
from datetime import datetime
from pathlib import Path

# Forzar UTF-8 en terminales Windows para evitar errores de codificacion
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

# ─────────────────────────────────────────────
#  CONFIGURACION
# ─────────────────────────────────────────────

DASHBOARD_URL = (
   # REDACTED , code wont work becaus ethe URL is not here
)

WIDGET_TITLES = [
    "ID 4740 (Bloqueo de Cuenta)",
    "ID 4776 (Validacion de Credenciales NTLM)",
    "ID 4625 (Intento de Inicio de Sesion Fallido)",
]

# Widgets con "TOTAL" — de estos se descargan los CSV
CSV_WIDGET_TITLES = [
    "ID 4740 (Bloqueo de Cuenta) TOTAL",
    "ID 4776 (Validacion de Credenciales NTLM) TOTAL",
    "ID 4625 (Intento de Inicio de Sesion Fallido) TOTAL",
]

# Carpeta donde se guardan los PNGs
OUTPUT_DIR         = Path(__file__).parent / "Capturas"
# Carpeta donde se mueven los CSVs descargados
CSV_DEST_DIR       = Path(__file__).parent / "Exceles"
CONFIG_FILE        = Path(__file__).parent / "config.json"
REMOTE_DEBUG_PORT  = 9222
LOGIN_WAIT_MINUTES = 5    # Tiempo maximo esperando que el usuario inicie sesion
DASHBOARD_MAX_WAIT_SEC = 180  # Segundos maximos antes de pedir Enter manual
DASHBOARD_MIN_WAIT_SEC = 8    # Espera minima antes de empezar polling (evita falsos positivos)
DASHBOARD_POLL_SEC     = 3    # Segundos entre cada verificacion de carga

# ─────────────────────────────────────────────
#  UTILIDADES
# ─────────────────────────────────────────────

console = Console()


def step(msg: str):
    """Imprime un paso de informacion con prefijo estandar."""
    console.print(f"[dim][ INFO ][/dim]  {msg}")


def ok(msg: str):
    """Imprime un mensaje de exito."""
    console.print(f"[bold green][  OK  ][/bold green]  {msg}")


def warn(msg: str):
    """Imprime una advertencia."""
    console.print(f"[bold yellow][ WARN ][/bold yellow]  {msg}")


def err(msg: str):
    """Imprime un error y termina el script."""
    console.print(f"[bold red][ERROR ][/bold red]  {msg}")
    sys.exit(1)


# ─────────────────────────────────────────────
#  DESCARGAS
# ─────────────────────────────────────────────

def get_downloads_folder() -> Path:
    """Obtiene dinamicamente la carpeta de descargas de Windows."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            downloads_path, _ = winreg.QueryValueEx(key, "{redacted}")
            return Path(os.path.expandvars(downloads_path))
    except Exception as e:
        warn(f"No se pudo leer registro de Windows ({e}). Usando fallback.")
        return Path.home() / "Downloads"


def snapshot_csvs(downloads_dir: Path) -> set:
    """Toma una foto del estado actual de CSVs en la carpeta de descargas."""
    try:
        return set(downloads_dir.glob("*.csv"))
    except Exception:
        return set()


def wait_for_download_and_move(downloads_dir: Path, output_dir: Path,
                                initial_csvs: set = None) -> bool:
    """
    Monitorea la carpeta de descargas buscando un nuevo archivo CSV.
    - initial_csvs: snapshot tomado ANTES de hacer clic en Export (evita race condition).
    - Espera a que el archivo sea estable (mismo tamaño 2 lecturas seguidas).
    - Mueve el CSV a output_dir conservando su nombre original.
    """
    step("Esperando descarga del CSV...")
    timeout = 30  # segundos maximos de espera
    start_time = time.time()

    if initial_csvs is None:
        initial_csvs = snapshot_csvs(downloads_dir)

    step(f"  Carpeta de descargas: {downloads_dir}")
    step(f"  CSVs previos al export: {len(initial_csvs)}")

    downloaded_file = None
    iteration = 0

    while time.time() - start_time < timeout:
        iteration += 1
        elapsed = time.time() - start_time

        try:
            current_csvs = set(downloads_dir.glob("*.csv"))
            new_csvs = current_csvs - initial_csvs
        except Exception:
            new_csvs = set()

        step(f"  [iter {iteration} | {elapsed:.1f}s] nuevos CSV={len(new_csvs)}")

        if new_csvs:
            # Hay CSV nuevo — verificar estabilidad por tamaño
            candidate = sorted(list(new_csvs), key=os.path.getctime, reverse=True)[0]
            step(f"  CSV nuevo detectado: {candidate.name}")
            try:
                size1 = candidate.stat().st_size
                time.sleep(0.5)
                size2 = candidate.stat().st_size
                step(f"  Tamaño: {size1} -> {size2} bytes")
                if size1 == size2 and size1 > 0:
                    downloaded_file = candidate
                    break
                else:
                    step("  Archivo todavia creciendo, esperando...")
            except Exception as e:
                step(f"  Error leyendo tamaño: {e}")

        time.sleep(0.5)

    if not downloaded_file or not downloaded_file.exists():
        elapsed = time.time() - start_time
        warn(f"No se detecto la descarga completa del CSV en {elapsed:.1f}s ({iteration} iteraciones).")
        warn(f"  Carpeta monitoreada: {downloads_dir}")
        try:
            all_csvs = list(downloads_dir.glob("*.csv"))
            warn(f"  CSVs actuales en carpeta: {[f.name for f in all_csvs]}")
            warn(f"  CSVs iniciales: {[f.name for f in initial_csvs]}")
        except Exception:
            pass
        return False

    try:
        dest = output_dir / downloaded_file.name
        if dest.exists():
            dest.unlink()
        shutil.move(str(downloaded_file), str(dest))
        ok(f"CSV guardado: [cyan]{dest.name}[/cyan]")
        return True
    except Exception as e:
        warn(f"Error moviendo el CSV: {e}")
        return False

# ─────────────────────────────────────────────
#  CONFIGURACION PERSISTENTE
# ─────────────────────────────────────────────

def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_config(cfg: dict):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


# ─────────────────────────────────────────────
#  PERFILES DE CHROME
# ─────────────────────────────────────────────

def get_chrome_user_data_dir() -> Path:
    return Path(os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data"))


def get_chrome_profiles() -> list[dict]:
    """Lee la carpeta User Data y devuelve los perfiles disponibles con su nombre real."""
    user_data = get_chrome_user_data_dir()
    profiles = []

    for folder in sorted(user_data.iterdir()):
        if not folder.is_dir():
            continue
        if folder.name != "Default" and not folder.name.startswith("Profile"):
            continue
        prefs_file = folder / "Preferences"
        if not prefs_file.exists():
            continue

        try:
            prefs = json.loads(prefs_file.read_text(encoding="utf-8", errors="ignore"))
            name  = prefs.get("profile", {}).get("name") or folder.name
            email = ""
            account_info = prefs.get("account_info", [])
            if account_info:
                email = account_info[0].get("email", "")
        except Exception:
            name  = folder.name
            email = ""

        profiles.append({"folder": folder.name, "name": name, "email": email})

    return profiles


def select_chrome_profile(cfg: dict) -> str:
    """
    Si ya hay un perfil guardado en config.json lo usa directamente.
    Si no, muestra un menu de seleccion y guarda la eleccion.
    """
    profiles = get_chrome_profiles()

    if not profiles:
        warn("No se encontraron perfiles de Chrome. Usando 'Default'.")
        return "Default"

    # Perfil ya guardado — usarlo sin preguntar
    saved = cfg.get("chrome_profile")
    if saved and any(p["folder"] == saved for p in profiles):
        p = next(p for p in profiles if p["folder"] == saved)
        label = p["name"] + (f" ({p['email']})" if p["email"] else "")
        step(f"Perfil de Chrome: [cyan]{label}[/cyan]  [dim](config.json)[/dim]")
        return saved

    # Primera vez — mostrar menu
    console.print("\n[bold]Selecciona el perfil de Chrome donde tienes Falcon:[/bold]\n")

    table = Table(show_header=True, header_style="bold cyan", box=None, padding=(0, 3))
    table.add_column("#",       style="bold",  width=3)
    table.add_column("Perfil",  style="cyan")
    table.add_column("Cuenta",  style="dim")

    for i, p in enumerate(profiles, 1):
        table.add_row(str(i), p["name"], p["email"])

    console.print(table)
    console.print()

    while True:
        raw = input(f"Numero (1-{len(profiles)}): ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(profiles):
            chosen = profiles[int(raw) - 1]
            break
        console.print("[red]Numero no valido, intenta de nuevo.[/red]")

    cfg["chrome_profile"] = chosen["folder"]
    save_config(cfg)
    ok(f"Perfil guardado: {chosen['name']}  [dim](edita config.json para cambiar)[/dim]\n")
    return chosen["folder"]


# ─────────────────────────────────────────────
#  CONTROL DE CHROME
# ─────────────────────────────────────────────

def find_chrome_exe() -> str | None:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def is_debug_port_open() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", REMOTE_DEBUG_PORT)) == 0


def is_chrome_running() -> bool:
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq chrome.exe", "/NH"],
        capture_output=True, text=True
    )
    return "chrome.exe" in result.stdout


def close_chrome():
    # Cierra Chrome, elimina archivos de bloqueo de perfil y espera a que todo termine.
    subprocess.run(["taskkill", "/IM", "chrome.exe", "/F"], capture_output=True)
    for _ in range(15):
        time.sleep(1)
        if not is_chrome_running():
            break
    else:
        err("No se pudo cerrar Chrome. Cierralo manualmente e intenta de nuevo.")

    # Eliminar archivos de bloqueo que impiden que Chrome inicie con el puerto de debug
    user_data = get_chrome_user_data_dir()
    for lock in ["SingletonLock", "SingletonCookie", "SingletonSocket"]:
        lock_path = user_data / lock
        if lock_path.exists():
            try:
                lock_path.unlink()
            except Exception:
                pass
    time.sleep(1)


def open_chrome_with_debug(profile_folder: str) -> bool:
    """Abre Chrome con el perfil indicado y el puerto de depuracion habilitado."""
    chrome_exe = find_chrome_exe()
    if not chrome_exe:
        err("Chrome no encontrado. Verifica que este instalado.")

    step(f"Lanzando Chrome (perfil: {profile_folder})...")
    sys.stdout.flush()

    subprocess.Popen([
        chrome_exe,
        f"--remote-debugging-port={REMOTE_DEBUG_PORT}",
        f"--user-data-dir={get_chrome_user_data_dir()}",
        f"--profile-directory={profile_folder}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-mode",
        "about:blank",
    ])

    # Esperar hasta 45 segundos a que Chrome exponga el puerto de debug
    timeout = 45
    with Progress(SpinnerColumn(), TextColumn("[cyan]{task.description}"),
                  console=console, transient=True) as progress:
        task = progress.add_task(f"Iniciando Chrome... (0/{timeout}s)", total=timeout)
        for i in range(timeout):
            time.sleep(1)
            if is_debug_port_open():
                return True
            progress.update(task, advance=1,
                            description=f"Iniciando Chrome... ({i+1}/{timeout}s)")
    return False


def prepare_chrome():
    """
    Verifica que Chrome este corriendo con el puerto de depuracion activo.
    Si no, muestra instrucciones claras y espera a que el usuario lo inicie.
    """
    if is_debug_port_open():
        ok("Chrome con depuracion detectado")
        return

    console.print(Panel(
        "[bold yellow]Chrome no esta listo para conectarse[/bold yellow]\n\n"
        "Antes de continuar necesitas abrir Chrome con el modo de depuracion.\n\n"
        "[bold]Paso 1:[/bold] Ejecuta [cyan]iniciar_falcon.bat[/cyan] que esta en esta carpeta.\n"
        "[bold]Paso 2:[/bold] Espera a que Chrome abra con tu perfil.\n"
        "[bold]Paso 3:[/bold] Inicia sesion en Falcon si es necesario.\n"
        "[bold]Paso 4:[/bold] Regresa aqui y presiona Enter.",
        border_style="yellow",
        title="Accion requerida"
    ))

    while True:
        input("Presiona Enter cuando Chrome este listo...")
        if is_debug_port_open():
            ok("Chrome con depuracion detectado")
            return
        warn("Puerto de depuracion (9222) aun no responde. Verifica que Chrome se haya abierto desde el .bat.")


def connect_driver() -> webdriver.Chrome:
    """Conecta Selenium al Chrome abierto via Remote Debugging."""
    options = webdriver.ChromeOptions()
    options.add_experimental_option("debuggerAddress", f"127.0.0.1:{REMOTE_DEBUG_PORT}")
    try:
        return webdriver.Chrome(options=options)
    except WebDriverException as e:
        err(f"No se pudo conectar a Chrome: {e}")


# ─────────────────────────────────────────────
#  DASHBOARD Y WIDGETS
# ─────────────────────────────────────────────

def is_session_active(driver: webdriver.Chrome) -> bool:
    url = driver.current_url
    return "falcon.us-2.crowdstrike.com" in url and "login" not in url


def wait_for_login(driver: webdriver.Chrome) -> bool:
    """
    Muestra un spinner mientras espera que el usuario complete el login.
    En cuanto detecta que la URL ya no es de login, avanza automaticamente.
    """
    max_wait = LOGIN_WAIT_MINUTES * 60
    interval = 5
    elapsed  = 0

    with Progress(SpinnerColumn(), TextColumn("[bold yellow]{task.description}"),
                  console=console, transient=True) as progress:
        task = progress.add_task("Esperando que inicies sesion en Falcon...", total=max_wait)
        while elapsed < max_wait:
            if is_session_active(driver):
                return True
            time.sleep(interval)
            elapsed += interval
            m, s = divmod(max_wait - elapsed, 60)
            progress.update(task, advance=interval,
                            description=f"Esperando login en Falcon... ({m}m {s}s restantes)")
    return False


def _user_pressed_enter() -> bool:
    """Verifica sin bloquear si el usuario presiono Enter (Windows only)."""
    if msvcrt.kbhit():
        key = msvcrt.getch()
        if key in (b"\r", b"\n"):
            return True
        # Descarta otras teclas y sigue
    return False


def wait_for_dashboard(driver: webdriver.Chrome):
    """
    Espera activamente a que los widgets TOTAL del dashboard terminen de cargar.

    Estrategia hibrida:
      1. Espera DASHBOARD_MIN_WAIT_SEC fijos para que React lance las queries
         (evita falsos positivos en el gap entre mounting y Searching...).
      2. Cada DASHBOARD_POLL_SEC segundos verifica via JS que:
         - Los 3 widgets TOTAL esten presentes en el Shadow DOM.
         - Cada widget TOTAL tenga filas de datos reales (tr) en su contenedor.
         - Ningun widget TOTAL muestre texto de carga activa.
      3. Si todos estan listos -> avanza automaticamente.
      4. El usuario puede presionar Enter en CUALQUIER MOMENTO para continuar.
      5. Si pasan DASHBOARD_MAX_WAIT_SEC segundos sin exito -> pide Enter explicito.
    """
    # JavaScript que verifica especificamente los widgets TOTAL
    js_check = """
    var totalTitles = arguments[0];   // solo los 3 titulos TOTAL
    var dashboard = document.querySelector('logscale-dashboard');
    if (!dashboard || !dashboard.shadowRoot) {
        return {ready: false, found: 0, total: totalTitles.length,
                loading: false, withData: 0, reason: 'no_shadow'};
    }
    var shadow = dashboard.shadowRoot;
    var h2s = shadow.querySelectorAll('h2.truncate');

    var widgetsWithData = 0;
    var widgetsLoading  = 0;
    var widgetsFound    = 0;

    for (var i = 0; i < h2s.length; i++) {
        var txt = h2s[i].textContent.trim();
        var isTotalWidget = false;
        for (var j = 0; j < totalTitles.length; j++) {
            if (txt === totalTitles[j]) { isTotalWidget = true; break; }
        }
        if (!isTotalWidget) continue;

        widgetsFound++;

        // Subir al contenedor del widget (4 niveles, igual que find_widget_element)
        var container = h2s[i];
        for (var k = 0; k < 4; k++) {
            if (container.parentElement) container = container.parentElement;
        }

        // Verificar texto de carga activa en este widget especifico
        var widgetText = container.textContent || '';
        if (widgetText.indexOf('Searching') !== -1 ||
            widgetText.indexOf('Loading')   !== -1) {
            widgetsLoading++;
            continue;
        }

        // Verificar que tiene filas de datos reales (tr)
        var rows = container.querySelectorAll('tr');
        if (rows.length > 1) {   // >1 porque la primera fila suele ser el header
            widgetsWithData++;
        }
    }

    var ready = widgetsFound    >= totalTitles.length &&
                widgetsLoading  === 0                 &&
                widgetsWithData >= totalTitles.length;

    return {
        ready:    ready,
        found:    widgetsFound,
        total:    totalTitles.length,
        loading:  widgetsLoading > 0,
        withData: widgetsWithData,
        reason:   ready ? 'ok'
                  : widgetsLoading > 0 ? 'loading'
                  : widgetsFound < totalTitles.length ? 'missing_widgets'
                  : 'no_data'
    };
    """

    start_time = time.time()
    iteration  = 0
    found      = 0
    total      = len(CSV_WIDGET_TITLES)
    loading    = False
    with_data  = 0
    reason     = "?"

    console.print(
        "[dim]  → Presiona [bold]Enter[/bold] en cualquier momento "
        "para continuar manualmente si ves que el dashboard cargó.[/dim]"
    )

    with Progress(SpinnerColumn(), TextColumn("[cyan]{task.description}"),
                  console=console, transient=True) as progress:
        task_id = progress.add_task("Esperando carga inicial del dashboard...", total=None)

        while True:
            iteration += 1
            elapsed = time.time() - start_time

            # Verificar si el usuario presiono Enter en cualquier momento
            if _user_pressed_enter():
                ok(f"Continuando por indicacion del usuario ({elapsed:.0f}s)")
                return

            # Espera minima antes de empezar a verificar (evita falsos positivos)
            if elapsed < DASHBOARD_MIN_WAIT_SEC:
                remaining_min = DASHBOARD_MIN_WAIT_SEC - elapsed
                progress.update(
                    task_id,
                    description=(
                        f"Espera inicial del dashboard...  "
                        f"[dim]({remaining_min:.0f}s antes de verificar — Enter para saltear)[/dim]"
                    )
                )
                time.sleep(1)
                continue

            # Intentar deteccion via Selenium
            try:
                result = driver.execute_script(js_check, CSV_WIDGET_TITLES)
            except Exception as e:
                result = {"ready": False, "found": 0, "total": len(CSV_WIDGET_TITLES),
                          "loading": False, "withData": 0, "reason": str(e)}

            found     = result.get("found",    0)
            total     = result.get("total",    len(CSV_WIDGET_TITLES))
            loading   = result.get("loading",  False)
            ready     = result.get("ready",    False)
            with_data = result.get("withData", 0)
            reason    = result.get("reason",   "?")

            if loading:
                estado_str = "[yellow]cargando...[/yellow]"
            elif reason == "no_shadow":
                estado_str = "[yellow]shadow DOM no listo[/yellow]"
            elif reason == "missing_widgets":
                estado_str = f"[yellow]widgets no encontrados ({found}/{total})[/yellow]"
            elif with_data < total:
                estado_str = f"[yellow]esperando datos ({with_data}/{total})[/yellow]"
            else:
                estado_str = "[green]datos listos[/green]"

            progress.update(
                task_id,
                description=(
                    f"Widgets TOTAL: [cyan]{found}/{total}[/cyan]  "
                    f"Datos: [cyan]{with_data}/{total}[/cyan]  "
                    f"{estado_str}  "
                    f"[dim]({elapsed:.0f}s | {reason})[/dim]"
                )
            )

            if ready:
                ok(f"Dashboard listo ({elapsed:.0f}s — {iteration} verificaciones)")
                return

            # Si se agoto el tiempo -> pedir Enter al usuario
            if elapsed >= DASHBOARD_MAX_WAIT_SEC:
                break

            time.sleep(DASHBOARD_POLL_SEC)

    # -- Fallback manual --
    elapsed = time.time() - start_time
    console.print(Panel(
        f"[bold yellow]No se detecto la carga completa del dashboard "
        f"en {elapsed:.0f}s[/bold yellow]\n\n"
        "El script no pudo confirmar que los widgets TOTAL terminaron de cargar.\n"
        "Cuando Falcon haya cargado los datos, presiona "
        "[bold]Enter[/bold] para continuar.\n\n"
        f"[dim]Ultima verificacion: {found}/{total} widgets encontrados, "
        f"{with_data}/{total} con datos, cargando: {loading}, motivo: {reason}[/dim]",
        border_style="yellow",
        title="Accion requerida — Dashboard"
    ))
    input("Presiona Enter cuando el dashboard haya cargado completamente...")
    ok("Continuando con las capturas (Enter del usuario)")


def find_widget_element(driver: webdriver.Chrome, title_text: str):
    """
    Busca el contenedor del widget dentro del Shadow DOM de logscale-dashboard.
    Devuelve el elemento INTERSECTION-OBSERVER que contiene header + tabla.
    """
    js = """
    var titleText = arguments[0];
    var dashboard = document.querySelector('logscale-dashboard');
    if (!dashboard || !dashboard.shadowRoot) return null;

    var shadow = dashboard.shadowRoot;
    var h2s = shadow.querySelectorAll('h2.truncate');

    for (var i = 0; i < h2s.length; i++) {
        if (h2s[i].textContent.trim() === titleText) {
            // Subir 4 niveles: H2 -> LINK-BUTTON -> DIV -> DIV -> INTERSECTION-OBSERVER
            var container = h2s[i];
            for (var j = 0; j < 4; j++) {
                if (container.parentElement) container = container.parentElement;
            }
            return container;
        }
    }
    return null;
    """
    try:
        element = driver.execute_script(js, title_text)
        if element:
            size = element.size
            console.print(f"         [dim]Encontrado en Shadow DOM ({size['width']}x{size['height']}px)[/dim]")
            return element
    except Exception as e:
        console.print(f"         [dim]Error buscando widget: {e}[/dim]")
    return None


def capture_widget(driver: webdriver.Chrome, title: str, index: int, total: int, output_dir: Path,
                   csv_widget_title: str = None) -> bool:
    """
    Localiza un widget, espera a que cargue sus datos, toma screenshot
    de pagina completa y recorta solo el area del widget.
    """
    from PIL import Image

    console.print(f"\n[bold][{index}/{total}][/bold]   Buscando widget [cyan]{title}[/cyan]...")

    widget = find_widget_element(driver, title)
    if not widget:
        console.print(f"         [bold red]No encontrado[/bold red] — verifica el titulo en WIDGET_TITLES")
        return False

    # Scroll al widget para que sea visible en pantalla
    driver.execute_script("arguments[0].scrollIntoView({behavior:'instant',block:'start'});", widget)
    time.sleep(2)

    # Esperar a que el widget termine de cargar (desaparece "Searching...")
    for attempt in range(15):
        widget_text = widget.text or ""
        if "Searching" not in widget_text and "Loading" not in widget_text:
            break
        if attempt == 0:
            console.print("         [dim]Esperando que el widget cargue datos...[/dim]")
        time.sleep(1)
    time.sleep(1)

    # Obtener la posicion y tamano del widget relativa al viewport
    rect = driver.execute_script("""
        var rect = arguments[0].getBoundingClientRect();
        return {
            x: Math.round(rect.x),
            y: Math.round(rect.y),
            w: Math.round(rect.width),
            h: Math.round(rect.height)
        };
    """, widget)

    # Detectar los limites reales del contenido via JavaScript:
    # 1. Ancho: borde derecho de la ultima columna de datos
    # 2. Alto: borde superior de la paginacion (para excluir "1 2 3 4 ... 88")
    crop_info = driver.execute_script("""
        var widget = arguments[0];
        var widgetRect = widget.getBoundingClientRect();
        var result = {contentRight: 0, paginationTop: 0};

        // Buscar todas las celdas/headers de la tabla para encontrar el borde derecho
        var allCells = widget.querySelectorAll('th, td, [role="cell"], [role="columnheader"]');
        allCells.forEach(function(cell) {
            var r = cell.getBoundingClientRect();
            if (r.right > result.contentRight && r.width > 10) {
                result.contentRight = Math.round(r.right);
            }
        });

        // Si no encontro celdas, buscar spans/divs con numeros (los valores de la tabla)
        if (result.contentRight === 0) {
            var spans = widget.querySelectorAll('span, div');
            spans.forEach(function(s) {
                var text = s.textContent.trim();
                if (/^\\d{2,}$/.test(text)) {  // numeros de 2+ digitos = datos de la tabla
                    var r = s.getBoundingClientRect();
                    if (r.right > result.contentRight) result.contentRight = Math.round(r.right);
                }
            });
        }

        // Buscar la paginacion (los numeros de pagina como "1 2 3 4 5 6 7 ... 88")
        var links = widget.querySelectorAll('a, button, [role="link"]');
        links.forEach(function(link) {
            var text = link.textContent.trim();
            if (text === '1' || text === '2' || text === '...' || /^\\d+$/.test(text)) {
                var parent = link.parentElement;
                if (parent) {
                    var siblings = parent.querySelectorAll('a, button, [role="link"]');
                    // Si el padre tiene 5+ links numericos, es paginacion
                    if (siblings.length >= 5) {
                        var r = parent.getBoundingClientRect();
                        if (result.paginationTop === 0 || r.top < result.paginationTop) {
                            result.paginationTop = Math.round(r.top);
                        }
                    }
                }
            }
        });

        return result;
    """, widget)

    # Tomar screenshot de toda la ventana
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_path = output_dir / f"_temp_full_{timestamp}.png"
    driver.save_screenshot(str(temp_path))

    # Multiplicar por device pixel ratio para pantallas HiDPI
    dpr = driver.execute_script("return window.devicePixelRatio || 1;")

    img = Image.open(temp_path)
    left   = max(0, int(rect["x"] * dpr))
    top    = max(0, int(rect["y"] * dpr))
    right  = min(img.width,  int((rect["x"] + rect["w"]) * dpr))
    bottom = min(img.height, int((rect["y"] + rect["h"]) * dpr))

    # Ajustar ancho: recortar justo despues de la ultima columna de datos
    if crop_info["contentRight"] > 0:
        content_right = min(right, int(crop_info["contentRight"] * dpr) + 30)  # +30px padding
    elif rect["w"] > 1000:
        content_right = left + int((right - left) * 0.45)
    else:
        content_right = right

    # Ajustar alto: cortar justo antes de la paginacion
    if crop_info["paginationTop"] > 0:
        content_bottom = min(bottom, int(crop_info["paginationTop"] * dpr) - 5)
    else:
        content_bottom = bottom

    cropped = img.crop((left, top, content_right, content_bottom))

    filename = output_dir / f"{title.replace(' ', '_')}_{timestamp}.png"
    cropped.save(str(filename))

    # Borrar el screenshot temporal
    temp_path.unlink(missing_ok=True)

    ok(f"Captura guardada: [cyan]{filename.name}[/cyan]  ({cropped.width}x{cropped.height}px)")

    # --- DESCARGA DE CSV ---
    step("Iniciando descarga de CSV...")
    # Tomar snapshot ANTES de los clics para evitar race condition
    downloads_dir = get_downloads_folder()
    initial_csvs = snapshot_csvs(downloads_dir)
    step(f"  Snapshot inicial: {len(initial_csvs)} CSVs en {downloads_dir}")

    # Usar el widget TOTAL para el CSV si se especifica uno diferente
    csv_title = csv_widget_title if csv_widget_title else title
    csv_widget = find_widget_element(driver, csv_title) if csv_widget_title else widget
    if csv_widget_title and not csv_widget:
        warn(f"No se encontro el widget para CSV: {csv_title}")
        return True  # La captura fue exitosa, solo falla el CSV

    step("  1. Abriendo menu del widget (3 puntos)...")
    click_success = driver.execute_script("""
        var widget = arguments[0];  // puede ser el widget TOTAL
        var titleH2 = widget.querySelector('h2.truncate');
        
        var header = titleH2;
        for(var i=0; i<4; i++) {
            if(header && header.parentElement) {
                header = header.parentElement;
                // Asumimos que el header tiene el H2 y los botones de accion
                if(header.querySelectorAll('button').length > 0) {
                    break;
                }
            }
        }
        
        var clickables = (header || widget).querySelectorAll('button, [role="button"], a');
        var menuBtn = null;
        
        // 1. Intentar por texto o aria-label
        for(var i=0; i<clickables.length; i++) {
            var el = clickables[i];
            var aria = (el.getAttribute('aria-label') || '').toLowerCase();
            var tit = (el.getAttribute('title') || '').toLowerCase();
            if (aria.includes('action') || aria.includes('menu') || aria.includes('more') || 
                tit.includes('action') || tit.includes('menu') || tit.includes('more')) {
                menuBtn = el;
                break;
            }
        }
        
        // 2. Si no, buscar el elemento clickeable mas a la derecha en el header
        if (!menuBtn && clickables.length > 0) {
            var maxRight = -1;
            for(var i=0; i<clickables.length; i++) {
                var rect = clickables[i].getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0 && rect.right > maxRight) {
                    maxRight = rect.right;
                    menuBtn = clickables[i];
                }
            }
        }
        
        if (menuBtn) {
            menuBtn.click();
            return true;
        }
        return false;
    """, csv_widget)

    if not click_success:
        warn("No se pudo encontrar el boton de menu (los 3 puntitos) en el widget.")
    else:
        step("  2. Seleccionando 'Export to File'...")
        exported = False
        for attempt in range(10):
            time.sleep(1)
            found = driver.execute_script("""
                function walkExport(root) {
                    if(!root) return false;
                    
                    var items = root.querySelectorAll('[role="menuitem"], .menu-item, li, button, a, div, span');
                    for(var i=0; i<items.length; i++) {
                        var text = (items[i].textContent || "").trim();
                        if (text === 'Export to File' || text === 'Export to file') {
                            var target = items[i].closest('button, a, [role="menuitem"], li') || items[i];
                            var rect = target.getBoundingClientRect();
                            if (rect.width > 0 && rect.height > 0) {
                                target.click();
                                return true;
                            }
                        }
                    }
                    
                    var all = root.querySelectorAll('*');
                    for(var i=0; i<all.length; i++) {
                        if (all[i].shadowRoot) {
                            if (walkExport(all[i].shadowRoot)) return true;
                        }
                    }
                    return false;
                }
                return walkExport(document) || walkExport(arguments[0].shadowRoot);
            """, csv_widget)
            
            if found:
                exported = True
                break
                
        if not exported:
            warn("No se pudo hacer clic en 'Export to File'.")
        else:
            step("  3. Confirmando descarga (clic en 'Export')...")
            confirmed = False
            for attempt in range(10):
                time.sleep(1)
                found = driver.execute_script("""
                    function walkConfirm(root) {
                        if(!root) return false;
                        
                        var buttons = root.querySelectorAll('button');
                        for(var i=buttons.length-1; i>=0; i--) {
                            var txt = (buttons[i].textContent || "").trim();
                            if (txt === 'Export') {
                                var rect = buttons[i].getBoundingClientRect();
                                if (rect.width > 0 && rect.height > 0 && !buttons[i].disabled) {
                                    // Evitar clickear el boton de menu original
                                    var aria = (buttons[i].getAttribute('aria-label') || '').toLowerCase();
                                    if (!aria.includes('action')) {
                                        buttons[i].click();
                                        return true;
                                    }
                                }
                            }
                        }
                        
                        var all = root.querySelectorAll('*');
                        for(var i=0; i<all.length; i++) {
                            if (all[i].shadowRoot) {
                                if (walkConfirm(all[i].shadowRoot)) return true;
                            }
                        }
                        return false;
                    }
                    return walkConfirm(document);
                """)
                
                if found:
                    confirmed = True
                    break
                    
            if not confirmed:
                warn("No se encontro el boton final de 'Export' en el modal.")
            else:
                # Mover el CSV a Exceles/ (un nivel arriba de Capturas/)
                wait_for_download_and_move(downloads_dir, CSV_DEST_DIR, initial_csvs=initial_csvs)

    return True


# ─────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────

def main():
    console.print(Panel.fit(
        "[bold cyan]CrowdStrike Falcon — Screenshot Tool[/bold cyan]\n"
        "[dim]Widgets: ID 4740 · ID 4776 · ID 4625[/dim]",
        border_style="cyan"
    ))
    console.print()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CSV_DEST_DIR.mkdir(parents=True, exist_ok=True)
    step(f"Capturas se guardaran en: [dim]{OUTPUT_DIR}[/dim]")
    step(f"CSVs se moveran a:        [dim]{CSV_DEST_DIR}[/dim]")

    # 1. Elegir perfil de Chrome
    cfg = load_config()
    profile_folder = select_chrome_profile(cfg)
    console.print()

    # 2. Preparar Chrome con depuracion
    prepare_chrome()

    # 3. Conectar Selenium
    driver = connect_driver()

    try:
        # 4. Navegar al dashboard
        step("Navegando al dashboard de Falcon...")
        driver.get(DASHBOARD_URL)
        time.sleep(3)

        # 5. Verificar o esperar sesion
        if not is_session_active(driver):
            console.print(Panel(
                "[bold yellow]Sesion no detectada[/bold yellow]\n\n"
                "Inicia sesion en la ventana de Chrome que se abrio.\n"
                f"El script avanzara automaticamente cuando detecte que entraste.\n"
                f"[dim]Tiempo maximo de espera: {LOGIN_WAIT_MINUTES} minutos[/dim]",
                border_style="yellow"
            ))
            if not wait_for_login(driver):
                err("Tiempo de espera agotado. Vuelve a ejecutar el script.")

        ok("Sesion activa en CrowdStrike Falcon")

        # 6. Asegurar que estamos en el dashboard correcto
        if DASHBOARD_URL.split("?")[0] not in driver.current_url.split("?")[0]:
            step("Redirigiendo al dashboard...")
            driver.get(DASHBOARD_URL)
            time.sleep(3)

        # 7. Esperar carga del dashboard
        wait_for_dashboard(driver)
        ok("Dashboard listo")

        # 8. Capturar widgets
        console.print()
        console.print("[bold]Iniciando capturas...[/bold]")
        results = {}
        for i, (title, csv_title) in enumerate(zip(WIDGET_TITLES, CSV_WIDGET_TITLES), 1):
            results[title] = capture_widget(driver, title, i, len(WIDGET_TITLES), OUTPUT_DIR,
                                            csv_widget_title=csv_title)
            time.sleep(0.5)

        # 9. Resumen final
        exitosos = sum(results.values())
        console.print()
        console.print("=" * 46)
        for title, ok_result in results.items():
            estado = "[bold green]OK  [/bold green]" if ok_result else "[bold red]FAIL[/bold red]"
            console.print(f"  {estado}  {title}")
        console.print("=" * 46)
        console.print(f"  [bold cyan]{exitosos}/{len(WIDGET_TITLES)} capturas completadas[/bold cyan]")
        console.print("=" * 46)

        if exitosos < len(WIDGET_TITLES):
            console.print()
            warn("Algunos widgets no fueron encontrados.")
            step("Posibles causas:")
            step("  - El titulo del widget en Falcon es diferente al configurado en WIDGET_TITLES")
            step("  - El dashboard no termino de cargar (aumenta DASHBOARD_LOAD_SEC)")

        console.print()
        input("Presiona Enter para cerrar...")

    finally:
        driver.quit()
        step("Sesion de Selenium cerrada. Chrome sigue abierto.")


if __name__ == "__main__":
    main()
