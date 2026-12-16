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

-- =============================================================================
-- 4. Почасовые агрегаты по станциям (Materialized View + AggregatingMergeTree)
-- Примечание: temp_min и temp_max хранятся раздельными агрегатами;
-- амплитуда вычисляется на этапе чтения во VIEW.
-- =============================================================================

CREATE TABLE IF NOT EXISTS weather.readings_hourly_agg (
    station_id UInt32,
    hour DateTime('UTC'),
    temp_avg AggregateFunction(avg, Float64),
    feels_like_avg AggregateFunction(avg, Float64),
    temp_min SimpleAggregateFunction(min, Float64),
    temp_max SimpleAggregateFunction(max, Float64),
    wind_max SimpleAggregateFunction(max, Float64),
    wind_gust_max SimpleAggregateFunction(max, Float64),
    anomalies_count SimpleAggregateFunction(sum, UInt64),
    readings_count SimpleAggregateFunction(sum, UInt64)
) ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(hour)
ORDER BY (station_id, hour);

CREATE MATERIALIZED VIEW IF NOT EXISTS weather.readings_hourly_mv
TO weather.readings_hourly_agg AS
SELECT
    station_id,
    toStartOfHour(timestamp) AS hour,
    avgState(temperature_c) AS temp_avg,
    avgState(feels_like_c) AS feels_like_avg,
    min(temperature_c) AS temp_min,
    max(temperature_c) AS temp_max,
    max(wind_speed_ms) AS wind_max,
    max(wind_gust_ms) AS wind_gust_max,
    sum(toUInt64(is_anomaly)) AS anomalies_count,
    count() AS readings_count
FROM weather.fact_weather_readings
GROUP BY station_id, hour;

CREATE VIEW IF NOT EXISTS weather.v_hourly_weather AS
SELECT
    station_id,
    hour,
    avgMerge(temp_avg) AS avg_temperature,
    avgMerge(feels_like_avg) AS avg_feels_like,
    min(temp_min) AS min_temperature,
    max(temp_max) AS max_temperature,
    max(temp_max) - min(temp_min) AS temp_amplitude,
    max(wind_max) AS max_wind_speed,
    max(wind_gust_max) AS max_wind_gust,
    sum(anomalies_count) AS total_anomalies,
    sum(readings_count) AS total_readings
FROM weather.readings_hourly_agg
GROUP BY station_id, hour;

-- =============================================================================
-- 5. Десятиминутная витрина штормовой безопасности мостов и акваторий
-- =============================================================================

CREATE TABLE IF NOT EXISTS weather.bridge_safety_10min_agg (
    station_id UInt32,
    ten_minutes DateTime('UTC'),
    wind_gust_max SimpleAggregateFunction(max, Float64),
    pressure_min SimpleAggregateFunction(min, Float64),
    anomalies_count SimpleAggregateFunction(sum, UInt64),
    readings_count SimpleAggregateFunction(sum, UInt64)
) ENGINE = AggregatingMergeTree
PARTITION BY toYYYYMM(ten_minutes)
ORDER BY (station_id, ten_minutes);

CREATE MATERIALIZED VIEW IF NOT EXISTS weather.bridge_safety_10min_mv
TO weather.bridge_safety_10min_agg AS
SELECT
    station_id,
    toStartOfInterval(timestamp, INTERVAL 10 MINUTE) AS ten_minutes,
    max(wind_gust_ms) AS wind_gust_max,
    min(pressure_hpa) AS pressure_min,
    sum(toUInt64(is_anomaly)) AS anomalies_count,
    count() AS readings_count
FROM weather.fact_weather_readings
GROUP BY station_id, ten_minutes;

CREATE VIEW IF NOT EXISTS weather.v_bridge_safety_10min AS
SELECT
    station_id,
    ten_minutes,
    max(wind_gust_max) AS max_wind_gust,
    min(pressure_min) AS min_pressure_hpa,
    sum(anomalies_count) AS total_anomalies,
    sum(readings_count) AS total_readings
FROM weather.bridge_safety_10min_agg
GROUP BY station_id, ten_minutes;
