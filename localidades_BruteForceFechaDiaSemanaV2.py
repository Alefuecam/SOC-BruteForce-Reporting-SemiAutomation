import re
import os
import unicodedata
import pandas as pd

# ── Archivos de referencia ────────────────────────────────────────────────────
INVENTARIO_FILE = 'inventario_completo.csv'
FALCON_FILE_2   = 'Falcon_ip_location_2_octetos_definitiva.csv'
FALCON_FILE_3   = 'Falcon_ip_location_3_octetos_definitiva.csv'

# Col 0=prefix, Col 1=Proceso, Col 2=Localidad, Col 3=Host Group
# (el orden en el archivo Falcon es: prefix, Proceso, Localidad, Host Group)
COLS_FALCON = ['prefix', 'Proceso', 'Localidad', 'Host Group']

COLS_INVENTARIO = [
    'Hostname', 'Last Seen', 'OS Version', 'Type',
    'Local IP', 'Sensor Version', 'Connection IP', 'Domain',
]

# ── Configuracion por ID de evento ────────────────────────────────────────────
#
# campo_ip_falcon:   columna cuya IP se usa para el cruce con Falcon
# campo_estacion:    columna hostname para lookup en inventario
# inventario_join:   'inner' = solo filas con host encontrado
#                    'left'  = todas las filas; inventario opcional
# cols_salida:       orden final de columnas en el archivo de salida
#
CONFIG = {
    '4625': {
        'campo_ip_falcon': 'IP Origen',
        'campo_estacion':  'Estacion de trabajo',
        'inventario_join': 'left',
        'cols_salida': [
            'IP Origen', 'Nombre de cuenta', 'Estacion de trabajo',
            'Hostname Destino', 'Estatus',
            'Connection IP', 'OS Version', 'Last Seen', 'Type',
            'Sensor Version', 'Domain',
            'Proceso', 'Host Group', 'Localidad', 'diaSemana', 'fecha', 'Total de Eventos',
        ],
    },
    '4740': {
        'campo_ip_falcon': 'Local IP',
        'campo_estacion':  'Estacion de trabajo',
        'inventario_join': 'left',
        'cols_salida': [
            'Local IP', 'Nombre de cuenta', 'Estacion de trabajo',
            'Hostname Destino', 'Dominio',
            'Connection IP', 'OS Version', 'Last Seen', 'Type',
            'Sensor Version', 'Domain',
            'Proceso', 'Host Group', 'Localidad', 'diaSemana', 'fecha', 'Total de Eventos',
        ],
    },
    '4776': {
        'campo_ip_falcon': 'Local IP',
        'campo_estacion':  'Estacion de trabajo',
        'inventario_join': 'left',
        'cols_salida': [
            'Local IP', 'Nombre de cuenta', 'Estacion de trabajo',
            'Hostname Destino', 'Estatus',
            'Connection IP', 'OS Version', 'Last Seen', 'Type',
            'Sensor Version', 'Domain',
            'Proceso', 'Host Group', 'Localidad', 'diaSemana', 'fecha', 'Total de Eventos',
        ],
    },
}


# ── Carga de tablas de referencia ─────────────────────────────────────────────

def cargar_inventario():
    """
    Carga inventario_completo.csv con engine=python para manejar el campo
    Sensor Update Policy que contiene saltos de linea dentro de comillas.
    Devuelve un DataFrame indexado por hostname en minusculas.
    """
    inv = pd.read_csv(INVENTARIO_FILE, engine='python', quotechar='"',
                      on_bad_lines='skip')
    inv = inv[[c for c in COLS_INVENTARIO if c in inv.columns]].copy()
    inv['_key'] = inv['Hostname'].str.lower().str.strip()
    inv.drop_duplicates(subset='_key', keep='last', inplace=True)
    inv.drop(columns='Hostname', inplace=True)
    inv.set_index('_key', inplace=True)
    print(f"  Inventario:  {len(inv):,} hosts")
    return inv


def cargar_falcon():
    """
    Carga los archivos Falcon de 2 y 3 octetos.
    Devuelve dos DataFrames indexados por prefijo IP.
    """
    def _leer(ruta):
        df = pd.read_csv(ruta, header=None, usecols=[0, 1, 2, 3],
                         names=COLS_FALCON)
        df.drop_duplicates(subset='prefix', inplace=True)
        df.set_index('prefix', inplace=True)
        return df

    f2 = _leer(FALCON_FILE_2)
    f3 = _leer(FALCON_FILE_3)
    print(f"  Falcon 2oct: {len(f2):,} rangos")
    print(f"  Falcon 3oct: {len(f3):,} rangos")
    return f2, f3


# ── Deteccion automatica de archivos de entrada ───────────────────────────────

def detectar_archivos():
    """
    Escanea el directorio actual buscando archivos de entrada con dos patrones:
      - id-XXXX-(descripcion).csv        (ej: id-4625-(intento-...).csv)
      - ID XXXX (Descripcion).xlsx       (ej: ID 4625 (Intento de Inicio...).xlsx)
    Si el mismo ID aparece en ambos formatos, el .xlsx tiene prioridad.
    Devuelve un dict {event_id: nombre_archivo}.
    """
    patrones = [
        re.compile(r'^id-(\d+)-\(.+?\)\.csv$',      re.IGNORECASE),
        re.compile(r'^ID\s+(\d+)\s+\(.+?\)\.xlsx$', re.IGNORECASE),
    ]
    encontrados = {}
    for nombre in sorted(os.listdir('.')):
        for patron in patrones:
            m = patron.match(nombre)
            if m:
                encontrados[m.group(1)] = nombre
                break
    return encontrados


# ── Logica de enriquecimiento ─────────────────────────────────────────────────

def _normalizar_nombres(columnas):
    """
    Limpia nombres de columna: quita espacios y normaliza tildes/acentos
    para que 'Estación de trabajo' matchee 'Estacion de trabajo'.
    """
    def _limpiar(nombre):
        nombre = str(nombre).strip()
        nombre = unicodedata.normalize('NFD', nombre)
        nombre = ''.join(c for c in nombre if unicodedata.category(c) != 'Mn')
        return nombre
    return [_limpiar(c) for c in columnas]


def _agregar_prefijos(df, col_ip):
    df['_prefix2'] = df[col_ip].str.extract(r'^(\d+\.\d+\.)',        expand=False)
    df['_prefix3'] = df[col_ip].str.extract(r'^(\d+\.\d+\.\d+\.)',  expand=False)
    return df


def _cruzar_falcon(df, falcon2, falcon3):
    """
    Single-pass con fallback:
      1. Intenta match por 3 octetos (mas especifico).
      2. Para filas sin match, intenta 2 octetos como fallback.
    Cada fila aparece exactamente una vez con el match mas especifico disponible.
    """
    df = df.join(falcon3[['Proceso', 'Host Group', 'Localidad']], on='_prefix3')

    idx_sin_match = df.index[df['Localidad'].isna()]
    if len(idx_sin_match):
        for col in ('Proceso', 'Host Group', 'Localidad'):
            df.loc[idx_sin_match, col] = (
                df.loc[idx_sin_match, '_prefix2'].map(falcon2[col])
            )

    df.drop(columns=['_prefix2', '_prefix3'], inplace=True)
    return df


def enriquecer(df, cfg, inventario, falcon2, falcon3):
    """
    1. Lookup en inventario por Estacion de trabajo -> datos del host
       (inner join para 4740/4776 | left join para 4625)
    2. Cruce con tablas Falcon usando la IP configurada en campo_ip_falcon
    """
    df = df.copy()
    campo  = cfg['campo_estacion']
    n_orig = len(df)

    if campo not in df.columns:
        raise KeyError(
            f"Columna '{campo}' no encontrada.\n"
            f"  Columnas disponibles: {list(df.columns)}"
        )

    df['_key'] = df[campo].str.lower().str.strip()
    df = df.join(inventario, on='_key', how=cfg['inventario_join'])
    df.drop(columns='_key', inplace=True)

    if cfg['inventario_join'] == 'inner':
        print(f"  Cruce inventario: {n_orig:,} filas -> {len(df):,} con host encontrado")
    else:
        n_con_host = df['Connection IP'].notna().sum()
        print(f"  Cruce inventario: {n_con_host:,} / {len(df):,} filas con host encontrado")

    col_ip = cfg['campo_ip_falcon']
    df = _agregar_prefijos(df, col_ip)
    df = _cruzar_falcon(df, falcon2, falcon3)

    n_match = df['Localidad'].notna().sum()
    print(f"  Coincidencias Falcon: {n_match:,} / {len(df):,}")
    return df


# ── Punto de entrada ──────────────────────────────────────────────────────────

def main():
    print("=" * 52)
    print(" localidades_BruteForceFechaDiaSemana.py -- Enriquecimiento de eventos")
    print("=" * 52)

    print("\nCargando tablas de referencia...")
    inventario = cargar_inventario()
    falcon2, falcon3 = cargar_falcon()

    archivos = detectar_archivos()
    if not archivos:
        print("\nNo se encontraron archivos de entrada.")
        print("Patrones esperados:")
        print("  id-XXXX-(descripcion).csv")
        print("  ID XXXX (Descripcion).xlsx")
        return

    configurados    = {k: v for k, v in archivos.items() if k in CONFIG}
    no_configurados = {k: v for k, v in archivos.items() if k not in CONFIG}

    if no_configurados:
        print(f"\n[OMITIDOS] sin configuracion: {list(no_configurados.values())}")

    print(f"\nArchivos a procesar: {list(configurados.values())}")

    for event_id, archivo in sorted(configurados.items()):
        print(f"\n{'-' * 52}")
        print(f"ID{event_id}: {archivo}")
        cfg = CONFIG[event_id]

        df = pd.read_excel(archivo) if archivo.lower().endswith('.xlsx') else pd.read_csv(archivo)
        df.columns = _normalizar_nombres(df.columns)
        resultado = enriquecer(df, cfg, inventario, falcon2, falcon3)

        for col in ('Proceso', 'Host Group', 'Localidad'):
            resultado[col] = resultado[col].fillna('CORPORATIVO')

        if 'Last Seen' in resultado.columns:
            resultado['Last Seen'] = (
                pd.to_datetime(resultado['Last Seen'], utc=True, errors='coerce')
                .dt.tz_convert(None)
            )

        cols_to_fill = [c for c in resultado.columns if c != 'Last Seen']
        resultado[cols_to_fill] = resultado[cols_to_fill].fillna('-')
        resultado['Last Seen'] = resultado['Last Seen'].fillna('NULL').replace('-', 'NULL')

        cols = [c for c in cfg['cols_salida'] if c in resultado.columns]
        resultado = resultado[cols]

        salida = f'id-{event_id}-localidad.csv'
        resultado.to_csv(salida, index=False)
        print(f"  Guardado: {salida} ({len(resultado):,} filas)")

    print(f"\n{'=' * 52}")
    print(" Proceso completado.")
    print("=" * 52)


if __name__ == '__main__':
    main()
