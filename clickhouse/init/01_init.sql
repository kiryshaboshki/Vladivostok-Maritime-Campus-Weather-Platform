-- =============================================================================
-- Vladivostok Maritime & Campus Weather Platform
-- ClickHouse Star Schema & Materialized Views Initialization
-- =============================================================================

CREATE DATABASE IF NOT EXISTS weather;

-- 1. Справочник метеостанций (размерность)
CREATE TABLE IF NOT EXISTS weather.dim_stations (
    station_id UInt32,
    name String,
    city String,
    latitude Float64,
    longitude Float64,
    altitude_m Float64
) ENGINE = MergeTree
ORDER BY station_id;

-- 2. Справочник погодных условий (размерность)
-- Примечание: storm_warning_level вынесен в факты как производная телеметрии
CREATE TABLE IF NOT EXISTS weather.dim_weather_conditions (
    weather_type_id UInt8,
    weather_type LowCardinality(String),
    description String
) ENGINE = MergeTree
ORDER BY weather_type_id;

INSERT INTO weather.dim_weather_conditions (weather_type_id, weather_type, description)
SELECT * FROM (
    SELECT 1 AS weather_type_id, 'clear' AS weather_type, 'Ясно, без осадков' AS description
    UNION ALL SELECT 2, 'cloudy', 'Облачно'
    UNION ALL SELECT 3, 'fog', 'Морской туман / низкая видимость'
    UNION ALL SELECT 4, 'rain', 'Дождь'
    UNION ALL SELECT 5, 'snow', 'Снег'
    UNION ALL SELECT 6, 'storm', 'Шторм / ураганный ветер'
) AS seed
WHERE NOT EXISTS (SELECT 1 FROM weather.dim_weather_conditions LIMIT 1);

-- 3. Таблица фактов метеорологических замеров
-- Зерно: одно моментальное измерение на станции в конкретный момент времени (station_id, timestamp)
CREATE TABLE IF NOT EXISTS weather.fact_weather_readings (
    station_id UInt32,
    weather_type_id UInt8,
    timestamp DateTime64(3, 'UTC'),
    temperature_c Float64,
    humidity_pct Float64,
    pressure_hpa Float64,
    wind_speed_ms Float64,
    wind_gust_ms Float64,
    wind_direction_deg Float64,
    feels_like_c Float64,
    storm_warning_level LowCardinality(String),
    is_anomaly UInt8
) ENGINE = MergeTree
PARTITION BY toYYYYMM(timestamp)
ORDER BY (station_id, timestamp);
