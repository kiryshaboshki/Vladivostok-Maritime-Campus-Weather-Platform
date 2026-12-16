# JupyterLab для анализа данных платформы — публичный образ
FROM jupyter/scipy-notebook:latest

USER root
RUN pip install --no-cache-dir \
        "clickhouse-connect>=0.8.0" \
        "seaborn>=0.13.0"
USER jovyan
