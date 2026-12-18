import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

from app import load_data


CITY_COLORS = {"Madrid": "#D62728", "Londres": "#1F77B4"}
MONTH_LABELS = {
    1: "Ene",
    2: "Feb",
    3: "Mar",
    4: "Abr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dic",
}
MONTHS = list(MONTH_LABELS)
TEMPERATURE_AVG = "metrics.temperature.avg"
TEMPERATURE_MAX = "metrics.temperature.max"
TEMPERATURE_MIN = "metrics.temperature.min"
PRECIPITATION_AVG = "metrics.precipitation.avg"


@st.cache_data(ttl=3600)
def get_data() -> pd.DataFrame:
    return load_data()
def show_instant_summary(df_total: pd.DataFrame) -> None:
    st.subheader("Resumen instantáneo")
    latest_rows = (
        df_total.sort_values(["year", "month"])
        .groupby("city")
        .tail(1)
        .set_index("city")
    )

    city_columns = st.columns(2)
    for column, city in zip(city_columns, CITY_COLORS):
        if city not in latest_rows.index:
            column.warning(f"No hay datos disponibles para {city}.")
            continue

        latest = latest_rows.loc[city]
        date_label = f"{MONTH_LABELS[int(latest['month'])]} {int(latest['year'])}"
        with column:
            st.markdown(
                f"<h3 style='color:{CITY_COLORS[city]}'>{city}</h3>",
                unsafe_allow_html=True,
            )
            st.caption(f"Último dato disponible: {date_label}")
            metrics = st.columns(3)
            metrics[0].metric("Temperatura media", f"{latest[TEMPERATURE_AVG]:.1f} °C")
            metrics[1].metric("Temperatura máxima", f"{latest[TEMPERATURE_MAX]:.1f} °C")
            metrics[2].metric("Precipitación", f"{latest[PRECIPITATION_AVG]:.1f} mm")


def make_evolution_chart(df_total: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    fill_colors = {"Madrid": "rgba(214, 39, 40, 0.16)", "Londres": "rgba(31, 119, 180, 0.16)"}

    for city, color in CITY_COLORS.items():
        city_data = df_total.loc[df_total["city"] == city].sort_values(["year", "month"])
        dates = pd.to_datetime(
            {"year": city_data["year"], "month": city_data["month"], "day": 1}
        )
        figure.add_trace(
            go.Scatter(
                x=dates,
                y=city_data[TEMPERATURE_MIN],
                mode="lines",
                line={"width": 0},
                hoverinfo="skip",
                showlegend=False,
                legendgroup=city,
            )
        )
        figure.add_trace(
            go.Scatter(
                x=dates,
                y=city_data[TEMPERATURE_MAX],
                mode="lines",
                line={"width": 0},
                fill="tonexty",
                fillcolor=fill_colors[city],
                hovertemplate=f"{city} máxima: %{{y:.1f}} °C<extra></extra>",
                showlegend=False,
                legendgroup=city,
            )
        )
        figure.add_trace(
            go.Scatter(
                x=dates,
                y=city_data[TEMPERATURE_AVG],
                mode="lines",
                name=f"{city} media",
                line={"color": color, "width": 2},
                hovertemplate=f"{city} media: %{{y:.1f}} °C<extra></extra>",
                legendgroup=city,
            )
        )

    figure.update_layout(
        title="Evolución de temperaturas: mínima, media y máxima",
        xaxis_title="Fecha",
        yaxis_title="Temperatura (°C)",
        hovermode="x unified",
        legend_title="Ciudad",
        margin={"t": 60, "b": 30},
    )
    return figure


def show_evolution_interpretation(df_total: pd.DataFrame) -> None:
    average_temperature = df_total.groupby("city")[TEMPERATURE_AVG].mean()
    average_range = df_total.groupby("city")["thermal_range"].mean()
    warmest_city = average_temperature.idxmax()
    widest_range_city = average_range.idxmax()

    st.markdown(
        f"**Interpretación:** En el periodo mostrado, {warmest_city} registra la "
        f"temperatura media más alta ({average_temperature[warmest_city]:.1f} °C). "
        f"La mayor diferencia media entre máximas y mínimas se observa en "
        f"{widest_range_city} ({average_range[widest_range_city]:.1f} °C)."
    )


def make_radar_chart(monthly_climate: pd.DataFrame) -> go.Figure:
    month_names = [MONTH_LABELS[month] for month in MONTHS]
    theta = month_names + [month_names[0]]
    figure = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "polar"}, {"type": "polar"}]],
        subplot_titles=("Temperatura media (°C)", "Precipitación media (mm)"),
    )

    for city, color in CITY_COLORS.items():
        city_months = (
            monthly_climate.loc[monthly_climate["city"] == city]
            .set_index("month")
            .reindex(MONTHS)
        )
        for column, metric in (
            (1, TEMPERATURE_AVG),
            (2, PRECIPITATION_AVG),
        ):
            values = city_months[metric].tolist()
            figure.add_trace(
                go.Scatterpolar(
                    r=values + [values[0]],
                    theta=theta,
                    mode="lines+markers",
                    name=city,
                    legendgroup=city,
                    showlegend=column == 1,
                    line={"color": color, "width": 2},
                    fill="toself",
                    fillcolor=(
                        "rgba(214, 39, 40, 0.08)"
                        if city == "Madrid"
                        else "rgba(31, 119, 180, 0.08)"
                    ),
                    hovertemplate=f"{city}: %{{r:.1f}}<extra></extra>",
                    connectgaps=False,
                ),
                row=1,
                col=column,
            )

    figure.update_layout(
        title="Perfil climático mensual (promedio histórico)",
        legend_title="Ciudad",
        margin={"t": 90, "b": 25},
        polar={"radialaxis": {"showline": True, "ticksuffix": " °C"}},
        polar2={"radialaxis": {"showline": True, "ticksuffix": " mm"}},
    )
    return figure


def show_radar_interpretation(monthly_climate: pd.DataFrame) -> None:
    profiles = {
        city: (
            monthly_climate.loc[monthly_climate["city"] == city]
            .set_index("month")
            .reindex(MONTHS)
        )
        for city in CITY_COLORS
    }
    warmest = {
        city: int(profile[TEMPERATURE_AVG].idxmax())
        for city, profile in profiles.items()
    }
    wettest = {
        city: int(profile[PRECIPITATION_AVG].idxmax())
        for city, profile in profiles.items()
    }
    st.markdown(
        "**Interpretación:** La temperatura media alcanza su máximo en "
        f"{MONTH_LABELS[warmest['Madrid']]} en Madrid y en "
        f"{MONTH_LABELS[warmest['Londres']]} en Londres. La precipitación media "
        f"mensual es más alta en {MONTH_LABELS[wettest['Madrid']]} para Madrid y "
        f"en {MONTH_LABELS[wettest['Londres']]} para Londres. Cada panel usa su "
        "propia escala radial porque temperatura y precipitación tienen unidades distintas."
    )


def main() -> None:
    st.set_page_config(page_title="Clima: Madrid y Londres", layout="wide")
    st.title("Comparativa climática: Madrid y Londres")
    st.caption("Temperaturas en °C y precipitación en mm.")

    try:
        with st.spinner("Cargando datos climáticos..."):
            df_total = get_data()
    except requests.exceptions.RequestException as error:
        st.error(f"No se pudieron cargar los datos de la API: {error}")
        st.stop()

    show_instant_summary(df_total)

    st.subheader("Evolución de temperaturas")
    st.plotly_chart(make_evolution_chart(df_total), use_container_width=True)
    show_evolution_interpretation(df_total)

    st.subheader("Perfil climático mensual")
    monthly_climate = (
        df_total.groupby(["city", "month"], as_index=False)[
            [TEMPERATURE_AVG, PRECIPITATION_AVG]
        ]
        .mean()
    )
    st.plotly_chart(make_radar_chart(monthly_climate), use_container_width=True)
    show_radar_interpretation(monthly_climate)


if __name__ == "__main__":
    main()
