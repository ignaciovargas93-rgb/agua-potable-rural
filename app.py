"""
Agua Potable Rural en Chile - Solemne II, Taller de Programación II (USS)
Autores: Juan Ignacio Vargas y Sergio Pizarro Vásquez

La aplicación:
  1. consulta con GET la API REST de datos.gob.cl,
  2. limpia los datos con pandas,
  3. los analiza y grafica con matplotlib,
  4. los presenta en una interfaz web hecha con Streamlit.

Para ejecutarla:  streamlit run app.py
"""
import io
import json

import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st

# ---------------------------------------------------------------
# CONFIGURACIÓN
# ---------------------------------------------------------------
API_URL = "https://datos.gob.cl/api/3/action/package_show"
DATASET_ID = "listado-de-sistemas-de-agua-potable-rural-en-chile"
RECURSO_ID = "77ae7ccf-6387-4a4a-9881-0dd2b9ebc0bb"
AZUL = "#2a78d6"
GRIS = "#5f5e5a"

# Nombre original de la columna (sin espacios sobrantes) -> nombre simple
COLUMNAS = {
    "Región": "region",
    "Provincia": "provincia",
    "Comuna": "comuna",
    "Nombre oficial sistema": "nombre",
    "año puesta en marcha": "anio",
    "N° de Arranques a diciembre 2020": "arranques",
    "Tipo": "tipo",
    "Beneficiarios/as Estimados a dic 2020 3,10 Benef/arr": "beneficiarios",
    "Administración del Sistema": "administracion",
    "Situación": "situacion",
    "Coord X grados": "longitud",
    "Coord Y grados": "latitud",
}

# Regiones de norte a sur, con nombres cortos para los gráficos
REGIONES = {
    "arica y parinacota": "Arica y Parinacota",
    "tarapacá": "Tarapacá",
    "antofagasta": "Antofagasta",
    "atacama": "Atacama",
    "coquimbo": "Coquimbo",
    "valparaíso": "Valparaíso",
    "metropolitana de santiago": "Metropolitana",
    "libertador general bernardo o'higgins": "O'Higgins",
    "maule": "Maule",
    "ñuble": "Ñuble",
    "biobío": "Biobío",
    "araucanía": "Araucanía",
    "los ríos": "Los Ríos",
    "los lagos": "Los Lagos",
    "aysen del general carlos ibáñez del campo": "Aysén",
    "magallanes y de la antártica chilena": "Magallanes",
}


# ---------------------------------------------------------------
# 1. OBTENCIÓN DE DATOS (API REST, método GET)
# ---------------------------------------------------------------
def consultar_api():
    """GET a la API: devuelve la ficha del recurso (un diccionario)."""
    respuesta = requests.get(API_URL, params={"id": DATASET_ID}, timeout=30)
    respuesta.raise_for_status()            # error si el código no es 200
    contenido = json.loads(respuesta.text)  # texto JSON -> diccionario
    if not contenido.get("success"):
        raise ValueError("La API respondió, pero informó un error.")
    for recurso in contenido["result"]["resources"]:
        if recurso["id"] == RECURSO_ID:
            return recurso
    raise ValueError("El recurso ya no aparece en el conjunto de datos.")


def descargar_tabla(url):
    """GET al enlace que entregó la API: devuelve la tabla sin limpiar."""
    respuesta = requests.get(url, timeout=60)
    respuesta.raise_for_status()
    # Las dos primeras filas del Excel están vacías: los títulos van en la 3
    return pd.read_excel(io.BytesIO(respuesta.content), header=2)


# ---------------------------------------------------------------
# 2. LIMPIEZA
# ---------------------------------------------------------------
def limpiar(tabla):
    """Ordena columnas, tipos de dato y textos escritos de varias formas."""
    df = tabla.copy()
    # Quita espacios dobles y saltos de línea de los títulos
    df.columns = [" ".join(str(c).split()) for c in df.columns]
    df = df.rename(columns=COLUMNAS)[list(COLUMNAS.values())]

    # Quita espacios sobrantes de los textos
    for col in ["region", "provincia", "comuna", "nombre", "tipo",
                "administracion", "situacion"]:
        df[col] = df[col].str.split().str.join(" ")

    # Unifica mayúsculas ("LOS RÍOS" y "Los Ríos" son la misma región)
    df["region"] = df["region"].str.lower().map(REGIONES).fillna(df["region"])
    df["comuna"] = df["comuna"].str.title()
    df["tipo"] = df["tipo"].str.capitalize().replace(
        {"Básico progresivo": "Básico"})
    df["administracion"] = df["administracion"].str.capitalize()

    for col in ["anio", "arranques", "beneficiarios", "longitud", "latitud"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Solo sistemas activos y con número de arranques informado
    df = df[(df["situacion"] == "Activo") & df["arranques"].notna()]
    return df.reset_index(drop=True)


@st.cache_data(ttl=3600, show_spinner="Consultando la API de datos.gob.cl...")
def cargar_datos():
    """Une los pasos. El caché evita repetir la consulta en cada clic."""
    recurso = consultar_api()
    return limpiar(descargar_tabla(recurso["url"])), recurso


# ---------------------------------------------------------------
# 3. ANÁLISIS
# ---------------------------------------------------------------
def resumen_por_region(df):
    """Sistemas, arranques, beneficiarios y mediana de arranques por región."""
    return df.groupby("region").agg(
        sistemas=("nombre", "size"),
        arranques=("arranques", "sum"),
        beneficiarios=("beneficiarios", "sum"),
        mediana_arranques=("arranques", "median"),
    )


def sistemas_por_decada(df):
    """Cuántos sistemas partieron en cada década (sin los que no traen año)."""
    decada = (df["anio"].dropna() // 10 * 10).astype(int)
    return decada.value_counts().sort_index()


def participacion_mayores(df, fraccion=0.10):
    """% de los arranques que concentran los sistemas más grandes."""
    cantidad = max(1, round(len(df) * fraccion))
    return df["arranques"].nlargest(cantidad).sum() / df["arranques"].sum() * 100


def numero(valor, decimales=0):
    """Formato chileno: 1.234.567,8"""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


# ---------------------------------------------------------------
# 4. GRÁFICOS
# ---------------------------------------------------------------
def quitar_bordes(ax):
    for lado in ["top", "right", "left", "bottom"]:
        ax.spines[lado].set_visible(False)
    ax.tick_params(length=0, colors=GRIS)


def grafico_barras_h(serie, titulo, decimales=0):
    """Barras horizontales, de mayor a menor, con su valor al lado."""
    serie = serie.sort_values()
    fig, ax = plt.subplots(figsize=(7, 0.36 * len(serie) + 1))
    barras = ax.barh(serie.index.astype(str), serie.values, color=AZUL, height=0.65)
    ax.bar_label(barras, [numero(v, decimales) for v in serie.values],
                 padding=4, color=GRIS, fontsize=9)
    ax.set_title(titulo, loc="left", fontsize=11, fontweight="bold")
    ax.set_xticks([])
    ax.margins(x=0.14)
    quitar_bordes(ax)
    fig.tight_layout()
    return fig


def grafico_decadas(serie, titulo="Sistemas según década de puesta en marcha"):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    barras = ax.bar([f"{d}s" for d in serie.index], serie.values,
                    color=AZUL, width=0.65)
    ax.bar_label(barras, [numero(v) for v in serie.values], padding=3, color=GRIS)
    ax.set_title(titulo,
                 loc="left", fontsize=11, fontweight="bold")
    ax.set_yticks([])
    ax.margins(y=0.12)
    quitar_bordes(ax)
    fig.tight_layout()
    return fig


def grafico_histograma(df):
    """Distribución del tamaño. Los de más de 1.500 van en la última barra."""
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.hist(df["arranques"].clip(upper=1500), bins=range(0, 1601, 100),
            color=AZUL, edgecolor="white", linewidth=1.5)
    mediana = df["arranques"].median()
    ax.axvline(mediana, color="#0b0b0b", linewidth=1.5, linestyle="--")
    ax.annotate(f"Mediana: {numero(mediana)}", (mediana, 0.93),
                xycoords=("data", "axes fraction"), xytext=(6, 0),
                textcoords="offset points",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    ax.set_title("Tamaño de los sistemas", loc="left", fontsize=11,
                 fontweight="bold")
    ax.set_xlabel("Arranques por sistema (la última barra agrupa 1.500 o más)",
                  color=GRIS)
    ax.set_ylabel("Sistemas", color=GRIS)
    ax.xaxis.set_major_formatter(lambda v, _: numero(v))
    quitar_bordes(ax)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------
# 5. INTERFAZ WEB (Streamlit)
# ---------------------------------------------------------------
def aplicar_filtros(df):
    """Dibuja los filtros en la barra lateral y devuelve los datos filtrados."""
    st.sidebar.header("Filtros")
    regiones = st.sidebar.multiselect(
        "Región", [r for r in REGIONES.values() if r in set(df["region"])],
        placeholder="Todas")
    if regiones:
        df = df[df["region"].isin(regiones)]

    comunas = st.sidebar.multiselect(
        "Comuna", sorted(df["comuna"].unique()), placeholder="Todas")
    if comunas:
        df = df[df["comuna"].isin(comunas)]

    tipos = st.sidebar.multiselect(
        "Tipo de sistema", sorted(df["tipo"].unique()), placeholder="Todos")
    if tipos:
        df = df[df["tipo"].isin(tipos)]

    administracion = st.sidebar.selectbox(
        "Administración", ["Todas"] + sorted(df["administracion"].unique()))
    if administracion != "Todas":
        df = df[df["administracion"] == administracion]

    minimo = st.sidebar.number_input(
        "Mínimo de arranques", min_value=0, value=0, step=50)
    return df[df["arranques"] >= minimo]


def main():
    st.set_page_config(page_title="Agua Potable Rural en Chile",
                       page_icon="💧", layout="wide")
    st.title("💧 Agua Potable Rural en Chile")
    st.write("Explora los sistemas de agua potable rural registrados por el "
             "Ministerio de Obras Públicas, con datos a diciembre de 2020.")

    try:
        datos, recurso = cargar_datos()
    except (requests.RequestException, ValueError, KeyError) as error:
        st.error("No se pudieron obtener los datos desde datos.gob.cl. "
                 "Revisa tu conexión y recarga la página.")
        st.caption(f"Detalle técnico: {error}")
        st.stop()

    df = aplicar_filtros(datos)
    if df.empty:
        st.warning("Ningún sistema cumple esos filtros. Prueba con otros.")
        st.stop()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Cantidad de sistemas", numero(len(df)))
    c2.metric("Arranques", numero(df["arranques"].sum()))
    c3.metric("Beneficiarios estimados", numero(df["beneficiarios"].sum()))
    c4.metric("Mediana de arranques", numero(df["arranques"].median()))

    regiones, tamano, historia, mapa, tabla, acerca = st.tabs(
        ["Regiones", "Tamaño", "Historia", "Mapa", "Datos", "Conclusiones"])

    with regiones:
        opciones = {
            "Cantidad de sistemas": "sistemas",
            "Beneficiarios estimados": "beneficiarios",
            "Mediana de arranques por sistema": "mediana_arranques",
        }
        elegido = st.radio("¿Qué quieres comparar?", list(opciones), horizontal=True)
        st.pyplot(grafico_barras_h(resumen_por_region(df)[opciones[elegido]],
                                   f"{elegido} por región"))

    with tamano:
        st.pyplot(grafico_histograma(df))
        st.write(f"El 10 % de los sistemas más grandes concentra el "
                 f"**{numero(participacion_mayores(df), 1)} %** de los arranques.")
        st.pyplot(grafico_barras_h(df["administracion"].value_counts(),
                                   "Sistemas según quién los administra"))
        st.pyplot(grafico_barras_h(
            df.groupby("administracion")["arranques"].median(),
            "Mediana de arranques según quién los administra"))

    with historia:
        decadas = sistemas_por_decada(df)
        if decadas.empty:
            st.info("Los sistemas elegidos no informan año de puesta en marcha.")
        else:
            st.pyplot(grafico_decadas(decadas))
            con_anio = df.dropna(subset=["anio"])
            decada = (con_anio["anio"] // 10 * 10).astype(int)
            st.pyplot(grafico_decadas(
                con_anio.groupby(decada)["arranques"].median(),
                "Mediana de arranques según década de puesta en marcha"))
        st.caption(f"{numero(df['anio'].isna().sum())} sistemas no informan año "
                   "y no aparecen en este gráfico.")

    with mapa:
        puntos = df.dropna(subset=["latitud", "longitud"])
        if puntos.empty:
            st.info("Los sistemas elegidos no informan coordenadas.")
        else:
            st.map(puntos, latitude="latitud", longitude="longitud",
                   color=AZUL, size=400)
        st.caption(f"{numero(len(df) - len(puntos))} sistemas no informan "
                   "coordenadas y no aparecen en el mapa.")

    with tabla:
        region = st.selectbox(
            "Región que quieres ver y descargar",
            ["Todas"] + sorted(df["region"].unique()))
        vista = df if region == "Todas" else df[df["region"] == region]
        st.write(f"**{numero(len(vista))} sistemas** en la tabla.")
        st.dataframe(vista, hide_index=True)
        st.download_button("Descargar estos datos (CSV)",
                           vista.to_csv(index=False).encode("utf-8-sig"),
                           "agua_potable_rural.csv", "text/csv")

    with acerca:
        mostrar_conclusiones(datos, recurso)


def mostrar_conclusiones(datos, recurso):
    """Las cifras se calculan con todo el país, sin importar los filtros."""
    region = resumen_por_region(datos)
    mayor = region["beneficiarios"].idxmax()
    parte = region["beneficiarios"].max() / region["beneficiarios"].sum() * 100
    comites = (datos["administracion"] == "Comité").mean() * 100
    grande = region["mediana_arranques"].idxmax()
    tamano = datos.groupby("administracion")["arranques"].median()

    st.subheader("Conclusiones a nivel nacional")
    st.markdown(f"""
- **{mayor}** es la región con más beneficiarios estimados:
  {numero(region.loc[mayor, 'beneficiarios'])} personas, el {numero(parte, 1)} % del total.
- **El servicio se apoya en la comunidad:** los comités administran el
  {numero(comites, 1)} % de los sistemas.
- **Predominan los sistemas pequeños:** la mitad tiene
  {numero(datos['arranques'].median())} arranques o menos, mientras el 10 % más
  grande concentra el {numero(participacion_mayores(datos), 1)} % de los arranques.
- **Tener más sistemas no significa tener sistemas grandes:** la región
  con la mediana más alta es {grande}, con {numero(region.loc[grande, 'mediana_arranques'])} arranques.
- **Las cooperativas son pocas, pero más grandes:** su mediana es de
  {numero(tamano['Cooperativa'])} arranques, frente a {numero(tamano['Comité'])} de los comités.
""")
    st.subheader("Límites de los datos")
    st.markdown("""
- Los beneficiarios son una **estimación** del MOP: 3,10 personas por arranque.
  No son un conteo de personas.
- Los datos son de diciembre de 2020, así que no muestran la situación actual.
- Se excluyen el sistema fusionado y el que no informa arranques.
- El año corresponde a los sistemas que siguen en el registro; no muestra los
  que pudieron cerrar antes.
""")
    st.caption(f"Fuente: datos.gob.cl, Ministerio de Obras Públicas. "
               f"Archivo consultado mediante la API: {recurso['name']}")


if __name__ == "__main__":
    main()
