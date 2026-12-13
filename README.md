# Análisis Financiero SUBE — Ciudad de Santa Fe (2026)

Aplicación web interactiva desarrollada en **Streamlit** para analizar el estado de resultados estimado, la estructura de costos y la evolución mensual de ganancias/pérdidas del transporte público de pasajeros (datos SUBE) en el Municipio de Santa Fe (período Enero–Noviembre 2026).

## Funcionalidades

- **Supuestos financieros dinámicos (barra lateral):** ajustá en tiempo real el valor del boleto, porcentaje de costos variables, empleados por línea, salario mensual por empleado y gasto diario de combustible por empleado.
- **Análisis por Línea:** selector de las 15 líneas regulares (`LINEA_001_SFE` a `LINEA_022_SFE`), tarjetas KPI acumuladas (Pasajes totales, Ingresos brutos, Ganancia neta acumulada y Promedio mensual), tabla mensual estilizada en formato moneda argentino (`$ 1.234.567,00`) con resaltado de meses negativos y fila de total, más gráficos de cascada acumulado y mensual.
- **Análisis por Empresa:** balance consolidado, KPIs, tablas estilizadas y gráficos de cascada para `ERSA URBANO SA` y `EMPRESA RECREO S R L`.

## Estructura del proyecto

```text
.
├── app.py                            # Aplicación principal de Streamlit
├── santa_fe_municipio_santa_fe.csv   # Dataset municipal filtrado (fuente principal)
├── requirements.txt                  # Dependencias Python para despliegue
├── .gitignore                        # Exclusiones de Git
└── README.md                         # Documentación del proyecto
```

## Estructura de datos

La aplicación utiliza `santa_fe_municipio_santa_fe.csv` como fuente principal. Las columnas esperadas son:

| Columna | Descripción |
| :--- | :--- |
| `DIA_TRANSPORTE` | Fecha de operación (`YYYY-MM-DD`) |
| `NOMBRE_EMPRESA` | Empresa prestataria del servicio |
| `LINEA` | Identificador de la línea de colectivo |
| `AMBA` | Indicador AMBA (`SI` / `NO`) |
| `TIPO_TRANSPORTE` | Tipo de transporte (`COLECTIVO`) |
| `JURISDICCION` | Jurisdicción (`MUNICIPAL`) |
| `PROVINCIA` | Provincia (`SANTA FE`) |
| `MUNICIPIO` | Municipio (`SANTA FE`) |
| `CANTIDAD` | Cantidad diaria de pasajes registrados por SUBE |
| `DATO_PRELIMINAR` | Indicador de dato preliminar (`SI` / `NO`) |

> **Fallback automático:** si `santa_fe_municipio_santa_fe.csv` no existe en el directorio, la aplicación busca automáticamente `dat-ab-usos-2026.csv`, filtra `PROVINCIA == "SANTA FE"` y `MUNICIPIO == "SANTA FE"` y genera el CSV municipal. Diciembre 2026 se excluye del cálculo por tratarse de un mes incompleto.

## Ejecución local

1. Instalá las dependencias:
   ```bash
   pip install -r requirements.txt
   ```
2. Ejecutá la aplicación:
   ```bash
   streamlit run app.py
   ```

## Despliegue en Streamlit Cloud

El repositorio está listo para conectarse directamente desde [Streamlit Community Cloud](https://share.streamlit.io/), seleccionando `app.py` como archivo principal.
