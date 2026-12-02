# proyecto-ikea

## Cómo hacer una sesión de prueba

1. Abre el panel de investigadores agregando `#investigadores` al final de la URL (PIN: taller2026) y pulsa «Demo construcción» o «Demo observación». Sigue el flujo hasta el final; las demos quedan marcadas con `es_demo=1` y no contaminan los datos reales. Con «← Volver al panel» regresas en cualquier momento.
2. Para sesiones reales, entrega al participante solo un **número de participante**: del **1 al 30** queda en construcción y del **31 al 60** en observación. El grupo sale del número (el participante no ve ningún grupo ni letra). El campo solo acepta números, avisa si el número es menor que 1 o mayor que 60, y rechaza un número ya usado en ese computador.
3. En el panel, la tarjeta «Números de participante» muestra el próximo número libre de cada grupo y los ya usados **en ese computador**. Si trabajan en varios computadores, repártanse los números de antemano (por ejemplo, PC A: 1–15 y 31–45; PC B: 16–30 y 46–60).
4. Desde el panel también puedes ver los 6 diseños, revisar registros, exportar CSV, vincular un archivo CSV local, borrar datos demo o todos los registros y reiniciar la sesión en curso. El PIN está dentro del código, así que es una barrera visual y no seguridad real. Cámbialo en la constante PIN.

## Análisis de datos

| Carpeta | Qué contiene |
|---|---|
| [`datos/`](datos/) | Datos del experimento: `Constructores.csv` y `Observadores.csv` |
| [`analisis_efecto_ikea/`](analisis_efecto_ikea/README.md) | Análisis de los datos experimentales: validación con informe de auditoría, H1, H2 y variabilidad individual. El protocolo definitivo, con las reglas de decisión, está en `analisis_efecto_ikea/PROTOCOLO_ANALISIS.md`. Los resultados están en `analisis_efecto_ikea/resultados/` |
| [`analisis_potencia/`](analisis_potencia/README.md) | Análisis de potencia y sensibilidad de H1 y H2, separado del análisis de datos y sin datos reales |

```bash
cd analisis_efecto_ikea
python -m pip install -r requirements.txt
python analizar.py --input ../datos --output resultados --solo-auditoria   # primero: revisar la validación de los datos
python analizar.py --input ../datos --output resultados                    # después: análisis completo
```
