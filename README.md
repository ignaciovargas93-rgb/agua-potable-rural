# Agua Potable Rural en Chile

Aplicación web en Streamlit que consulta la API de datos.gob.cl y analiza los sistemas de agua potable rural del país.

**Aplicación:** https://agua-potable-rural-chile.streamlit.app

## Cómo obtiene los datos

1. `consultar_api()` hace un GET a `package_show` y lee la respuesta en JSON.
2. `descargar_tabla()` hace un GET al enlace que entrega la API y carga el Excel con pandas.
3. `limpiar()` ordena columnas, textos y tipos de dato.

## Ejecutar en el computador

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Fuente

Listado de Sistemas de Agua Potable Rural en Chile, Ministerio de Obras Públicas, datos.gob.cl. Datos a diciembre de 2020.
