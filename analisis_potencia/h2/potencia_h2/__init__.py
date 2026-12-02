"""Análisis de potencia por simulación Monte Carlo para H2 (interacción grupo × dificultad).

Este paquete es independiente del análisis de los datos reales (``ikea_analisis``):
no lee ningún CSV de participantes. Solo reutiliza la función ``modelo_mixto`` del
análisis real para validar que la prueba simulada es la misma que se aplicará.

Módulos:
    escenarios  — parámetros de simulación y su justificación.
    simulacion  — genera datos sintéticos con la estructura del experimento.
    pruebas     — contrastes de H2 (razón de verosimilitudes del modelo mixto,
                  F exacta y contraste de tendencia) vectorizados.
    validacion  — compara la prueba rápida con ``ikea_analisis.estadistica.modelo_mixto``.
    graficos    — figuras para el informe y la presentación.
"""
