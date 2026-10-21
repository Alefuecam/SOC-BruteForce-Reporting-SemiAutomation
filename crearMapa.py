import mysql.connector
import pandas as pd
import plotly.express as px
from docx import Document
from docx.shared import Inches
from pathlib import Path


DB_HOST = "IP_HERE"
DB_USER = "USERNAME_HERE"
DB_PASSWORD = "PASSWORD_HERE"
DB_NAME = "*"

# Match the same period used in Grafana
FECHA_INICIO = "2026-05-18"
FECHA_FIN = "2026-06-07"
FECHA_INICIO_Semana = "2026-05-10"
FECHA_FIN_Semana = "2026-06-07"

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

conexion = mysql.connector.connect(
    host="*",
    port=,
    user="*",
    password="*",
    database="*"
)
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
# =====================================================
# COORDENADAS - HARDCODE YOUR 18 LOCALIDADES HERE
# =====================================================

LOCALIDADES_COORDS = {
    "SUMINISTRO BASICO":     {"lat": 30.7370, "lon": -106.4850},  # 
    "DISTRIBUCION":     {"lat": 29.0729, "lon": -110.9559},  # 
    "CORPORATIVO":     {"lat": 25.6866, "lon": -100.3161},  # 
    "GEIC":     {"lat": 27.4863, "lon": -109.9307},  #
    "TRANSMISION":     {"lat": 21.0190, "lon": -101.2574},  # 
    "GENERACION EPS III":     {"lat": 20.5888, "lon": -100.3899},  # 
    "LAGUNA VERDE":     {"lat": 21.8853, "lon": -102.2916},  # 
    "GENERACION EPS I":     {"lat": 19.7008, "lon": -101.1844},  # 
    "GENERACION EPS VI":    {"lat": 19.4326, "lon": -99.1332},   # 
    "DCIPI":    {"lat": 19.0414, "lon": -98.2063},   # 
    "CENACS":    {"lat": 18.9186, "lon": -99.2342},   # 
    "GERENCIA DE PROYECTOS GEOTERMOELECTRICOS":    {"lat": 20.1011, "lon": -98.7591},   #
    "SNNR":       {"lat": 17.0732, "lon": -96.7266},   # 
    "GENERACION EPS IV":       {"lat": 16.7569, "lon": -93.1292},   # 
    "GENERACION EPS II":       {"lat": 18.5001, "lon": -88.2963},   # 
    "LAPEM":       {"lat": 20.9674, "lon": -89.5926},   #
    "GENERACION EPS V": {"lat": 20.6597, "lon": -103.3496},  # 
    #"Localidad Occidente 2": {"lat": 19.1223, "lon": -104.0068},  
}

# =====================================================
# GRAPH  - HEATMAP BY LOCALIDAD
# =====================================================

def generar_mapa(evento):

    query = """
        SELECT
            localidad,
            SUM(totalEventos) AS eventos
        FROM FuerzaBrutaEventosDiarios
        WHERE fecha BETWEEN %s AND %s
          AND eventID = %s
          AND localidad IS NOT NULL
        GROUP BY localidad
        ORDER BY eventos DESC
    """

    df = pd.read_sql(
        query,
        conexion,
        params=(FECHA_INICIO, FECHA_FIN, evento["id"])
    )

    if df.empty:
        print(f"[WARNING] No map data found for ID {evento['id']}, skipping.")
        return

    # Attach coordinates
    df["lat"] = df["localidad"].map(lambda x: LOCALIDADES_COORDS.get(x, {}).get("lat"))
    df["lon"] = df["localidad"].map(lambda x: LOCALIDADES_COORDS.get(x, {}).get("lon"))

    # Warn about missing coords
    missing = df[df["lat"].isna()]["localidad"].tolist()
    if missing:
        print(f"[WARNING] ID {evento['id']} - localidades without coordinates: {missing}")
        df = df.dropna(subset=["lat", "lon"])

    if df.empty:
        print(f"[WARNING] No plottable data after filtering missing coords for ID {evento['id']}.")
        return

    # Log scale size so the 6-event point is still visible next to the 800k one
    import numpy as np
    df["size"] = np.log1p(df["eventos"])
    df["size"] = ((df["size"] - df["size"].min()) / (df["size"].max() - df["size"].min())) * 35 + 8

    fig = px.scatter_map(
        df,
        lat="lat",
        lon="lon",
        size="size",
        color="eventos",
        center={"lat": 23.6345, "lon": -102.5528},
        zoom=4.5,
        map_style="carto-positron",
        title=f"Mapa de Calor por Localidad - ID {evento['id']}",
        hover_name="localidad",
        hover_data={"eventos": True, "size": False, "lat": False, "lon": False},
        color_continuous_scale="Inferno",
        labels={"eventos": "Total Eventos"},
        size_max=43
    )

    fig.update_layout(
        template="plotly_white",
        margin={"r": 0, "t": 50, "l": 0, "b": 0},
        coloraxis_colorbar=dict(
            title="Eventos",
            thickness=15,
            len=0.5
        )
    )

    base_name = f"MapaCalor_ID{evento['id']}"

    html_file = OUTPUT_DIR / f"{base_name}.html"
    fig.write_html(str(html_file))
    print(f"[OK] {html_file}")

    png_file = OUTPUT_DIR / f"{base_name}.png"
    fig.write_image(str(png_file), width=1600, height=900)
    print(f"[OK] {png_file}")
# =====================================================
# MAIN
# =====================================================

for evento in EVENTOS:
    generar_mapa(evento) 


conexion.close()

print("\nAll graphs generated successfully.")