"""
    Hola! Esta es una automatización para las tablas del reporte Brute Force, 
    este script genera dos hojas por cada archivo CSV encontrado en la carpeta.

    ARCHIVOS NECESARIOS:

    1. El archivo "Inventario_Completo.csv". (Este es el inventario completo descargado de FALCON)
    2. Los archivos CSV crudos de las alertas que comienzan con "id-" (Descargadas del dashboard de FALCON)

    IMPORTANTE:

    1. En caso de no tener el archivo "Inventario_Completo.csv", el script no podrá generar las tablas.
    2. En caso de no tener los archivos CSV crudos de las alertas, el script no podrá generar las tablas.

    Recuerda que puedes usar Requriments.txt para poder instalar las librerías necesarias.

    SALUDOS! :)

"""

import os
import re
import sys
import io
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter
from rich.console import Console
from rich.panel import Panel

# Rich con salida UTF-8 forzada (evita errores cp1252 en terminales Windows)
console = Console(file=io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace"))

# ──────────────────────────────────────────────
# CONFIGURACIÓN
# ──────────────────────────────────────────────

SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))   # = raiz del proyecto
EXCELES_DIR  = os.path.join(SCRIPT_DIR, "Exceles")          # CSVs y XLSXs

HEADER_COLOR   = "009A49"   # verde de encabezados
HEADER_FONT    = "Helvetica"    # Helvetica → Arial como equivalente disponible en Excel
HEADER_SIZE    = 8
DATA_FONT_SIZE = 8

BORDER_STYLE = "thin"

# Regex para detectar los CSVs de alertas
CSV_PATTERN = re.compile(r'^id-(\d+)-\((.+?)\)(?:-total)?\.csv$', re.IGNORECASE)

# IDs esperados
EXPECTED_IDS = {"4740", "4776", "4625"}

# El CSV con IP Origen propia
ID_WITH_IP_ORIGEN = "4625"

# ──────────────────────────────────────────────
# UTILIDADES DE FORMATO
# ──────────────────────────────────────────────

def make_border():
    side = Side(style=BORDER_STYLE)
    return Border(left=side, right=side, top=side, bottom=side)

def header_style():
    return {
        "font": Font(name=HEADER_FONT, size=HEADER_SIZE, bold=True, color="FFFFFF"),
        "fill": PatternFill("solid", fgColor=HEADER_COLOR),
        "alignment": Alignment(horizontal="center", vertical="center", wrap_text=True),
        "border": make_border(),
    }

def data_style():
    return {
        "font": Font(name=HEADER_FONT, size=DATA_FONT_SIZE),
        "alignment": Alignment(horizontal="center", vertical="center", wrap_text=True),
        "border": make_border(),
    }

def apply_styles(cell, styles: dict):
    for attr, value in styles.items():
        setattr(cell, attr, value)

# ──────────────────────────────────────────────
# FORMATEO DEL NOMBRE DE SALIDA
# ──────────────────────────────────────────────

def format_output_name(csv_filename: str) -> str:
    """
    id-4740-(bloqueo-de-cuenta).csv
    -> ID 4740 (Bloqueo de Cuenta).xlsx
    Las palabras 'de', 'del', 'la', 'el', 'y' van en minúsculas.
    """
    LOWERCASE_WORDS = {"de", "del", "la", "el", "y", "a", "en", "ntlm"}
    m = CSV_PATTERN.match(csv_filename)
    if not m:
        raise ValueError(f"Nombre de archivo inesperado: {csv_filename}")
    id_num   = m.group(1)
    raw_name = m.group(2)                         # bloqueo-de-cuenta
    words    = raw_name.split("-")
    pretty   = " ".join(
        w if w.lower() in LOWERCASE_WORDS else w.capitalize()
        for w in words
    )
    return f"ID {id_num} ({pretty}).xlsx"

def sheet1_name(id_num: str) -> str:
    return f"ID {id_num}"

# ──────────────────────────────────────────────
# CARGA DEL INVENTARIO
# ──────────────────────────────────────────────

def load_inventory(path: str) -> pd.DataFrame:
    with console.status(
        f"[bold cyan]Cargando inventario:[/] [dim]{os.path.basename(path)}[/]",
        spinner="dots"
    ):
        df = pd.read_csv(path, dtype=str, low_memory=False, encoding="latin-1")
        df.columns = [c.strip() for c in df.columns]
        df["_hostname_lower"] = df["Hostname"].str.strip().str.lower()
    console.print(f"  [green]✓[/] Inventario cargado [dim]({len(df):,} hosts)[/]")
    return df

def lookup_host(inventory: pd.DataFrame, hostname: str) -> pd.Series | None:
    """Devuelve la primera fila que coincida con el hostname (case-insensitive)."""
    if not hostname or str(hostname).strip() in ("", "nan"):
        return None
    key = str(hostname).strip().lower()
    matches = inventory[inventory["_hostname_lower"] == key]
    if matches.empty:
        return None
    return matches.iloc[0]

def safe(val) -> str:
    """Convierte a str y devuelve '' si es NaN."""
    if val is None:
        return ""
    s = str(val).strip()
    return "" if s.lower() == "nan" else s

# ──────────────────────────────────────────────
# ENRIQUECIMIENTO DE CELDAS
# ──────────────────────────────────────────────

def enrich_ip_origen_from_workstation(inventory: pd.DataFrame, workstation: str) -> str:
    """
    Para id-4740 e id-4776: IP Origen derivada del hostname de Estación de trabajo.
    Busca en Local IP del inventario.
    """
    row = lookup_host(inventory, workstation)
    if row is None:
        return "No se identificó IP\nAgente Falcon: No"
    local_ip = safe(row.get("Local IP", ""))
    if local_ip:
        return f"{local_ip}\nAgente Falcon: Sí"
    else:
        return "No se identificó IP\nAgente Falcon: Sí"

def enrich_ip_origen_from_ip(inventory: pd.DataFrame, ip_value: str) -> str:
    """
    Para id-4625: IP Origen ya viene del CSV.
    Busca ese valor en la columna Local IP del inventario.
    """
    display_ip = str(ip_value).strip() if ip_value and str(ip_value).strip() not in ("", "nan") else "-"
    if display_ip == "-":
        return f"-\nAgente Falcon: No"
    # Buscar la IP en la columna Local IP
    matches = inventory[inventory["Local IP"].str.strip() == display_ip]
    if matches.empty:
        return f"{display_ip}\nAgente Falcon: No"
    else:
        return f"{display_ip}\nAgente Falcon: Sí"

def enrich_workstation(inventory: pd.DataFrame, hostname: str, use_host_group: bool = False, include_last_seen: bool = False) -> str:
    """
    Enriquece Estación de trabajo / Hostname Origen / Hostname Destino.
    Orden de líneas:
        1. Hostname (valor del CSV)
        2. OS Version
        3. Host Groups (primer elemento, sin 'Servers' / 'Servidores')
        4. AD: SÍ / AD: No
        5. (Dominio)
    """
    display = str(hostname).strip() if hostname and str(hostname).strip() not in ("", "nan") else "-"
    row = lookup_host(inventory, hostname)
    if row is None:
        return f"{display}\nAD: No"
    os_ver     = safe(row.get("OS Version", ""))
    
    full_host_groups = safe(row.get("Host Groups", row.get("Host Group", ""))) or "-"
    if "servers" in full_host_groups.lower() or "servidores" in full_host_groups.lower():
        third_val = "-"
    else:
        third_val = full_host_groups.split(',')[0].strip()
        
    domain     = safe(row.get("Domain", ""))
    lines = [
        display,
        os_ver if os_ver else "-",
        third_val,
        "AD: SÍ",
        f"({domain})" if domain else "(-)",
    ]
    
    if include_last_seen:
        last_seen = get_last_seen(inventory, hostname)
        lines.append("Ultima conexión:")
        lines.append(last_seen)
        
    return "\n".join(lines)

def get_last_seen(inventory: pd.DataFrame, hostname: str) -> str:
    row = lookup_host(inventory, hostname)
    if row is None:
        return "-"
    val = safe(row.get("Last Seen", ""))
    return val if val else "-"

def enrich_ip_destino(inventory: pd.DataFrame, hostname_destino: str) -> str:
    """IP Destino: cruce por Hostname Destino → Local IP."""
    row = lookup_host(inventory, hostname_destino)
    if row is None:
        return "No se identificó IP\nAgente Falcon: No"
    local_ip = safe(row.get("Local IP", ""))
    if local_ip:
        return f"{local_ip}\nAgente Falcon: Sí"
    else:
        return "No se identificó IP\nAgente Falcon: Sí"

# ──────────────────────────────────────────────
# ESCRITURA DE HOJAS
# ──────────────────────────────────────────────

def write_raw_sheet(ws, df: pd.DataFrame):
    """Hoja 1: copia exacta del CSV, sin ningún formato."""
    # Encabezados
    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=1, column=col_idx, value=col_name)

    # Datos — escribir el valor original (str) tal cual viene del CSV
    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

def write_top10_sheet(ws, top10: pd.DataFrame, inventory: pd.DataFrame, csv_id: str):
    """Hoja 2: Top 10 Eventos enriquecido."""
    hs = header_style()
    ds = data_style()

    has_ip_origen = (csv_id == ID_WITH_IP_ORIGEN)

    # Definir encabezados según tipo de CSV
    if has_ip_origen:
        headers = ["IP Origen", "Nombre de cuenta", "Hostname Origen",
                   "Hostname Destino", "IP Destino", "Eventos"]
    else:
        headers = ["IP Origen", "Nombre de cuenta", "Estación de trabajo",
                   "Hostname Destino", "IP Destino", "Eventos"]

    # Escribir encabezados
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        apply_styles(cell, hs)

    # Detectar nombres reales de columnas en el CSV (pueden variar en tildes/capitalización)
    def find_col(df, *candidates):
        cols_lower = {c.lower().strip(): c for c in df.columns}
        for candidate in candidates:
            if candidate.lower() in cols_lower:
                return cols_lower[candidate.lower()]
        return None

    col_nombre    = find_col(top10, "Nombre de cuenta")
    col_estacion  = find_col(top10, "Estacion de trabajo", "Estación de trabajo")
    col_hostname  = find_col(top10, "Hostname Destino")
    col_eventos   = find_col(top10, "Total de Eventos")
    col_ip_origen = find_col(top10, "IP Origen") if has_ip_origen else None

    # Escribir filas
    for row_idx, (_, row) in enumerate(top10.iterrows(), start=2):
        workstation = str(row.get(col_estacion, "")).strip() if col_estacion else ""
        hostname_d  = str(row.get(col_hostname, "")).strip() if col_hostname else ""
        nombre      = str(row.get(col_nombre, "")).strip() if col_nombre else ""
        eventos_raw = row.get(col_eventos, 0) if col_eventos else 0
        try:
            eventos = int(float(str(eventos_raw)))
        except (ValueError, TypeError):
            eventos = eventos_raw

        # ── IP Origen ──
        if has_ip_origen:
            ip_origen_raw = str(row.get(col_ip_origen, "")).strip() if col_ip_origen else ""
            ip_origen_val = enrich_ip_origen_from_ip(inventory, ip_origen_raw)
        else:
            ip_origen_val = enrich_ip_origen_from_workstation(inventory, workstation)

        # ── Estación de trabajo / Hostname Origen ──
        # Para id-4625: usa Host Group (use_host_group=True)
        workstation_val = enrich_workstation(inventory, workstation, use_host_group=has_ip_origen, include_last_seen=True)

        # ── Hostname Destino ──
        # Para id-4740 e id-4776: usa Host Group (use_host_group=True)
        # Para id-4625: también usa Host Group
        hostname_d_val = enrich_workstation(inventory, hostname_d, use_host_group=True, include_last_seen=False)

        # ── IP Destino ──
        ip_destino_val = enrich_ip_destino(inventory, hostname_d)

        values = [ip_origen_val, nombre, workstation_val, hostname_d_val, ip_destino_val, eventos]

        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            apply_styles(cell, ds)

    # Ajuste de columnas
    col_widths = [22, 22, 30, 30, 22, 12]
    for col_idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    # Altura de filas de datos (para acomodar el wrap)
    ws.row_dimensions[1].height = 30
    for row_idx in range(2, 12):
        ws.row_dimensions[row_idx].height = 80

# ──────────────────────────────────────────────
# PROCESAMIENTO DE UN CSV
# ──────────────────────────────────────────────

def process_csv(csv_path: str, inventory: pd.DataFrame):
    csv_filename = os.path.basename(csv_path)
    m = CSV_PATTERN.match(csv_filename)
    if not m:
        print(f"  [!] No se puede procesar: {csv_filename}")
        return

    id_num = m.group(1)
    output_name = format_output_name(csv_filename)
    output_path = os.path.join(EXCELES_DIR, output_name)

    console.rule(f"[bold white]{csv_filename}[/]", style="green")
    console.print(f"  [dim]Salida:[/] [bold]{output_name}[/]")

    # Leer CSV
    df = pd.read_csv(csv_path, dtype=str)
    df.columns = [c.strip() for c in df.columns]

    # Encontrar columna de eventos
    eventos_col = None
    for c in df.columns:
        if "total" in c.lower() and "evento" in c.lower():
            eventos_col = c
            break
    if eventos_col is None:
        console.print("  [red]✗[/] No se encontró la columna 'Total de Eventos'")
        return

    df[eventos_col] = pd.to_numeric(df[eventos_col], errors="coerce").fillna(0)
    top10 = df.sort_values(by=eventos_col, ascending=False).head(10).copy()

    # Crear Excel
    wb = Workbook()

    # ── Hoja 1: Datos crudos ──
    ws1 = wb.active
    ws1.title = sheet1_name(id_num)
    write_raw_sheet(ws1, df)
    console.print(f"  [green]✓[/] Hoja [bold cyan]'{ws1.title}'[/] — {len(df)} filas")

    # ── Hoja 2: Top 10 ──
    ws2 = wb.create_sheet("Top 10 Eventos")
    write_top10_sheet(ws2, top10, inventory, id_num)
    console.print(f"  [green]✓[/] Hoja [bold cyan]'Top 10 Eventos'[/] — enriquecida")

    wb.save(output_path)
    console.print(f"  [green]✓[/] Guardado: [bold]{output_name}[/]")

# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────

def main():
    console.print()
    console.print(Panel(
        "[bold green]Generador de Reportes[/] [white]— Brute Force[/]",
        style="green",
        expand=False,
        padding=(0, 4),
    ))
    console.print()

    # Buscar CSV de inventario en la raiz del proyecto
    all_root_files = os.listdir(SCRIPT_DIR)
    inventory_path = None
    for fname in all_root_files:
        if fname.lower().endswith('.csv') and not CSV_PATTERN.match(fname):
            inventory_path = os.path.join(SCRIPT_DIR, fname)
            break

    if not inventory_path or not os.path.exists(inventory_path):
        console.print("[bold red]✗ Error:[/] No se encontró un archivo CSV de inventario.")
        sys.exit(1)
        
    inventory = load_inventory(inventory_path)
    console.print()

    # Buscar CSVs de alertas en Exceles/
    os.makedirs(EXCELES_DIR, exist_ok=True)
    all_files = os.listdir(EXCELES_DIR)
    found = {}
    for fname in all_files:
        m = CSV_PATTERN.match(fname)
        if m:
            found[m.group(1)] = fname

    missing = EXPECTED_IDS - set(found.keys())
    if missing:
        console.print(f"\n[yellow]⚠[/]  IDs no encontrados: [bold]{', '.join(sorted(missing))}[/]")
        console.print("CSVs encontrados en la carpeta:")
        for id_num, fname in sorted(found.items()):
            console.print(f"  [cyan]•[/] [{id_num}] {fname}")
        if not found:
            console.print("  [dim](ninguno)[/]")
            sys.exit(1)
        console.print()
        resp = console.input("[yellow]¿Procesar los archivos encontrados?[/] (s/n): ").strip().lower()
        if resp not in ("s", "si", "sí", "y", "yes"):
            console.print("[dim]Operación cancelada.[/]")
            sys.exit(0)
        console.print()

    # Procesar cada CSV encontrado
    for id_num, fname in sorted(found.items()):
        csv_path = os.path.join(EXCELES_DIR, fname)
        process_csv(csv_path, inventory)

    console.print()
    console.rule("[bold green]Proceso completado[/]", style="green")
    console.print()

if __name__ == "__main__":
    main()
