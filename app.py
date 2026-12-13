from pathlib import Path
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
import streamlit as st

# ==============================================================================
# CONFIGURACIÓN GENERAL DE LA PÁGINA
# ==============================================================================
st.set_page_config(
    page_title="Análisis Financiero SUBE - Santa Fe",
    layout="wide",
)

BASE_DIR = Path(__file__).resolve().parent
CSV_MUNICIPIO = BASE_DIR / "santa_fe_municipio_santa_fe.csv"
CSV_ORIGEN = BASE_DIR / "dat-ab-usos-2026.csv"

LINEAS_REGULARES = [
    "LINEA_001_SFE",
    "LINEA_002_SFE",
    "LINEA_003_SFE",
    "LINEA_004_SFE",
    "LINEA_005_SFE",
    "LINEA_008_SFE",
    "LINEA_009_SFE",
    "LINEA_010_SFE",
    "LINEA_011_SFE",
    "LINEA_013_SFE",
    "LINEA_014_SFE",
    "LINEA_015_SFE",
    "LINEA_016_SFE",
    "LINEA_018_SFE",
    "LINEA_022_SFE",
]

EMPRESAS_ANALIZAR = [
    "ERSA URBANO SA",
    "EMPRESA RECREO S R L",
]

MESES_CORTOS = {
    "2026-01": "Ene",
    "2026-02": "Feb",
    "2026-03": "Mar",
    "2026-04": "Abr",
    "2026-05": "May",
    "2026-06": "Jun",
    "2026-07": "Jul",
    "2026-08": "Ago",
    "2026-09": "Sep",
    "2026-10": "Oct",
    "2026-11": "Nov",
}


# ==============================================================================
# FUNCIONES DE FORMATO NUMÉRICO ARGENTINO Y ESTILO
# ==============================================================================
def fmt_pesos(val: float) -> str:
    signo = "-" if val < 0 else ""
    formateado = f"{abs(val):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{signo}$ {formateado}"


def fmt_entero(val: float) -> str:
    return f"{int(round(val)):,}".replace(",", ".")


def fmt_millones(val: float, mostrar_mas: bool = False) -> str:
    if val < 0:
        signo = "-"
    elif val > 0 and mostrar_mas:
        signo = "+"
    else:
        signo = ""
    numero = f"{abs(val):,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{signo}${numero}M"


def resaltar_filas(row: pd.Series) -> list[str]:
    if row["MES"] == "TOTAL ACUMULADO":
        return ["font-weight: bold; background-color: #1f4e78; color: white"] * len(row)
    if row["Ganancia Final"] < 0:
        return ["background-color: #f8d7da; color: #721c24"] * len(row)
    return [""] * len(row)


# ==============================================================================
# CARGA Y LIMPIEZA DE DATOS (CON FALLBACK SEGURO Y CACHÉ)
# ==============================================================================
@st.cache_data(show_spinner="Cargando datos SUBE de Santa Fe...")
def cargar_datos() -> pd.DataFrame:
    if CSV_MUNICIPIO.exists():
        df = pd.read_csv(CSV_MUNICIPIO, low_memory=False)
    elif CSV_ORIGEN.exists():
        df_raw = pd.read_csv(CSV_ORIGEN, low_memory=False)
        prov_mask = df_raw["PROVINCIA"].astype(str).str.strip().str.upper() == "SANTA FE"
        muni_mask = df_raw["MUNICIPIO"].astype(str).str.strip().str.upper() == "SANTA FE"
        df = df_raw[prov_mask & muni_mask].copy()
        try:
            df.to_csv(CSV_MUNICIPIO, index=False, encoding="utf-8-sig")
        except OSError:
            pass
    else:
        raise FileNotFoundError(
            f"No se encontró '{CSV_MUNICIPIO.name}' ni el archivo fuente '{CSV_ORIGEN.name}' "
            "en el directorio del proyecto."
        )

    df = df.copy()
    df["DIA_TRANSPORTE"] = pd.to_datetime(df["DIA_TRANSPORTE"], errors="coerce")
    df = df.dropna(subset=["DIA_TRANSPORTE"]).copy()
    df["MES"] = df["DIA_TRANSPORTE"].dt.to_period("M").astype(str)
    df["CANTIDAD"] = pd.to_numeric(df["CANTIDAD"], errors="coerce").fillna(0)
    df["LINEA_NORM"] = df["LINEA"].astype(str).str.strip().str.upper()
    df["EMPRESA_NORM"] = df["NOMBRE_EMPRESA"].astype(str).str.strip().str.upper()

    # Excluimos diciembre (mes incompleto)
    df = df[df["MES"] != "2026-12"].copy()
    return df


# ==============================================================================
# LÓGICA FINANCIERA POR LÍNEA Y POR EMPRESA
# ==============================================================================
def calcular_resumen_linea(
    df: pd.DataFrame,
    linea: str,
    valor_boleto: float,
    pct_costo_variable: float,
    cant_empleados: int,
    salario_empleado: float,
    combustible_empleado_dia: float,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    costo_fijo_mensual = cant_empleados * salario_empleado
    combustible_diario_total = cant_empleados * combustible_empleado_dia
    col_var = f"Costos Variables ({int(round(pct_costo_variable * 100))}%)"

    df_linea = df[df["LINEA_NORM"] == linea.strip().upper()].copy()
    if df_linea.empty:
        return pd.DataFrame(), pd.DataFrame(), ""

    empresa = str(df_linea["NOMBRE_EMPRESA"].iloc[0]).strip()
    df_linea["INGRESOS"] = df_linea["CANTIDAD"] * valor_boleto

    resumen = (
        df_linea.groupby("MES", as_index=False)
        .agg(
            Días=("CANTIDAD", "count"),
            Pasajes=("CANTIDAD", "sum"),
            Ingresos=("INGRESOS", "sum"),
        )
        .sort_values("MES")
        .reset_index(drop=True)
    )

    resumen["Combustible"] = resumen["Días"] * combustible_diario_total
    resumen[col_var] = resumen["Ingresos"] * pct_costo_variable
    resumen["Costos Fijos (Empleados)"] = costo_fijo_mensual
    resumen["Ganancia Final"] = (
        resumen["Ingresos"]
        - resumen["Combustible"]
        - resumen[col_var]
        - resumen["Costos Fijos (Empleados)"]
    )

    fila_total = pd.DataFrame(
        [
            {
                "MES": "TOTAL ACUMULADO",
                "Días": resumen["Días"].sum(),
                "Pasajes": resumen["Pasajes"].sum(),
                "Ingresos": resumen["Ingresos"].sum(),
                "Combustible": resumen["Combustible"].sum(),
                col_var: resumen[col_var].sum(),
                "Costos Fijos (Empleados)": resumen["Costos Fijos (Empleados)"].sum(),
                "Ganancia Final": resumen["Ganancia Final"].sum(),
            }
        ]
    )
    resumen_con_total = pd.concat([resumen, fila_total], ignore_index=True)
    return resumen, resumen_con_total, empresa


def calcular_resumen_empresa(
    df: pd.DataFrame,
    empresa: str,
    valor_boleto: float,
    pct_costo_variable: float,
    cant_empleados_por_linea: int,
    salario_empleado: float,
    combustible_empleado_dia: float,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    costo_fijo_por_linea = cant_empleados_por_linea * salario_empleado
    combustible_dia_por_linea = cant_empleados_por_linea * combustible_empleado_dia
    col_var = f"Costos Variables ({int(round(pct_costo_variable * 100))}%)"

    df_emp = df[df["EMPRESA_NORM"] == empresa.strip().upper()].copy()
    if df_emp.empty:
        return pd.DataFrame(), pd.DataFrame(), []

    lineas_operadas = sorted(df_emp["LINEA"].astype(str).str.strip().unique().tolist())
    df_emp["INGRESOS"] = df_emp["CANTIDAD"] * valor_boleto

    resumen = (
        df_emp.groupby("MES", as_index=False)
        .agg(
            Líneas=("LINEA", "nunique"),
            Días_Línea=("CANTIDAD", "count"),
            Pasajes=("CANTIDAD", "sum"),
            Ingresos=("INGRESOS", "sum"),
        )
        .sort_values("MES")
        .reset_index(drop=True)
    )

    resumen["Combustible"] = resumen["Días_Línea"] * combustible_dia_por_linea
    resumen[col_var] = resumen["Ingresos"] * pct_costo_variable
    resumen["Costos Fijos (Empleados)"] = resumen["Líneas"] * costo_fijo_por_linea
    resumen["Ganancia Final"] = (
        resumen["Ingresos"]
        - resumen["Combustible"]
        - resumen[col_var]
        - resumen["Costos Fijos (Empleados)"]
    )

    fila_total = pd.DataFrame(
        [
            {
                "MES": "TOTAL ACUMULADO",
                "Líneas": df_emp["LINEA"].nunique(),
                "Días_Línea": resumen["Días_Línea"].sum(),
                "Pasajes": resumen["Pasajes"].sum(),
                "Ingresos": resumen["Ingresos"].sum(),
                "Combustible": resumen["Combustible"].sum(),
                col_var: resumen[col_var].sum(),
                "Costos Fijos (Empleados)": resumen["Costos Fijos (Empleados)"].sum(),
                "Ganancia Final": resumen["Ganancia Final"].sum(),
            }
        ]
    )
    resumen_con_total = pd.concat([resumen, fila_total], ignore_index=True)
    return resumen, resumen_con_total, lineas_operadas


def estilizar_tabla(
    df_con_total: pd.DataFrame,
    cols_entero: list[str],
    col_var: str,
):
    cols_moneda = [
        "Ingresos",
        "Combustible",
        col_var,
        "Costos Fijos (Empleados)",
        "Ganancia Final",
    ]
    formato = {
        **{col: fmt_entero for col in cols_entero},
        **{col: fmt_pesos for col in cols_moneda},
    }
    return (
        df_con_total.style.hide(axis="index")
        .format(formato)
        .set_properties(**{"text-align": "right"})
        .set_properties(subset=["MES"], **{"text-align": "center", "font-weight": "bold"})
        .set_properties(subset=["Ganancia Final"], **{"font-weight": "bold"})
        .apply(resaltar_filas, axis=1)
    )


# ==============================================================================
# GRÁFICOS DE CASCADA (MATPLOTLIB)
# ==============================================================================
def crear_grafico_cascada_acumulada(
    df_mensual: pd.DataFrame,
    col_var: str,
    pct_costo_variable: float,
    titulo: str,
    etiqueta_fijos: str = "Costos Fijos\n(Empleados)",
    etiqueta_final: str = "Ganancia\nAnualizada",
) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=130)

    ingresos = df_mensual["Ingresos"].sum() / 1e6
    combustible = -df_mensual["Combustible"].sum() / 1e6
    costos_var = -df_mensual[col_var].sum() / 1e6
    costos_fijos = -df_mensual["Costos Fijos (Empleados)"].sum() / 1e6
    ganancia = df_mensual["Ganancia Final"].sum() / 1e6

    etiquetas = [
        "Ingresos\nBrutos",
        "Combustible",
        f"Costos Var.\n({int(round(pct_costo_variable * 100))}%)",
        etiqueta_fijos,
        etiqueta_final,
    ]
    valores = [ingresos, combustible, costos_var, costos_fijos, ganancia]
    bases = [
        0.0,
        ingresos,
        ingresos + combustible,
        ingresos + combustible + costos_var,
        0.0,
    ]
    colores = [
        "#2b5c8f",
        "#d9534f",
        "#e67e22",
        "#c0392b",
        "#27ae60" if ganancia >= 0 else "#922b21",
    ]

    x = np.arange(len(etiquetas))
    ax.bar(
        x,
        valores,
        bottom=bases,
        color=colores,
        edgecolor="black",
        linewidth=0.8,
        width=0.52,
        zorder=3,
    )

    niveles = [
        ingresos,
        ingresos + combustible,
        ingresos + combustible + costos_var,
        ganancia,
    ]
    for i, nivel in enumerate(niveles):
        ax.plot(
            [x[i] + 0.26, x[i + 1] - 0.26],
            [nivel, nivel],
            color="#555555",
            linestyle="--",
            linewidth=1.0,
            zorder=2,
        )

    puntos = [0.0, ingresos, ingresos + combustible, ingresos + combustible + costos_var, ganancia]
    y_min = min(puntos)
    y_max = max(puntos)
    rango = y_max - y_min if y_max != y_min else 10.0

    for i, (val, base) in enumerate(zip(valores, bases)):
        texto = fmt_millones(val, mostrar_mas=False)
        color_txt = "#7f1d1d" if val < 0 else ("#145a32" if i == 4 else "#111111")

        if val >= 0:
            ax.text(
                x[i],
                base + val + rango * 0.02,
                texto,
                ha="center",
                va="bottom",
                fontsize=9.5,
                fontweight="bold",
                color=color_txt,
            )
        elif i == 4:
            ax.text(
                x[i],
                base + val - rango * 0.025,
                texto,
                ha="center",
                va="top",
                fontsize=9.5,
                fontweight="bold",
                color=color_txt,
            )
        else:
            ax.text(
                x[i],
                base + rango * 0.02,
                texto,
                ha="center",
                va="bottom",
                fontsize=9.5,
                fontweight="bold",
                color=color_txt,
            )

    ax.axhline(0, color="black", linewidth=1.0, zorder=2)
    ax.set_title(titulo, fontsize=12, fontweight="bold", pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(etiquetas, fontsize=9.8, fontweight="bold")
    ax.set_ylabel("Millones de Pesos ($ ARS)", fontsize=10, fontweight="bold")
    ax.set_ylim(y_min - rango * 0.14, y_max + rango * 0.15)
    ax.yaxis.set_major_formatter(
        ticker.FuncFormatter(lambda y, _: f"${y:,.0f}M".replace(",", "."))
    )
    ax.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)
    fig.tight_layout()
    return fig


def crear_grafico_cascada_mensual(
    df_mensual: pd.DataFrame,
    titulo: str,
) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(13.5, 5.4), dpi=130)

    vals_mes = (df_mensual["Ganancia Final"] / 1e6).tolist()
    total_acum = sum(vals_mes)

    etiquetas = [MESES_CORTOS.get(m, m) for m in df_mensual["MES"]] + ["TOTAL\nACUM."]
    valores = vals_mes + [total_acum]

    acum = 0.0
    bases = []
    for v in vals_mes:
        bases.append(acum)
        acum += v
    bases.append(0.0)

    colores = ["#c0392b" if v < 0 else "#27ae60" for v in vals_mes] + ["#1f4e78"]

    x = np.arange(len(etiquetas))
    ax.bar(
        x,
        valores,
        bottom=bases,
        color=colores,
        edgecolor="black",
        linewidth=0.8,
        width=0.58,
        zorder=3,
    )

    running = 0.0
    for i in range(len(vals_mes)):
        running += vals_mes[i]
        ax.plot(
            [x[i] + 0.29, x[i + 1] - 0.29],
            [running, running],
            color="#555555",
            linestyle="--",
            linewidth=1.0,
            zorder=2,
        )

    puntos = [0.0, total_acum]
    r_tmp = 0.0
    for v in vals_mes:
        puntos.append(r_tmp)
        r_tmp += v
        puntos.append(r_tmp)

    y_min, y_max = min(puntos), max(puntos)
    rango = y_max - y_min if y_max != y_min else 10.0

    for i, (val, base) in enumerate(zip(valores, bases)):
        es_mes = i < len(vals_mes)
        texto = fmt_millones(val, mostrar_mas=es_mes)
        color_txt = "#922b21" if val < 0 else ("#1f4e78" if not es_mes else "#145a32")

        if val >= 0:
            y_pos = base + val + rango * 0.025
            va = "bottom"
        else:
            y_pos = base + val - rango * 0.025
            va = "top"

        ax.text(
            x[i],
            y_pos,
            texto,
            ha="center",
            va=va,
            fontsize=9.0,
            fontweight="bold",
            color=color_txt,
        )

    ax.axhline(0, color="black", linewidth=1.0, zorder=2)
    ax.set_title(titulo, fontsize=12, fontweight="bold", pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(etiquetas, fontsize=9.8, fontweight="bold")
    ax.set_ylabel("Millones de Pesos ($ ARS)", fontsize=10, fontweight="bold")
    ax.set_ylim(y_min - rango * 0.16, y_max + rango * 0.16)
    ax.yaxis.set_major_formatter(
        ticker.FuncFormatter(lambda y, _: f"${y:,.0f}M".replace(",", "."))
    )
    ax.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)
    fig.tight_layout()
    return fig


# ==============================================================================
# INTERFAZ PRINCIPAL
# ==============================================================================
def main() -> None:
    st.title("Análisis Financiero SUBE — Ciudad de Santa Fe (Ene–Nov 2026)")
    st.caption(
        "Estado de resultados estimado y gráficos de cascada por línea regular y por empresa "
        "de transporte público municipal. Diciembre 2026 excluido por datos incompletos."
    )

    # Carga de datos
    try:
        df_muni = cargar_datos()
    except FileNotFoundError as exc:
        st.error(str(exc))
        st.stop()

    # Barra lateral con supuestos financieros dinámicos
    st.sidebar.header("Supuestos Financieros")
    st.sidebar.caption("Modificá los parámetros para recalcular todos los resultados en tiempo real.")

    valor_boleto = st.sidebar.number_input(
        "Valor del boleto ($ ARS)",
        min_value=100,
        max_value=50_000,
        value=2100,
        step=100,
    )
    pct_variable_entero = st.sidebar.slider(
        "Costos variables (%)",
        min_value=0,
        max_value=100,
        value=25,
        step=1,
    )
    pct_costo_variable = pct_variable_entero / 100.0

    cant_empleados = st.sidebar.number_input(
        "Empleados por línea",
        min_value=1,
        max_value=300,
        value=32,
        step=1,
    )
    salario_empleado = st.sidebar.number_input(
        "Salario mensual por empleado ($ ARS)",
        min_value=0,
        max_value=50_000_000,
        value=3_000_000,
        step=100_000,
    )
    combustible_empleado_dia = st.sidebar.number_input(
        "Gasto de combustible diario por empleado ($ ARS)",
        min_value=0,
        max_value=5_000_000,
        value=100_000,
        step=5_000,
    )

    costo_fijo_linea = cant_empleados * salario_empleado
    combustible_dia_linea = cant_empleados * combustible_empleado_dia

    st.sidebar.divider()
    st.sidebar.subheader("Costos derivados por línea")
    st.sidebar.markdown(f"- **Costo fijo mensual:** {fmt_pesos(costo_fijo_linea)}")
    st.sidebar.markdown(f"- **Combustible diario:** {fmt_pesos(combustible_dia_linea)}")

    col_var = f"Costos Variables ({pct_variable_entero}%)"

    # Pestañas principales
    tab_linea, tab_empresa = st.tabs(
        ["Análisis por Línea", "Análisis por Empresa"]
    )

    # --------------------------------------------------------------------------
    # PESTAÑA 1: ANÁLISIS POR LÍNEA
    # --------------------------------------------------------------------------
    with tab_linea:
        linea_seleccionada = st.selectbox(
            "Seleccioná la línea regular a analizar",
            options=LINEAS_REGULARES,
            index=LINEAS_REGULARES.index("LINEA_011_SFE"),
        )

        resumen_linea, resumen_linea_total, empresa_linea = calcular_resumen_linea(
            df=df_muni,
            linea=linea_seleccionada,
            valor_boleto=valor_boleto,
            pct_costo_variable=pct_costo_variable,
            cant_empleados=int(cant_empleados),
            salario_empleado=float(salario_empleado),
            combustible_empleado_dia=float(combustible_empleado_dia),
        )

        if resumen_linea.empty:
            st.warning(f"No se encontraron registros para {linea_seleccionada} en el período Ene–Nov 2026.")
        else:
            st.subheader(f"Balance Ene–Nov 2026 — {linea_seleccionada} ({empresa_linea})")

            total_dias = int(resumen_linea["Días"].sum())
            total_pasajes = resumen_linea["Pasajes"].sum()
            total_ingresos = resumen_linea["Ingresos"].sum()
            total_ganancia = resumen_linea["Ganancia Final"].sum()
            promedio_mensual = resumen_linea["Ganancia Final"].mean()

            c1, c2, c3, c4 = st.columns(4)
            c1.metric(
                f"Pasajes totales ({fmt_entero(total_dias)} días)",
                fmt_entero(total_pasajes),
            )
            c2.metric("Ingresos brutos", fmt_pesos(total_ingresos))
            c3.metric("Ganancia neta acumulada", fmt_pesos(total_ganancia))
            c4.metric("Promedio mensual", fmt_pesos(promedio_mensual))

            st.markdown("#### Estado de Resultados Mensual")
            tabla_linea = estilizar_tabla(
                df_con_total=resumen_linea_total,
                cols_entero=["Días", "Pasajes"],
                col_var=col_var,
            )
            st.dataframe(tabla_linea, width="stretch", hide_index=True)

            st.markdown("#### Gráficos de Cascada")
            fig_acum_linea = crear_grafico_cascada_acumulada(
                df_mensual=resumen_linea,
                col_var=col_var,
                pct_costo_variable=pct_costo_variable,
                titulo=(
                    f"1. Cascada de Resultados Acumulados (Ene–Nov 2026) — "
                    f"{linea_seleccionada} ({empresa_linea})"
                ),
                etiqueta_fijos="Costos Fijos\n(Empleados)",
                etiqueta_final="Ganancia\nAnualizada",
            )
            st.pyplot(fig_acum_linea)
            plt.close(fig_acum_linea)

            fig_mens_linea = crear_grafico_cascada_mensual(
                df_mensual=resumen_linea,
                titulo=(
                    f"2. Evolución Mensual de Ganancias / Pérdidas en Cascada (Ene–Nov 2026) — "
                    f"{linea_seleccionada}"
                ),
            )
            st.pyplot(fig_mens_linea)
            plt.close(fig_mens_linea)

    # --------------------------------------------------------------------------
    # PESTAÑA 2: ANÁLISIS POR EMPRESA
    # --------------------------------------------------------------------------
    with tab_empresa:
        for idx, empresa in enumerate(EMPRESAS_ANALIZAR):
            if idx > 0:
                st.divider()

            resumen_emp, resumen_emp_total, lineas_emp = calcular_resumen_empresa(
                df=df_muni,
                empresa=empresa,
                valor_boleto=valor_boleto,
                pct_costo_variable=pct_costo_variable,
                cant_empleados_por_linea=int(cant_empleados),
                salario_empleado=float(salario_empleado),
                combustible_empleado_dia=float(combustible_empleado_dia),
            )

            st.subheader(f"Balance Ene–Nov 2026 — {empresa}")
            if resumen_emp.empty:
                st.warning(f"No se encontraron registros para {empresa} en el período Ene–Nov 2026.")
                continue

            st.caption(
                f"Líneas operadas ({len(lineas_emp)}): {', '.join(lineas_emp)}"
            )

            total_pasajes_emp = resumen_emp["Pasajes"].sum()
            total_ingresos_emp = resumen_emp["Ingresos"].sum()
            total_ganancia_emp = resumen_emp["Ganancia Final"].sum()
            promedio_mensual_emp = resumen_emp["Ganancia Final"].mean()

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Pasajes totales", fmt_entero(total_pasajes_emp))
            m2.metric("Ingresos brutos", fmt_pesos(total_ingresos_emp))
            m3.metric("Ganancia neta acumulada", fmt_pesos(total_ganancia_emp))
            m4.metric("Promedio mensual", fmt_pesos(promedio_mensual_emp))

            st.markdown("#### Estado de Resultados Mensual")
            tabla_emp = estilizar_tabla(
                df_con_total=resumen_emp_total,
                cols_entero=["Líneas", "Días_Línea", "Pasajes"],
                col_var=col_var,
            )
            st.dataframe(tabla_emp, width="stretch", hide_index=True)

            st.markdown("#### Gráficos de Cascada")
            fig_acum_emp = crear_grafico_cascada_acumulada(
                df_mensual=resumen_emp,
                col_var=col_var,
                pct_costo_variable=pct_costo_variable,
                titulo=f"Cascada de Resultados Acumulados (Ene–Nov 2026) — {empresa}",
                etiqueta_fijos="Costos Fijos\n(Sueldos)",
                etiqueta_final="Ganancia\nFinal",
            )
            st.pyplot(fig_acum_emp)
            plt.close(fig_acum_emp)

            fig_mens_emp = crear_grafico_cascada_mensual(
                df_mensual=resumen_emp,
                titulo=(
                    f"Evolución Mensual de Ganancias / Pérdidas en Cascada (Ene–Nov 2026) — "
                    f"{empresa}"
                ),
            )
            st.pyplot(fig_mens_emp)
            plt.close(fig_mens_emp)


if __name__ == "__main__":
    main()
