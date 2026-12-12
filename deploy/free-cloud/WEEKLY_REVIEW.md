# Revisión semanal de pilotos

Texto para una tarea de Codex, por ejemplo los lunes a las 10:00, Europe/Madrid.
La ejecución local necesita el Mac y la aplicación encendidos. Este documento no
activa una tarea ni añade una API de IA de pago a GitHub Actions.

## Prompt

Revisa PITQuant usando el último checkpoint publicado y verificado de
jpaneq/pitquant-backups, no la base local antigua. Verifica los hashes antes de leer
los informes. Evalúa acciones y BTC por separado y compara con la revisión anterior.
Cuenta predicciones nuevas, pendientes y maduras, aciertos/fallos, benchmarks,
retornos y riesgos disponibles. Separa predicciones de operaciones y resultados
brutos de netos; no inventes costes, métricas o conclusiones si faltan datos.
Revisa disponibilidad, errores de proveedores, ejecución del horario y consumo.

Identifica una causa respaldada por evidencia para cada problema. Cuando encuentres
un bug reproducible de código, prepara una corrección con una prueba de regresión
en una rama codex/ independiente y presenta el diff y la validación. No publiques
información privada ni credenciales en el repositorio público. Conserva informes
privados y no sobrescribas predicciones, snapshots, modelos ni checkpoints.

Para cambios científicos, redacta una propuesta separada con hipótesis, variable
que cambia, evaluación cronológica y criterios de aceptación previamente definidos.
No reentrenes, ajustes hiperparámetros, cambies gates, accedas a holdout/OOT,
promuevas modelos, abras operaciones ni despliegues automáticamente. No atribuyas
mejora a una muestra insuficiente ni conviertas una corrección técnica en progreso
científico. Entrega hallazgos, evidencia, correcciones preparadas y limitaciones.
