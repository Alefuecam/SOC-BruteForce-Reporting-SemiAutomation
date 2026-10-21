import os
import re
import glob
import pandas as pd

# ── Mapeo ID -> nombre de archivo final esperado por localidades ──────────────
NOMBRES_SALIDA = {
    '4625': 'ID-4625-(Intento de Inicio de Sesión Fallido).csv',
    '4740': 'ID-4740-(Bloqueo de Cuenta).csv',
    '4776': 'ID-4776-(Validación de Credenciales NTLM).csv',
}

# Patron para encontrar la carpeta de semana: June-02-08, July-14-20, etc.
PATRON_SEMANA = re.compile(r'^[A-Z][a-z]+-\d{2}-\d{2}$')

DIAS_ES = ['lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo']


def encontrar_carpeta_semana():
    """
    Busca en el directorio actual una carpeta con formato Month-DD-DD.
    Si hay mas de una, usa la mas reciente por nombre.
    """
    candidatas = [
        d for d in os.listdir('.')
        if os.path.isdir(d) and PATRON_SEMANA.match(d)
    ]
    if not candidatas:
        raise FileNotFoundError(
            "No se encontró carpeta de semana con formato 'Month-DD-DD' (ej: June-02-08)."
        )
    carpeta = sorted(candidatas)[-1]  # la más reciente alfabéticamente
    print(f"  Carpeta de semana: {carpeta}")
    return carpeta


def recolectar_archivos(carpeta_semana):
    """
    Recorre las subcarpetas de días y recolecta los CSV por ID de evento.
    Devuelve un dict {event_id: [lista de rutas]}.
    """
    archivos_por_id = {eid: [] for eid in NOMBRES_SALIDA}

    for dia in DIAS_ES:
        ruta_dia = os.path.join(carpeta_semana, dia)
        if not os.path.isdir(ruta_dia):
            print(f"  [AVISO] No existe carpeta: {ruta_dia} — se omite.")
            continue

        for event_id, nombre_archivo in NOMBRES_SALIDA.items():
            ruta_csv = os.path.join(ruta_dia, nombre_archivo)
            if os.path.isfile(ruta_csv):
                archivos_por_id[event_id].append(ruta_csv)
            else:
                print(f"  [AVISO] No encontrado: {ruta_csv} — se omite.")

    return archivos_por_id


def juntar_y_guardar(archivos_por_id):
    """
    Concatena los CSV de cada ID y guarda el resultado en el directorio actual
    con el nombre que espera localidades_BruteForceFechaDiaSemana.py.
    """
    for event_id, rutas in archivos_por_id.items():
        if not rutas:
            print(f"\n  [ERROR] ID{event_id}: no se encontró ningún archivo. Se omite.")
            continue

        print(f"\n  ID{event_id}: combinando {len(rutas)} archivo(s)...")
        for r in rutas:
            print(f"    + {r}")

        df_combined = pd.concat(
            [pd.read_csv(r) for r in rutas],
            ignore_index=True
        )

        salida = NOMBRES_SALIDA[event_id]
        df_combined.to_csv(salida, index=False)
        print(f"  Guardado: {salida} ({len(df_combined):,} filas)")


def main():
    print("=" * 52)
    print(" JuntarArtefactosDiarios.py -- Union semanal de CSV")
    print("=" * 52)

    print("\nBuscando carpeta de semana...")
    carpeta_semana = encontrar_carpeta_semana()

    print("\nRecolectando archivos diarios...")
    archivos_por_id = recolectar_archivos(carpeta_semana)

    print("\nConcatenando y guardando...")
    juntar_y_guardar(archivos_por_id)

    print(f"\n{'=' * 52}")
    print(" Listo. Ahora puedes correr localidades_BruteForceFechaDiaSemana.py")
    print("=" * 52)


if __name__ == '__main__':
    main()
