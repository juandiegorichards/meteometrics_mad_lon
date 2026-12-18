import pandas as pd
import requests


URL_MADRID = "https://meteometrics.rlopez.org/clean-historical-data/MAD"
URL_LONDON = "https://meteometrics.rlopez.org/clean-historical-data/LON"


def load_data() -> pd.DataFrame:
    """Descarga, combina y enriquece los datos climáticos de ambas ciudades."""
    response_madrid = requests.get(URL_MADRID, timeout=30)
    response_madrid.raise_for_status()
    df_madrid = pd.json_normalize(response_madrid.json())
    df_madrid["city"] = "Madrid"

    response_london = requests.get(URL_LONDON, timeout=30)
    response_london.raise_for_status()
    df_london = pd.json_normalize(response_london.json())
    df_london["city"] = "Londres"

    df_total = pd.concat([df_madrid, df_london], ignore_index=True)

    # Convierte solo las filas en Fahrenheit: (°F - 32) × 5/9 = °C.
    fahrenheit_mask = df_total["metrics.temperature.unit"].eq("F")
    temperature_columns = [
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
    ]
    df_total[temperature_columns] = df_total[temperature_columns].astype(float)
    df_total.loc[fahrenheit_mask, temperature_columns] = (
        df_total.loc[fahrenheit_mask, temperature_columns] - 32
    ) * 5 / 9
    df_total.loc[fahrenheit_mask, "metrics.temperature.unit"] = "C"

    # Convierte pulgadas a milímetros multiplicando por 25,4.
    inches_mask = df_total["metrics.precipitation.unit"].eq("inches")
    df_total["metrics.precipitation.avg"] = df_total[
        "metrics.precipitation.avg"
    ].astype(float)
    df_total.loc[inches_mask, "metrics.precipitation.avg"] *= 25.4
    df_total.loc[inches_mask, "metrics.precipitation.unit"] = "mm"

    # Calcula el rango diario/mensual entre temperaturas máxima y mínima.
    df_total["thermal_range"] = (
        df_total["metrics.temperature.max"] - df_total["metrics.temperature.min"]
    )

    # Ordena por mes para que la suma acumulada siga la secuencia temporal de cada año.
    ordered_by_month = df_total.sort_values(["city", "year", "month"])
    df_total["cumulative_rain_year"] = (
        ordered_by_month.groupby(["city", "year"])["metrics.precipitation.avg"]
        .cumsum()
        .reindex(df_total.index)
    )

    # Divide la máxima por la lluvia media del mismo registro mensual.
    df_total["kpi.heat_stress_index"] = (
        df_total["metrics.temperature.max"] / df_total["metrics.precipitation.avg"]
    )

    # Estandariza la temperatura media usando la media y desviación de cada ciudad.
    city_temperature = df_total.groupby("city")["metrics.temperature.avg"]
    df_total["kpi.temp_zscore"] = (
        df_total["metrics.temperature.avg"] - city_temperature.transform("mean")
    ) / city_temperature.transform("std")

    return df_total


def main() -> None:
    try:
        print(load_data())
    except requests.exceptions.RequestException as error:
        print(f"Error en la petición: {error}")


if __name__ == "__main__":
    main()
