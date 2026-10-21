import mysql.connector
import pandas as pd
import plotly.express as px
from docx import Document
from docx.shared import Inches
from pathlib import Path
from datetime import datetime, timedelta

"""
El objetivo de este código es crear graficas usando la libreria de Plotly, se crean dos, una usando la tabla FuerzaBrutaEventosDiarios y otra usando
Las tablas FuerzaBrutaID4625, FuerzaBrutaID4776 y FuerzaBrutaID4740, estas trese usan para la tendencia de las ultimas 4 semanas, 
y de aqui se saca el top 10 que se buscara en la tabla FierzaBrutaEventosDiarios para las tendencias diarias. En total se crean 6 imagenes y se guardan
en la carpeta GraficasPlotly. Un error comun en este código puede ser al momento de la conexion, si no esta la VPN activada fallara la conexión.
La forma en la que este código funciona es obteniendo los datos de la base de datos Reincidencia a traves de query tipo SQL, despues se
edita la grafica para que satisfaga lo buscado por el usuario, titulo, colores, leyendas, etc. 
"""

#-------------------------------------------------------------------------------------------------
#Aqui se hace el calculo usandol afecha del día de ejecucion para sacar el periodo de tiempo, para el diario se ocupan lunes a domingos
#De la semana anterior a la fech de ejecución, por ejemplo si se ejecuta el 16 de junio el intervalo sera 8-14 de junio
#Y se usan la sultimas 4 semanas, basandonos en la fecha de corte dle domingo, po rlo tanto siguiendo el ejemplo de ejecutar el código
#Se usan los dokingos 24 a 14, donde el 24 representa a la semana 18-24 de mayo
hoy = datetime.now()

fin_semana = hoy - timedelta(days=hoy.weekday() + 1)   # domingo pasado
inicio_semana = fin_semana - timedelta(days=6)         # lunes de esa semana

fin_4semanas = fin_semana
inicio_4semanas = fin_semana - timedelta(weeks=3)      # 3 domingos antes

FECHA_INICIO = inicio_semana.strftime("%Y-%m-%d")
FECHA_FIN = fin_semana.strftime("%Y-%m-%d")
FECHA_INICIO_Semana = inicio_4semanas.strftime("%Y-%m-%d")
FECHA_FIN_Semana = fin_4semanas.strftime("%Y-%m-%d")

#-----------------------------------------------------------------------------------------------------
#Aqui simplemente especificamos la carpeta donde se guardan las imagenes
OUTPUT_DIR = Path("GraficasPlotly")#Aqui cambia  GraficasPlotly
OUTPUT_DIR.mkdir(exist_ok=True)

#Ingresa tus creedenciales aquí
conexion = mysql.connector.connect(
    host="*",
    port=,
    user="*",
    password="*",
    database="*"
)
#Para sustituir
EVENTOS = [
    {
        "id": 4625,
        "tabla_4semanas": "FuerzaBrutaID4625"
    },
    {
        "id": 4740,
        "tabla_4semanas": "FuerzaBrutaID4740"
    },
    {
        "id": 4776,
        "tabla_4semanas": "FuerzaBrutaID4776"
    }
]
#Definimos los colores de las lineas para consistencia y evitar colores similares
PALETTE = [
    "#00B4D8",  # cyan
    "#4A2E1B",  # cafe
    "#1B5E3B",  # verde oscuro
    "#FFD166",  # amarillo
    "#A855F7",  # morado
    "#E05C00",  # naranja
    "#FF2D78",  # rosa
    "#0077B6",  # azul
    "#00ff00",  # verde
    "#FFFFFF",  # blanco
]
# =====================================================
# GRAFICA 1 - ULTIMAS 4 SEMANAS
# =====================================================

def generar_4_semanas(evento):
    print("Semana actual:", inicio_semana.strftime("%Y-%m-%d"), "->", fin_semana.strftime("%Y-%m-%d"))
    print("Ultimas 4 semanas:", inicio_4semanas.strftime("%Y-%m-%d"), "->", fin_4semanas.strftime("%Y-%m-%d"))
    query = f"""
        SELECT
            fecha,
            SUM(totalDeEventos) AS eventos
        FROM {evento['tabla_4semanas']}
        WHERE fecha BETWEEN %s AND %s
        GROUP BY fecha
        ORDER BY fecha
    """

    df = pd.read_sql(
        query,
        conexion,
        params=(FECHA_INICIO_Semana, FECHA_FIN_Semana)
    )
    #Aqui asignas ejes y agregas titulo
    fig = px.line(
        df,
        x="fecha",
        y="eventos",
        markers=True,
        title=f"Últimas 4 Semanas - ID {evento['id']}"
    )
    #Aqui editas el layout, como nombres de ejes y si quieres fondo nergo o blanco
    fig.update_layout(
        template="plotly_dark",
        xaxis=dict(showgrid=True),
        yaxis=dict(showgrid=True),
        xaxis_title="Fecha",
        yaxis_title="Eventos"
    )
    #Aqui editas la slineas, por ejemplo smoothing es para suavizar las curvas
    fig.update_traces(
        mode="lines+markers",
        line_shape="spline",
        line=dict(
            smoothing=0.7
            )
        )
    output_file = OUTPUT_DIR / f"Ultimas4_SemanasID{evento['id']}.png"
    #Guardas imagen con dimensiones que quieras
    fig.write_image(
        str(output_file),
        width=1400,
        height=700
    )

    print(f"[OK] {output_file}")


# =====================================================
# GRAFICA 2 - Tendencia Diaria
# =====================================================

def generar_diaria(evento):

    # Query 1: Se obtien el top 10 de las tablas semanales para evitar discrepancias
    query_top10 = f"""
        SELECT
            COALESCE(ipOrigen, '-')          AS ipOrigen,
            COALESCE(nombreCuenta, '-')      AS nombreCuenta,
            COALESCE(estacionTrabajo, '-')   AS estacionTrabajo,
            COALESCE(hostnameDestino, '-')   AS hostnameDestino,
            SUM(totalDeEventos)                AS totalSemana
        FROM {evento['tabla_4semanas']}
        WHERE fecha BETWEEN %s AND %s
        GROUP BY
            COALESCE(ipOrigen, '-'),
            COALESCE(nombreCuenta, '-'),
            COALESCE(estacionTrabajo, '-'),
            COALESCE(hostnameDestino, '-')
        ORDER BY totalSemana DESC
        LIMIT 10
    """

    df_top10 = pd.read_sql(
        query_top10,
        conexion,
        params=(FECHA_INICIO, FECHA_FIN)
    )
    

    if df_top10.empty:
        print(f"[WARNING] No top 10 data found for ID {evento['id']}, skipping.")
        return
    #-----------------------------------------------------------------------
    #Aplicamos colores
    all_tuples = df_top10.apply(
        lambda r: f"{r['ipOrigen']} | {r['nombreCuenta']} | {r['estacionTrabajo']} | {r['hostnameDestino']}",
        axis=1
    ).tolist()

    color_map = {label: PALETTE[i % len(PALETTE)] for i, label in enumerate(all_tuples)}
    #-----------------------------------------------------------------------
    # Se construye filtro para consultar la tabla diaria
    tuplas = list(df_top10[['ipOrigen', 'nombreCuenta', 'estacionTrabajo', 'hostnameDestino']].itertuples(index=False, name=None))
    placeholders = ", ".join(["(%s, %s, %s, %s)"] * len(tuplas))
    flat_params = [val for t in tuplas for val in t]

    # Query 2: Comportamiento diario
    query_diaria = f"""
        SELECT
            fecha,
            CONCAT(
                COALESCE(ipOrigen, '-'), ' | ',
                COALESCE(nombreCuenta, '-'), ' | ',
                COALESCE(estacionTrabajo, '-'), ' | ',
                COALESCE(hostnameDestino, '-')
            ) AS tuplaLabel,
            SUM(totalEventos) AS eventos
        FROM FuerzaBrutaEventosDiarios
        WHERE fecha BETWEEN %s AND %s
          AND eventID = %s
          AND (
            COALESCE(ipOrigen, '-'),
            COALESCE(nombreCuenta, '-'),
            COALESCE(estacionTrabajo, '-'),
            COALESCE(hostnameDestino, '-')
          ) IN ({placeholders})
        GROUP BY
            fecha,
            tuplaLabel
        ORDER BY
            fecha,
            tuplaLabel
    """

    df = pd.read_sql(
        query_diaria,
        conexion,
        params=[FECHA_INICIO, FECHA_FIN, evento["id"]] + flat_params
    )

    print(f"EventID={evento['id']}")
    print("Rows:", len(df))
    print("Distinct tuples:", df['tuplaLabel'].nunique())
    print(df['tuplaLabel'].unique())
    df['fecha'] = pd.to_datetime(df['fecha'])
    full_range = pd.date_range(start=FECHA_INICIO, end=FECHA_FIN, freq='D')
    #---------------------------------------------------------------------------------------------------
    #PARA QUE CUANDO NO HAYA EVENTOS LINEA NO SE TRUNQUE
    all_tuples = df['tuplaLabel'].unique()
    full_index = pd.MultiIndex.from_product([full_range, all_tuples], names=['fecha', 'tuplaLabel'])

    df = (
        df.set_index(['fecha', 'tuplaLabel'])
          .reindex(full_index, fill_value=0)
          .reset_index()
    )

    # ------------------------------------------------------------------------------------------
    fig = px.line(
        df,
        x="fecha",
        y="eventos",
        color="tuplaLabel",
        color_discrete_map=color_map,   # Para colores
        markers=True,
        title=f"Comportamiento Diario - ID {evento['id']}"
    )

    fig.update_layout(
        template="plotly_dark",
        xaxis_title="Fecha",
        yaxis_title="Eventos",
        xaxis=dict(showgrid=True),
        yaxis=dict(showgrid=True),
        legend_title="IP | Cuenta | Estación | Host",
        legend=dict(
            orientation="h",
            y=-0.15
        )
    )

    fig.update_traces(
        mode="lines+markers",
        line_shape="spline",
        line=dict(smoothing=0.7)
    )

    output_file = OUTPUT_DIR / f"Tendencia_DiariaID{evento['id']}.png"

    fig.write_image(
        str(output_file),
        width=1600,
        height=900
    )

    print(f"[OK] {output_file}")

# =====================================================
# MAIN
# =====================================================

for evento in EVENTOS:

    generar_4_semanas(evento)

    generar_diaria(evento)

conexion.close()

print("\nTodas las graficas creadas con éxito.")