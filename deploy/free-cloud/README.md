# Pilotos sin servidor permanente

Pilotos remotos y actualización del panel: verificados en GitHub Actions (run
49002141185). Panel protegido: https://pitquant-pilots.vercel.app. El JSON servido
coincide exactamente con el checkpoint remoto restaurado y verificado. Credencial
de Vercel limitada al proyecto pitquant-pilots y guardada en GitHub Secrets.

HORARIO EN PAUSA: falta verificar un presupuesto de Actions de $0 con bloqueo de
sobrecostes para pitquant-backups. La interfaz de facturación exige terminar el 2FA
de la cuenta GitHub. No se presupone que los límites de tiempo del workflow sustituyan
el bloqueo de facturación de la cuenta. Tras completar el 2FA y verificar el bloqueo,
reactivar con `gh workflow enable pilots.yml --repo jpaneq/pitquant-backups`.

Backup completo `full-project-2026-12-12`: 73.806 archivos, 114.264.281.773 bytes
originales, 13 partes. Restauración streaming independiente y SHA-256 de cada archivo
verificados en Actions run 48980582142. Recibo en la release privada. Nada original
se ha borrado. El escritor local `com.pitquant.daily-routine` está desactivado; antes
de reactivarlo se debe parar el remoto y restaurar el checkpoint más reciente.

La tarea privada `jpaneq/pitquant-backups/.github/workflows/pilots.yml` restaura un
checkpoint operativo verificado, descarga precios públicos, genera predicciones reales
con los dos modelos V1 ya congelados y revisa predicciones y posiciones existentes.
No ejecuta fit, candidatos, auto órdenes, ni reconstrucción de snapshots forward pasados.
Las tablas de outcomes reservados y datasets científicos no se incluyen en el runtime.

El origen local permanece intacto. `free_cloud_state.py seed` abre SQLite read-only y
copia una allowlist de tablas a un fichero NUEVO, con esquema/índices/triggers originales.
Precios desde 2025 cubren el contexto reciente y las operaciones de noviembre; el
histórico original sigue en el backup completo. El checkpoint operativo NO sustituye
ese backup: las referencias a antiguos documentos siguen apuntando al archivo completo.
Cada publicación nueva queda en draft hasta volver a descargarla y verificar todos
sus miembros con SHA-256; no se sustituye el último checkpoint bueno si falla.

Horario: 00:17 y 22:17 UTC diarios. GitHub puede retrasar/omitir schedules. Un hueco de
ejecución se conserva; obtener una barra antigua ahora no crea una predicción pasada.
Una sola tarea escribe el estado. Timeout 20 min y máximo 70 ejecuciones/mes (1400
runner-min como máximo para estas tareas; las demás tareas privadas comparten cuota).
No habilitar gasto por encima de la cuota incluida. No utiliza APIs de IA de pago.

Vercel Hobby sirve solamente un panel de lectura con autenticación Basic sobre HTTPS.
El snapshot no se publica como fichero estático; solo sale tras autenticar al usuario.
Si falta el hash de contraseña, falla cerrado. Datos financieros/modelos/DB no entran
en el repositorio público. La clave Vercel se guarda como secret, nunca en Git ni logs.
Acceso: usuario `jairo`, contraseña local fuera de Git en `data/.env.cloud-access`.
El dominio propuesto es `pilotos.proyexia.es`; su DNS está en Cloudflare, no Hostinger.
Business Web Hosting existente: 50 GB, 3 GB RAM; no se contratan mejoras ni VPS.

Los despliegues Git automáticos se desactivan en `vercel.json`; solo se publica el
snapshot después de persistir y verificar el checkpoint privado. No se desconecta
la integración ni se toca el proyecto app-test. Un proyecto vacío `pitquant`, creado
durante la preparación, no tiene despliegues ni datos; el activo es pitquant-pilots.
Ambos tienen el Ignore Command `exit 0`; los despliegues CLI de Actions se han
verificado y sí funcionan. El proyecto vacío no publica nada desde Git.

Antes de apagar el escritor local: primer ciclo remoto completo, checkpoint descargado
y verificado, modelos y predicciones previas idénticos y panel protegido accesible.
Antes de borrar datos locales: backup completo actualizado con restauración streaming
verificada, inventario completo de worktrees, copia independiente y recibo de corte.
No ejecutar el antiguo plan de limpieza de noviembre para los datos de diciembre.

Codex móvil controla este chat a través del Mac despierto y conectado. La ejecución
programada de GitHub sí es independiente del Mac; este despliegue no promete agentes
generativos permanentes ni entrenamiento continuo incluido en las suscripciones.
