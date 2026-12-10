from pathlib import Path
from datetime import datetime
import csv
import re
import unicodedata

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh


# ============================================================
# CONFIGURACION GENERAL
# ============================================================

st.set_page_config(
    page_title="Mini-SOC Multimodal",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)
# Actualizar dashboard cada 3 segundos
st_autorefresh(
    interval=3000,
    key="mini_soc_refresh"
)
BASE_DIR = Path(__file__).resolve().parent
# ============================================================
# ESTILO FUTURISTA DEL MINI-SOC
# ============================================================
# ============================================================
# DISEÑO FUTURISTA - LETRAS Y NUMEROS GRANDES
# ============================================================

st.markdown(
    """
    <style>

    :root {
        --soc-cyan: #35e7ff;
        --soc-blue: #477dff;
        --soc-violet: #a78bfa;
        --soc-text: #f0f7ff;
        --soc-muted: #c1d2e8;
        font-size: 18px;
    }

    html, body, [class*="css"] {
        font-family: "Segoe UI", Arial, sans-serif;
        font-size: 18px !important;
    }

    [data-testid="stAppViewContainer"] {
        background:
            radial-gradient(ellipse at 8% 0%, rgba(28,177,220,0.19), transparent 34%),
            radial-gradient(ellipse at 95% 12%, rgba(116,78,220,0.18), transparent 32%),
            linear-gradient(145deg, #070b16, #0a1222, #080d19);
        color: var(--soc-text);
    }

    [data-testid="stHeader"] {
        background: rgba(7,11,22,0.72);
    }

    [data-testid="stMain"] {
        background: transparent;
    }

    .block-container {
        max-width: 1580px;
        padding-top: 2.2rem;
        padding-bottom: 3rem;
    }

    /* TITULOS PRINCIPALES */

    h1 {
        font-size: 3.35rem !important;
        font-weight: 850 !important;
        letter-spacing: 0.045em !important;
        color: #dffaff !important;
        text-shadow: 0 0 22px rgba(53,231,255,0.34);
    }

    h2 {
        font-size: 2.25rem !important;
        font-weight: 800 !important;
        color: #d8eaff !important;
    }

    h3 {
        font-size: 1.75rem !important;
        font-weight: 750 !important;
        color: #bfeeff !important;
    }

    /* TEXTO GENERAL */

    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li,
    [data-testid="stCaptionContainer"] p,
    [data-testid="stWidgetLabel"] p,
    [data-testid="stAlert"] p,
    label {
        font-size: 1.25rem !important;
        line-height: 1.7 !important;
        color: var(--soc-muted);
    }

    /* TARJETAS DE INDICADORES */

    [data-testid="stMetric"] {
        background: linear-gradient(
            145deg,
            rgba(19,35,58,0.98),
            rgba(12,22,40,0.98)
        );
        border: 1px solid rgba(53,231,255,0.38);
        border-radius: 18px;
        padding: 24px 25px;
        min-height: 155px;
        box-shadow: 0 10px 30px rgba(0,0,0,0.28);
    }

    /* NOMBRES DE LOS INDICADORES */

    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] div,
    [data-testid="stMetricLabel"] p {
        font-size: 1.3rem !important;
        color: #c7ddf3 !important;
        font-weight: 700 !important;
    }

    /* NUMEROS GRANDES */

    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] div,
    [data-testid="stMetricValue"] p {
        font-size: 3.25rem !important;
        line-height: 1.15 !important;
        color: var(--soc-cyan) !important;
        font-weight: 850 !important;
        text-shadow: 0 0 18px rgba(53,231,255,0.25);
    }

    [data-testid="stMetricDelta"],
    [data-testid="stMetricDelta"] div {
        font-size: 1.1rem !important;
    }

    /* PESTAÑAS */

    .stTabs [data-baseweb="tab-list"] {
        gap: 12px;
        border-bottom: 1px solid rgba(80,150,190,0.30);
    }

    .stTabs [data-baseweb="tab"] {
        background: rgba(17,31,52,0.78);
        border: 1px solid rgba(77,150,190,0.24);
        border-radius: 12px 12px 0 0;
        padding: 15px 23px;
        height: auto;
    }

    .stTabs [data-baseweb="tab"] p {
        font-size: 1.3rem !important;
        font-weight: 750 !important;
        color: #d8e8fb !important;
    }

    .stTabs [aria-selected="true"] {
        background: linear-gradient(
            110deg,
            rgba(20,105,137,0.48),
            rgba(73,64,145,0.44)
        ) !important;
        border-color: rgba(53,231,255,0.68) !important;
    }

    /* TABLAS */

    [data-testid="stDataFrame"],
    [data-testid="stDataFrame"] [class*="glideDataEditor"] {
        --gdg-font-size: 18px;
        --gdg-header-font-size: 19px;
        --gdg-cell-horizontal-padding: 14px;
        --gdg-cell-vertical-padding: 12px;

        border: 1px solid rgba(75,155,194,0.32);
        border-radius: 14px;
        overflow: hidden;
    }

    /* GRAFICOS */

    [data-testid="stVegaLiteChart"] svg text,
    [data-testid="stArrowVegaLiteChart"] svg text {
        font-size: 17px !important;
        fill: #dcecff !important;
    }

    /* ALERTAS */

    [data-testid="stAlert"] {
        border-radius: 14px;
        border: 1px solid rgba(95,170,205,0.30);
    }

    /* BOTONES */

    .stDownloadButton button,
    .stButton button {
        background: linear-gradient(105deg, #087f9b, #4656b7);
        color: white;
        border: 1px solid rgba(93,224,255,0.62);
        border-radius: 12px;
        padding: 0.8rem 1.3rem;
        font-size: 1.2rem !important;
        font-weight: 750;
        box-shadow: 0 7px 22px rgba(0,155,190,0.20);
    }

    .stDownloadButton button:hover,
    .stButton button:hover {
        border-color: #8af2ff;
        color: white;
        filter: brightness(1.12);
    }

    hr {
        border-color: rgba(66,160,198,0.30) !important;
        margin-top: 1.5rem !important;
        margin-bottom: 1.5rem !important;
    }

    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# FUNCIONES PARA LOCALIZAR ARCHIVOS
# ============================================================

def buscar_archivo(nombre):
    posibles = [
        BASE_DIR / "resultados" / nombre,
        BASE_DIR / "integracion" / "resultados" / nombre,
        BASE_DIR / nombre,
        BASE_DIR / "integracion" / nombre,
    ]

    for ruta in posibles:
        if ruta.is_file():
            return ruta

    for carpeta in (
        BASE_DIR / "resultados",
        BASE_DIR / "integracion"
    ):
        if carpeta.exists():
            coincidencias = list(carpeta.glob(nombre))

            if coincidencias:
                return coincidencias[0]

    return None


# ============================================================
# FUNCIONES PARA PROCESAR DATOS
# ============================================================

def normalizar(texto):
    texto = str(texto or "").strip().lower()

    texto = unicodedata.normalize("NFD", texto)

    texto = "".join(
        c for c in texto
        if unicodedata.category(c) != "Mn"
    )

    return re.sub(r"[^a-z0-9]", "", texto)


def obtener_valor(registro, posibles, predeterminado=""):

    por_nombre = {
        normalizar(k): v
        for k, v in registro.items()
    }

    for nombre in posibles:

        valor = por_nombre.get(normalizar(nombre))

        if valor is not None and str(valor).strip() != "":
            return str(valor).strip()

    return predeterminado


def convertir_fecha(valor):

    if not valor:
        return None

    texto = str(valor).strip()

    formatos = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%d/%m/%Y %H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%d/%m/%Y %H:%M",
        "%Y-%m-%d",
    ]

    for formato in formatos:

        try:
            return datetime.strptime(texto, formato)

        except ValueError:
            pass

    try:

        fecha = pd.to_datetime(
            texto,
            errors="coerce",
            dayfirst=True
        )

        if pd.notna(fecha):
            return fecha.to_pydatetime()

    except Exception:
        pass

    return None


# ============================================================
# LECTURA DEL ARCHIVO CSV
# ============================================================

def leer_csv(ruta):

    eventos = []

    if not ruta:
        return eventos

    try:

        with ruta.open(
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as archivo:

            muestra = archivo.read(4096)
            archivo.seek(0)

            try:

                dialecto = csv.Sniffer().sniff(
                    muestra,
                    delimiters=",;\t"
                )

            except csv.Error:

                dialecto = csv.excel

            lector = csv.DictReader(
                archivo,
                dialect=dialecto
            )

            for fila in lector:

                if not fila or not any(
                    str(v or "").strip()
                    for v in fila.values()
                ):
                    continue

                fecha_texto = obtener_valor(
                    fila,
                    [
                        "FechaHora",
                        "fecha_hora",
                        "fecha y hora",
                        "timestamp",
                        "datetime",
                        "fecha",
                        "hora"
                    ],
                    "Sin fecha"
                )

                fuente = obtener_valor(
                    fila,
                    [
                        "fuente",
                        "sensor",
                        "origen",
                        "modulo",
                        "módulo",
                        "componente"
                    ],
                    "Sistema"
                )

                tipo = obtener_valor(
                    fila,
                    [
                        "tipo_evento",
                        "tipo",
                        "evento",
                        "categoria",
                        "categoría",
                        "alerta"
                    ],
                    "Evento registrado"
                )

                nivel = obtener_valor(
                    fila,
                    [
                        "nivel",
                        "severidad",
                        "prioridad",
                        "estado"
                    ],
                    "Informativo"
                )

                detalle = obtener_valor(
                    fila,
                    [
                        "descripcion",
                        "descripción",
                        "detalle",
                        "mensaje",
                        "observacion",
                        "observación"
                    ],
                    ""
                )

                if not detalle:

                    detalle = " | ".join(
                        f"{k}: {v}"
                        for k, v in fila.items()
                        if str(v or "").strip()
                        and normalizar(k) not in {
                            "fechahora",
                            "fechahoraevento",
                            "fecha",
                            "hora",
                            "timestamp",
                            "fuente",
                            "sensor",
                            "origen",
                            "tipo",
                            "tipoevento",
                            "nivel",
                            "severidad",
                            "prioridad",
                            "estado"
                        }
                    )

                eventos.append({
                    "Fecha y hora": fecha_texto,
                    "Fuente": fuente,
                    "Evento": tipo,
                    "Nivel": nivel,
                    "Detalle": detalle or "Sin detalle adicional",
                    "_fecha": convertir_fecha(fecha_texto)
                })

    except Exception as error:

        st.warning(
            f"No se pudo leer el archivo CSV: {error}"
        )

    return eventos


# ============================================================
# LECTURA DEL ARCHIVO TXT
# ============================================================

def leer_txt(ruta):

    eventos = []

    if not ruta:
        return eventos

    try:

        lineas = ruta.read_text(
            encoding="utf-8-sig",
            errors="replace"
        ).splitlines()

        for linea in lineas:

            linea = linea.strip()

            if not linea:
                continue

            texto = linea.lower()

            if any(
                p in texto
                for p in [
                    "microfono",
                    "micrófono",
                    "audio",
                    "sonido",
                    "rms"
                ]
            ):

                fuente = "Micrófono"

            elif any(
                p in texto
                for p in [
                    "camara",
                    "cámara",
                    "vision",
                    "visión",
                    "persona",
                    "yolo"
                ]
            ):

                fuente = "Cámara"

            else:

                fuente = "Núcleo SOC"

            if any(
                p in texto
                for p in [
                    "anomalia",
                    "anomalía",
                    "alerta",
                    "critico",
                    "crítico",
                    "alto"
                ]
            ):

                nivel = "Alerta"
                tipo = "Alerta detectada"

            else:

                nivel = "Informativo"
                tipo = "Evento registrado"

            coincidencia = re.match(
                r"^(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}|\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2})",
                linea
            )

            fecha_texto = (
                coincidencia.group(1)
                if coincidencia
                else "Sin fecha"
            )

            eventos.append({
                "Fecha y hora": fecha_texto,
                "Fuente": fuente,
                "Evento": tipo,
                "Nivel": nivel,
                "Detalle": linea,
                "_fecha": convertir_fecha(fecha_texto)
            })

    except Exception as error:

        st.warning(
            f"No se pudo leer el archivo TXT: {error}"
        )

    return eventos


# ============================================================
# CARGA DE EVENTOS
# ============================================================

ruta_csv = buscar_archivo("eventos_soc.csv")
ruta_txt = buscar_archivo("eventos_soc.txt")

eventos = leer_csv(ruta_csv)

fuente_datos = (
    ruta_csv.name
    if eventos and ruta_csv
    else ""
)

if not eventos:

    eventos = leer_txt(ruta_txt)

    fuente_datos = (
        ruta_txt.name
        if eventos and ruta_txt
        else ""
    )

eventos.sort(
    key=lambda evento: evento["_fecha"] or datetime.min,
    reverse=True
)


# ============================================================
# ENCABEZADO DEL DASHBOARD
# ============================================================

st.title("🛡️ MINI-SOC MULTIMODAL")

st.subheader(
    "Centro de supervisión de seguridad"
)

st.caption(
    "Sistema de monitoreo mediante cámara, micrófono "
    "y núcleo de procesamiento de eventos."
)

col_estado, col_archivo = st.columns([1, 2])

with col_estado:

    if eventos:

        st.success(
            "Sistema de registros disponible"
        )

    else:

        st.warning(
            "Esperando registros del sistema"
        )

with col_archivo:

    if fuente_datos:

        st.caption(
            f"Archivo de datos: {fuente_datos}"
        )


# ============================================================
# CALCULO DE INDICADORES
# ============================================================

total_eventos = len(eventos)

alertas = sum(
    1
    for e in eventos
    if any(
        p in (e["Nivel"] + " " + e["Evento"]).lower()
        for p in [
            "alerta",
            "anomalia",
            "anomalía",
            "critico",
            "crítico",
            "error"
        ]
    )
)

eventos_camara = sum(
    1
    for e in eventos
    if (
        "cam" in e["Fuente"].lower()
        or "vision" in e["Fuente"].lower()
    )
)

eventos_audio = sum(
    1
    for e in eventos
    if any(
        p in e["Fuente"].lower()
        for p in [
            "audio",
            "micro",
            "sonido"
        ]
    )
)


# ============================================================
# TARJETAS DE INDICADORES
# ============================================================

st.divider()

st.header("📊 Indicadores generales")

m1, m2, m3, m4 = st.columns(4)

m1.metric(
    "Eventos registrados",
    total_eventos
)

m2.metric(
    "Alertas detectadas",
    alertas
)

m3.metric(
    "Eventos de cámara",
    eventos_camara
)

m4.metric(
    "Eventos de micrófono",
    eventos_audio
)

st.divider()


# ============================================================
# PESTAÑAS DEL DASHBOARD
# ============================================================

tab_resumen, tab_registro, tab_analisis = st.tabs(
    [
        "📊 Resumen",
        "📋 Registro de eventos",
        "📈 Análisis"
    ]
)


# ============================================================
# PESTAÑA RESUMEN
# ============================================================

with tab_resumen:

    st.header("Estado de los módulos")

    c1, c2, c3 = st.columns(3)

    with c1:

        st.markdown("### 📷 Cámara / Visión")

        if eventos_camara:

            st.success(
                f"Se encontraron {eventos_camara} "
                "eventos de cámara."
            )

        else:

            st.info(
                "No hay eventos de cámara "
                "en los registros cargados."
            )

    with c2:

        st.markdown("### 🎙️ Micrófono / Audio")

        if eventos_audio:

            st.success(
                f"Se encontraron {eventos_audio} "
                "eventos de audio."
            )

        else:

            st.info(
                "No hay eventos de micrófono "
                "en los registros cargados."
            )

    with c3:

        st.markdown("### 🧠 Núcleo SOC")

        if eventos:

            st.success(
                "Registro de eventos disponible."
            )

        else:

            st.info(
                "Esperando registros del sistema."
            )

    st.divider()

    st.subheader("Eventos más recientes")

    if eventos:

        recientes = [
            {
                k: e[k]
                for k in [
                    "Fecha y hora",
                    "Fuente",
                    "Evento",
                    "Nivel",
                    "Detalle"
                ]
            }
            for e in eventos[:10]
        ]

        st.dataframe(
            pd.DataFrame(recientes),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Todavía no hay eventos para mostrar. "
            "Ejecuta integracion/mini_soc_integrado.py "
            "para generar registros."
        )


# ============================================================
# PESTAÑA REGISTRO DE EVENTOS
# ============================================================

with tab_registro:

    st.header("Registro completo de eventos")

    if eventos:

        tabla = pd.DataFrame([
            {
                k: e[k]
                for k in [
                    "Fecha y hora",
                    "Fuente",
                    "Evento",
                    "Nivel",
                    "Detalle"
                ]
            }
            for e in eventos
        ])

        st.dataframe(
            tabla,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "⬇️ Descargar registros como CSV",
            data=tabla.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="eventos_mini_soc.csv",
            mime="text/csv"
        )

    else:

        st.info(
            "No hay registros disponibles todavía."
        )


# ============================================================
# PESTAÑA ANALISIS
# ============================================================

with tab_analisis:

    st.header("Análisis de eventos")

    if eventos:

        analisis_col1, analisis_col2 = st.columns(2)

        with analisis_col1:

            st.subheader(
                "Eventos por fuente"
            )

            por_fuente = pd.Series(
                [
                    e["Fuente"]
                    for e in eventos
                ]
            ).value_counts()

            st.bar_chart(por_fuente)

        with analisis_col2:

            st.subheader(
                "Eventos por nivel"
            )

            por_nivel = pd.Series(
                [
                    e["Nivel"]
                    for e in eventos
                ]
            ).value_counts()

            st.bar_chart(por_nivel)

        st.divider()

        st.subheader(
            "Resumen estadístico"
        )

        resumen = pd.DataFrame([
            {
                "Indicador": "Total de eventos",
                "Cantidad": total_eventos
            },
            {
                "Indicador": "Alertas detectadas",
                "Cantidad": alertas
            },
            {
                "Indicador": "Eventos de cámara",
                "Cantidad": eventos_camara
            },
            {
                "Indicador": "Eventos de micrófono",
                "Cantidad": eventos_audio
            }
        ])

        st.dataframe(
            resumen,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Cuando el sistema genere eventos, "
            "aquí aparecerán los gráficos de análisis."
        )


# ============================================================
# PIE DE PAGINA
# ============================================================

st.divider()

st.caption(
    "MINI-SOC MULTIMODAL | Proyecto académico de ciberseguridad. "
    "El panel muestra los eventos guardados en los archivos "
    "de registro y no representa por sí solo una conexión "
    "en vivo con los sensores."
)