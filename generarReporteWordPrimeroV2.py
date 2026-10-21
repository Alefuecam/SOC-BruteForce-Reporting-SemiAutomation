"""
generar_reporte_word.py
Genera el Reporte Semanal de Brute Force sin depender de win32com.
Dependencias: pip install python-docx docxtpl openpyxl
"""

import os
import glob
import shutil
from datetime import datetime, timedelta

import pandas as pd
import openpyxl
from docxtpl import DocxTemplate
from docx import Document
from docx.shared import Cm, Pt
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.enum.text import WD_ALIGN_PARAGRAPH

# ─────────────────────────────────────────────
# STATUS MAP
# ─────────────────────────────────────────────
STATUS_MAP = {
    '0xc0000064': 'Usuario no existe',
    '0xc000006a': 'Contraseña incorrecta',
    '0xc0000234': 'Cuenta bloqueada',
    '0xc0000071': 'Contraseña expirada',
    '0xc0000072': 'Cuenta deshabilitada',
    '0xc0000224': 'Usuario debe cambiar contraseña',
    '0xc0000070': 'Logon no permitido',
    '0xc00002fa': 'Error interno de autenticación',
    '0xc0000017': 'Recursos insuficientes',
    '0xc00000dc': 'Error en validación',
    '0xc000006d': 'Credenciales inválidas',
}

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def format_status(status_list):
    formatted = []
    for s in status_list:
        s_str = str(s).strip()
        s_lower = s_str.lower()
        if s_lower in STATUS_MAP:
            formatted.append(f"{s_str.upper()}: {STATUS_MAP[s_lower]}")
        else:
            formatted.append(s_str.upper())
    return ", ".join(formatted)


def get_last_monday_and_sunday():
    today = datetime.now()
    days_since_monday = today.weekday()
    last_monday = today - timedelta(days=days_since_monday + 7)
    last_sunday  = today - timedelta(days=days_since_monday + 1)
    return today, last_monday, last_sunday


def format_date_es(dt, is_complete=False):
    meses = ['Enero','Febrero','Marzo','Abril','Mayo','Junio',
             'Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']
    if is_complete:
        return f"{dt.day:02d}-{meses[dt.month - 1]}-{dt.year}"
    return dt.strftime("%d/%m/%Y")


def get_latest_capture(base_dir, id_str):
    pattern = os.path.join(base_dir, 'Capturas', f'*{id_str}*.png')
    files = glob.glob(pattern)
    if not files:
        raise FileNotFoundError(
            f"No se encontró captura para el ID {id_str} en {os.path.join(base_dir, 'Capturas')}"
        )
    return max(files, key=os.path.getmtime)


def get_conclusions_from_excel(excel_path):
    """
    Reads 'Top 10 Eventos' sheet and returns a list of dicts.
    Cells may contain multi-line content; only the first line is used.
    """
    try:
        df = pd.read_excel(excel_path, sheet_name="Top 10 Eventos")
        conclusions = []
        for _, row in df.iterrows():
            def first_line(val):
                s = str(val) if val is not None else ""
                return s.split('\n')[0].strip() if s != 'nan' else ""

            ip_raw   = first_line(row.get("IP Destino", ""))
            host_raw = first_line(row.get("Hostname Destino", ""))
            user_raw = first_line(row.get("Nombre de cuenta", ""))

            conclusions.append({
                "usuario":  user_raw,
                "eventos":  f"{int(row.get('Eventos', 0)):,}",
                "hostname": host_raw,
                "ip":       ip_raw,
            })
        return conclusions
    except Exception as e:
        print(f"  [ERROR] Extrayendo conclusiones de {os.path.basename(excel_path)}: {e}")
        return []


# ─────────────────────────────────────────────
# PLACEHOLDER REPLACEMENT (leaves unknown {{}} untouched)
# ─────────────────────────────────────────────

def replace_placeholder_in_paragraph(para, placeholder, replacement):
    """
    Replaces {{placeholder}} in a paragraph even when the text is split
    across multiple runs. Leaves any other {{...}} tokens untouched.
    """
    full_text = "".join(r.text for r in para.runs)
    token = "{{" + placeholder + "}}"
    if token not in full_text:
        return False

    new_text = full_text.replace(token, replacement)
    # Write the whole paragraph into the first run, clear the rest
    if para.runs:
        para.runs[0].text = new_text
        for run in para.runs[1:]:
            run.text = ""
    return True


def replace_placeholders_in_doc(doc, context):
    """
    Walks every paragraph and table cell in the document and replaces
    only the keys present in context. Unknown {{...}} tokens are left as-is.
    """
    def process_paragraph(para):
        for key, value in context.items():
            replace_placeholder_in_paragraph(para, key, str(value))

    for para in doc.paragraphs:
        process_paragraph(para)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    process_paragraph(para)


# ─────────────────────────────────────────────
# IMAGE INSERTION
# ─────────────────────────────────────────────

def insert_image_at_placeholder(doc, placeholder, img_path, width_cm=17.70):
    """
    Finds {{placeholder}} in the document, replaces the paragraph with
    an inline image at the given width (aspect ratio preserved by python-docx).
    """
    token = "{{" + placeholder + "}}"
    for para in doc.paragraphs:
        full_text = "".join(r.text for r in para.runs)
        if token in full_text:
            # Clear all runs
            for run in para.runs:
                run.text = ""
            # Insert image in a new run
            run = para.add_run()
            run.add_picture(img_path, width=Cm(width_cm))
            print(f"    [OK] Imagen insertada: {placeholder}")
            return True
    print(f"    [WARN] Placeholder {{{{ {placeholder} }}}} no encontrado.")
    return False


# ─────────────────────────────────────────────
# TABLE INSERTION  (from Excel sheet → Word table)
# ─────────────────────────────────────────────

def _set_cell_border(cell, **kwargs):
    """Helper: apply borders to a docx TableCell."""
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement('w:tcBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        tag = OxmlElement(f'w:{edge}')
        props = kwargs.get(edge, {})
        for k, v in props.items():
            tag.set(qn(f'w:{k}'), v)
        tcBorders.append(tag)
    tcPr.append(tcBorders)


def _shade_cell(cell, fill_hex):
    """Helper: shade a table cell with a hex colour (e.g. '1F3864')."""
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement('w:shd')
    shd.set(qn('w:val'),   'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'),  fill_hex)
    tcPr.append(shd)


def insert_table_at_placeholder(doc, placeholder, excel_path, sheet_name="Top 10 Eventos"):
    """
    Reads the given Excel sheet, finds {{placeholder}} in the document,
    and replaces that paragraph with a formatted Word table.
    """
    token = "{{" + placeholder + "}}"

    # --- Read Excel data (raw values only; multiline cells → first line) ---
    wb = openpyxl.load_workbook(excel_path, read_only=True, data_only=True)
    if sheet_name not in wb.sheetnames:
        print(f"    [WARN] Hoja '{sheet_name}' no encontrada en {os.path.basename(excel_path)}.")
        wb.close()
        return False

    ws = wb[sheet_name]
    rows = []
    for row in ws.iter_rows(values_only=True):
        cleaned = []
        for cell in row:
            if cell is None:
                cleaned.append("")
            else:
                cleaned.append(str(cell).strip())
        rows.append(cleaned)
    wb.close()

    if not rows:
        print(f"    [WARN] Hoja '{sheet_name}' está vacía.")
        return False

    # --- Locate the placeholder paragraph ---
    target_para = None
    for para in doc.paragraphs:
        if token in "".join(r.text for r in para.runs):
            target_para = para
            break

    if target_para is None:
        print(f"    [WARN] Placeholder {{{{ {placeholder} }}}} no encontrado.")
        return False

    # --- Build the Word table ---
    num_cols = max(len(r) for r in rows)
    num_rows = len(rows)

    # Insert table AFTER the target paragraph using XML manipulation
    tbl_element = OxmlElement('w:tbl')

    # Table properties: full page width
    tblPr = OxmlElement('w:tblPr')
    tblW  = OxmlElement('w:tblW')
    tblW.set(qn('w:w'),    '9638')   # ~17 cm in twips
    tblW.set(qn('w:type'), 'dxa')
    tblPr.append(tblW)
    tbl_element.append(tblPr)         # will be replaced below via python-docx

    # Use python-docx Document.add_table instead (cleaner)
    # We'll add the table to the document body, then move it after the paragraph
    table = doc.add_table(rows=num_rows, cols=num_cols)
    table.style = 'Table Grid'

    col_width = Cm(17.0 / num_cols)

    for r_idx, row_data in enumerate(rows):
        tr = table.rows[r_idx]
        is_header = (r_idx == 0)
        for c_idx in range(num_cols):
            cell = tr.cells[c_idx]
            cell.width = col_width
            value = row_data[c_idx] if c_idx < len(row_data) else ""
            para  = cell.paragraphs[0]
            # Handle multiline cell values (newline-separated in Excel)
            lines = value.replace('\r\n', '\n').replace('\r', '\n').split('\n')
            from docx.shared import RGBColor
            from docx.oxml import OxmlElement as _OE
            for i, line in enumerate(lines):
                run = para.add_run(line)
                run.font.name = "Calibri"
                run.font.size = Pt(8)
                run.font.bold = is_header
                if is_header:
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                if i < len(lines) - 1:
                    run.add_break()  # line break within cell
            if is_header:
                _shade_cell(cell, '1F3864')  # dark navy header
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Move the table element right after the placeholder paragraph
    target_para._p.addnext(table._tbl)

    # Clear the placeholder text
    for run in target_para.runs:
        run.text = ""

    print(f"    [OK] Tabla insertada: {placeholder} ({num_rows} filas × {num_cols} columnas)")
    return True


# ─────────────────────────────────────────────
# CONCLUSIONS
# ─────────────────────────────────────────────

def insert_conclusions(doc, todas_las_conclusiones):
    """
    Finds {{Conclusiones}} placeholder and replaces it with bullet paragraphs.
    """
    token = "{{Conclusiones}}"
    target_para = None
    for para in doc.paragraphs:
        if token in "".join(r.text for r in para.runs):
            target_para = para
            break

    if target_para is None:
        print("    [WARN] Placeholder {{Conclusiones}} no encontrado.")
        return

    # Clear placeholder
    for run in target_para.runs:
        run.text = ""

    # Insert conclusion paragraphs after the placeholder (in reverse order
    # so that addnext keeps them in the right sequence)
    for item in reversed(todas_las_conclusiones):
        new_para = OxmlElement('w:p')

        # Paragraph properties: list bullet style
        pPr = OxmlElement('w:pPr')
        pStyle = OxmlElement('w:pStyle')
        pStyle.set(qn('w:val'), 'ListBullet')
        pPr.append(pStyle)
        new_para.append(pPr)

        def make_run(text, bold=False):
            r    = OxmlElement('w:r')
            rPr  = OxmlElement('w:rPr')
            rFonts = OxmlElement('w:rFonts')
            rFonts.set(qn('w:ascii'),    'Helvetica')
            rFonts.set(qn('w:hAnsi'),    'Helvetica')
            rPr.append(rFonts)
            sz = OxmlElement('w:sz')
            sz.set(qn('w:val'), '20')   # 10pt = 20 half-points
            rPr.append(sz)
            if bold:
                b = OxmlElement('w:b')
                rPr.append(b)
            r.append(rPr)
            t = OxmlElement('w:t')
            t.set(qn('xml:space'), 'preserve')
            t.text = text
            r.append(t)
            return r

        ip_str = item['ip']
        ip_valid = ip_str and ip_str.lower() not in ["nan", "nat", "desconocido", "none", ""]

        new_para.append(make_run(
            f"Usuario {item['usuario']}, el cual intentó ingresar un total de "
            f"{item['eventos']} al servidor "
        ))
        new_para.append(make_run(item['hostname'], bold=True))
        if ip_valid:
            new_para.append(make_run(f" con la IP {ip_str}."))
        else:
            new_para.append(make_run("."))

        target_para._p.addnext(new_para)

    print(f"    [OK] {len(todas_las_conclusiones)} conclusiones insertadas.")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    base_dir = os.path.abspath(os.path.dirname(__file__))

    # Paths
    template_path = os.path.join(base_dir, 'Plantilla',
                                 'Reporte Semanal de Brute Force Plantilla.docx')
    excel_4625 = os.path.join(base_dir, 'Exceles',
                              'ID 4625 (Intento de Inicio de Sesion Fallido).xlsx')
    excel_4740 = os.path.join(base_dir, 'Exceles',
                              'ID 4740 (Bloqueo de Cuenta).xlsx')
    excel_4776 = os.path.join(base_dir, 'Exceles',
                              'ID 4776 (Validacion de Credenciales ntlm).xlsx')

    # Dates
    today, last_monday, last_sunday = get_last_monday_and_sunday()
    fecha_str   = format_date_es(today, is_complete=False)
    lunes_str   = format_date_es(last_monday, is_complete=True)
    domingo_str = format_date_es(last_sunday,  is_complete=True)

    print(f"Generando reporte para la semana: {lunes_str} al {domingo_str}")

    # ── Read Excel data ──────────────────────────────────────────────────
    print("\nLeyendo archivos Excel...")

    df_4625 = pd.read_excel(excel_4625, sheet_name=0)
    eventos_4625 = f"{int(df_4625.head(10)['Total de Eventos'].sum()):,}"
    estatus_4625 = format_status(df_4625.head(10)['Estatus'].astype(str).unique())
    conclusiones_4625 = get_conclusions_from_excel(excel_4625)

    df_4740 = pd.read_excel(excel_4740, sheet_name=0)
    eventos_4740 = f"{int(df_4740.head(10)['Total de Eventos'].sum()):,}"
    conclusiones_4740 = get_conclusions_from_excel(excel_4740)

    df_4776 = pd.read_excel(excel_4776, sheet_name=0)
    eventos_4776 = f"{int(df_4776.head(10)['Total de Eventos'].sum()):,}"
    estatus_4776 = format_status(df_4776.head(10)['Estatus'].astype(str).unique())
    conclusiones_4776 = get_conclusions_from_excel(excel_4776)

    todas_las_conclusiones = conclusiones_4625 + conclusiones_4740 + conclusiones_4776

    # ── Open template with python-docx (preserves unknown {{}} tokens) ──
    print("\nAbriendo plantilla...")
    doc = Document(template_path)

    # ── Replace known text placeholders ─────────────────────────────────
    print("Reemplazando variables de texto...")
    context = {
        'fecha':                    fecha_str,
        'dia_lunes_completo':       lunes_str,
        'dia_domingo_completo':     domingo_str,
        'eventos_4625':             eventos_4625,
        'eventos_4740':             eventos_4740,
        'eventos_4776':             eventos_4776,
        'codigos_observados_4625':  estatus_4625,
        'codigos_observados_4776':  estatus_4776,
    }
    replace_placeholders_in_doc(doc, context)

    # ── Insert images ────────────────────────────────────────────────────
    print("\nInsertando imágenes...")
    ids_config = {
        '4625': excel_4625,
        '4740': excel_4740,
        '4776': excel_4776,
    }
    for id_str in ids_config:
        try:
            img_path = get_latest_capture(base_dir, id_str)
            insert_image_at_placeholder(doc, f"Img_{id_str}", img_path)
        except FileNotFoundError as e:
            print(f"    [WARN] {e}")

    # ── Insert tables ────────────────────────────────────────────────────
    print("\nInsertando tablas...")
    for id_str, excel_path in ids_config.items():
        insert_table_at_placeholder(doc, f"Tabla_{id_str}", excel_path)

    # ── Insert conclusions ───────────────────────────────────────────────
    print("\nInsertando conclusiones...")
    insert_conclusions(doc, todas_las_conclusiones)

    # ── Save final document ──────────────────────────────────────────────
    meses_es = ['Enero','Febrero','Marzo','Abril','Mayo','Junio',
                'Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']

    lunes_mes   = meses_es[last_monday.month - 1]
    domingo_mes = meses_es[last_sunday.month  - 1]

    final_filename = (
        f"Reporte Semanal de Brute Force "
        f"{last_monday.day:02d}-{lunes_mes}-{last_monday.year} al "
        f"{last_sunday.day:02d}-{domingo_mes}-{last_sunday.year}.docx"
    )

    entregables_dir = os.path.join(base_dir, "Entregables")
    os.makedirs(entregables_dir, exist_ok=True)
    final_path = os.path.join(entregables_dir, final_filename)

    doc.save(final_path)
    print(f"\n✓ Reporte guardado en: {final_path}")

    # ── Copy Excel files to Entregables (without 'Top 10 Eventos' sheet) ─
    print("\nCopiando exceles a Entregables/ (sin hoja 'Top 10 Eventos')...")
    exceles_dir = os.path.join(base_dir, "Exceles")
    for xlsx_src in glob.glob(os.path.join(exceles_dir, "*.xlsx")):
        xlsx_name = os.path.basename(xlsx_src)
        xlsx_dest = os.path.join(entregables_dir, xlsx_name)
        try:
            wb_copy = openpyxl.load_workbook(xlsx_src)
            if "Top 10 Eventos" in wb_copy.sheetnames:
                del wb_copy["Top 10 Eventos"]
            wb_copy.save(xlsx_dest)
            print(f"  ✓ {xlsx_name} → Entregables/")
        except Exception as e:
            print(f"  [WARN] No se pudo copiar {xlsx_name}: {e}")

    print("\n¡Proceso completado!")


if __name__ == '__main__':
    main()