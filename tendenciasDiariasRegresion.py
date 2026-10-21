# =============================================================================
#  tendenciasDiariasRegresion.py
#  Genera graficas de tendencia (MA7, Polinomial, Savitzky-Golay)
#  para cada eventID en FuerzaBrutaEventosDiarios
# =============================================================================

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import mysql.connector
from scipy.signal import savgol_filter
from datetime import datetime, timedelta
from pathlib import Path

# =============================================================================
#  CREDENCIALES — rellenar antes de ejecutar
# =============================================================================

DB_HOST     = "*"
DB_PORT     = 0
DB_USER     = "*"
DB_PASSWORD = "*"
DB_NAME     = "*"

# =============================================================================
#  CONFIGURACION
# =============================================================================

EVENTOS = [
    {"id": 4625},
    {"id": 4740},
    {"id": 4776},
]

OUTPUT_DIR = Path("GraficasPlotly")
OUTPUT_DIR.mkdir(exist_ok=True)

# Rango de fechas: ultimas 4 semanas (lunes a domingo)
hoy             = datetime.now()
fin_semana      = hoy - timedelta(days=hoy.weekday() + 1)   # domingo pasado
inicio_4semanas = fin_semana - timedelta(weeks=3)            # lunes de hace 4 semanas

FECHA_INICIO = inicio_4semanas.strftime("%Y-%m-%d")
FECHA_FIN    = fin_semana.strftime("%Y-%m-%d")

# =============================================================================
#  COLORES
# =============================================================================

COLOR_RAW    = "#00B4D8"   # sky cyan      — datos crudos
COLOR_MA7    = "#FFD166"   # yellow        — media movil 7 dias
COLOR_POLY   = "#FF2D78"   # hot pink      — polinomial grado 3
COLOR_SAVGOL = "#06D6A0"   # mint green    — Savitzky-Golay

# =============================================================================
#  CONEXION
# =============================================================================

def conectar():
    return mysql.connector.connect(
        host     = DB_HOST,
        port     = DB_PORT,
        user     = DB_USER,
        password = DB_PASSWORD,
        database = DB_NAME,
        charset  = "utf8mb4",
    )

# =============================================================================
#  GENERADOR DE GRAFICA
# =============================================================================

def generar_tendencias(conexion, evento):
    print(f"\n--- EventID {evento['id']} ---")

    query = """
        SELECT fecha, SUM(totalEventos) AS eventos
        FROM FuerzaBrutaEventosDiarios
        WHERE eventID = %s
          AND fecha BETWEEN %s AND %s
        GROUP BY fecha
        ORDER BY fecha
    """
    df = pd.read_sql(query, conexion, params=(evento["id"], FECHA_INICIO, FECHA_FIN))

    if df.empty:
        print(f"  [WARNING] Sin datos para eventID {evento['id']}, omitiendo.")
        return

    # Rellenar dias faltantes con 0 para linea continua
    df["fecha"] = pd.to_datetime(df["fecha"])
    full_range  = pd.date_range(start=FECHA_INICIO, end=FECHA_FIN, freq="D")
    df = (
        df.set_index("fecha")
          .reindex(full_range, fill_value=0)
          .reset_index()
          .rename(columns={"index": "fecha"})
    )

    x = np.arange(len(df))
    y = df["eventos"].values

    # ── Media movil 7 dias ────────────────────────────────────────────────────
    ma7 = pd.Series(y).rolling(window=7, min_periods=1).mean().values

    # ── Polinomial grado 3 ────────────────────────────────────────────────────
    coeffs = np.polyfit(x, y, deg=3)
    poly_y = np.polyval(coeffs, x)

    # ── Savitzky-Golay ────────────────────────────────────────────────────────
    # Necesita minimo window_length puntos; si no hay suficientes usa MA7
    sg_window = 7   # debe ser impar, entre más grande más suave menos reactivo
    sg_order  = 3   # grado del polinomio local
    if len(y) >= sg_window:
        savgol_y = savgol_filter(y, window_length=sg_window, polyorder=sg_order)
    else:
        print(f"  [INFO] Pocos datos para Savitzky-Golay, usando MA7 como fallback.")
        savgol_y = ma7

    # ── Figura ────────────────────────────────────────────────────────────────
    fig = go.Figure()

    # Datos crudos (fondo, semitransparente)
    fig.add_trace(go.Scatter(
        x=df["fecha"], y=y,
        mode="lines+markers",
        name="Eventos diarios",
        line=dict(color=COLOR_RAW, width=1.5,shape="spline", smoothing=0.7),#Suavizo de forma artifical en la linea cruda
        marker=dict(size=4),
        opacity=0.45,
    ))
    #APLICAR AMOOTHING a datos no crudos puede llevar a mal intepretacion, oue sya hay smoothing matematico
    # Media movil 7 dias
    fig.add_trace(go.Scatter(
        x=df["fecha"], y=ma7,
        mode="lines",
        name="MA 7 dias",
        line=dict(color=COLOR_MA7, width=2, dash="dash"),
    ))

    # Polinomial grado 3
    fig.add_trace(go.Scatter(
        x=df["fecha"], y=poly_y,
        mode="lines",
        name="Polinomial (grado 3)",
        line=dict(color=COLOR_POLY, width=2, dash="dot"),
    ))

    # Savitzky-Golay
    fig.add_trace(go.Scatter(
        x=df["fecha"], y=savgol_y,
        mode="lines",
        name="Savitzky-Golay",
        line=dict(color=COLOR_SAVGOL, width=2.5),
    ))

    fig.update_layout(
        template="plotly_dark",
        title=dict(
            text=f"Tendencias de Regresion — EventID {evento['id']}<br>"
                 f"<sup>{FECHA_INICIO}  →  {FECHA_FIN}</sup>",
            font=dict(size=18),
        ),
        xaxis_title="Fecha",
        yaxis_title="Total Eventos",
        xaxis=dict(showgrid=True, gridcolor="#2a2a2a"),
        yaxis=dict(showgrid=True, gridcolor="#2a2a2a"),
        legend=dict(
            orientation="h",
            y=-0.18,
            x=0.5,
            xanchor="center",
        ),
        margin=dict(t=90, b=120, l=60, r=40),
    )

    output_file = OUTPUT_DIR / f"Tendencias_ID{evento['id']}.png"
    fig.write_image(str(output_file), width=1600, height=750)
    print(f"  [OK] {output_file}")

# =============================================================================
#  MAIN
# =============================================================================

if __name__ == "__main__":
    print("=" * 52)
    print(" tendenciasDiariasRegresion.py")
    print(f" Rango: {FECHA_INICIO}  →  {FECHA_FIN}")
    print("=" * 52)

    conexion = conectar()
    print("Conexion exitosa!")

    for evento in EVENTOS:
        generar_tendencias(conexion, evento)

    conexion.close()
    print("\n" + "=" * 52)
    print(" Todas las graficas generadas exitosamente.")
    print("=" * 52)
