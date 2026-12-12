# PITQuant en OCI Always Free

Estado: preparación; no confundir ficheros preparados con servidor ya desplegado.
Cuenta Free Tier en eu-madrid-1. Configuración propuesta: VM.Standard.A1.Flex,
2 OCPU / 12 GB, Ubuntu 24.04 Minimal aarch64, 200 GB de arranque a 10 VPU.
Cuota de almacenamiento comprobada en consola: 200 GB, uso 0, disponible 200.
El estimador muestra 7,90 EUR/mes como tarifa bruta de disco: validar siempre la
cuota Always Free y no actualizar la cuenta a pago. No usar créditos temporales
como sustituto del servicio Always Free. No activar recursos fuera de cuota.

La creación de la instancia aún requiere confirmar la instalación de su clave
SSH de mantenimiento. Si la región no tiene capacidad, no sustituirla por una
máquina de pago. La IP pública no quedó asignada en el formulario de red nueva:
hay que asignarla y comprobar ruta al gateway después de crear la red/instancia.
Las reglas de entrada deben limitarse a SSH de mantenimiento y HTTPS/HTTP para
Caddy. No publicar el puerto 8000, SQLite ni los archivos de datos.

## Despliegue, solo en el servidor

Clonar la rama codex/oracle-free-deploy en /opt/pitquant. Ejecutar como root
`bash deploy/oracle/bootstrap.sh`. Instala Docker oficial y cortafuegos;
no arranca la app ni crea pronósticos.

Detener los escritores locales y la tarea launchd ANTES de transferir. Inventariar
procesos y conservar el estado del planificador para poder revertir. No borrar
archivos locales en esta fase. Transferir sin copia intermedia local:

```sh
set -o pipefail
python3 scripts/cloud_transfer.py stream --root data | \
  ssh -i ~/.ssh/pitquant_oracle_ed25519 ubuntu@IP \
  'sudo tar -xzf - -C /srv/pitquant'
```

Usar destino nuevo/vacío y aplicar `umask 077` al conectar. Si el origen cambia,
el proceso falla y el manifiesto final no se publica; no activar esa transferencia.
Se excluyen únicamente temporales duplicados de subidas y cachés. Las bases
antiguas, investigaciones, originales y hashes se mantienen. El archivo separado
del antiguo worktree BTC requiere una transferencia e inventario adicionales;
no se debe considerar migrado por trasladar solo el data principal.

En el servidor ejecutar `python3 scripts/cloud_transfer.py verify --root /srv/pitquant`.
Verificar también `PRAGMA integrity_check` y los recuentos de decisiones, posiciones,
modelos y pronósticos contra el origen antes de arrancar la app. Aplicar propiedad
1000:1000 a /srv/pitquant/data, porque el contenedor se ejecuta sin root con ese UID.

Configurar un hostname HTTPS gratuito que resuelva la IP pública, o un dominio
ya disponible. Ejecutar como root `python3 deploy/oracle/configure_access.py HOST`.
La contraseña queda en /etc/pitquant/web-access.txt, permisos 600. No se imprime,
no se guarda en Git ni se transmite a servicios de IA. La web completa exige
autenticación; comprobar respuesta 401 sin credenciales y 200 autenticado.

Ejecutar como root `bash deploy/oracle/activate.sh`. La compilación de frontend,
dependencias Python y almacenamiento ocurren en el servidor. La base SQLite se
conserva, sin conversión inicial a PostgreSQL y sin reconstruir el universo.

## Seguimiento y reversión

El timer systemd corre a 00:05 y 21:20 UTC con recuperación tras reinicio y
exclusión mutua mediante flock. Descarga datos públicos de acciones y BTC,
registra solo pronósticos emitidos AHORA, revisa los ya guardados y actualiza
las posiciones antiguas. No reconstruye pronósticos de días ausentes, no llama
fit, no abre operaciones ni promociona modelos. Sus resultados y fallos quedan
en data/reports/cloud-cycle-latest.json y journalctl -u pitquant-cycle.

Antes de limpiar el Mac, verificar ejecución manual, siguiente disparo del timer,
reinicio del servidor, autenticación, restauración de una copia independiente y
una prueba de funcionamiento con el Mac desconectado. Tener una copia anterior
de noviembre no prueba que los datos actuales estén respaldados. No reutilizar
el comando de limpieza de noviembre para retirar datos modificados en diciembre.

Las revisiones generativas y el candidato mensual se habilitan después de
comprobar la primera evaluación de los pilotos. Codex/Claude Code usarán login
de suscripción admitido, no claves API facturables; sus límites/reautenticaciones
siguen aplicándose. No se afirma que estos agentes estén instalados o activos
hasta comprobarlo en el servidor. V1 queda fija y los cambios metodológicos se
comparan mediante versiones y pruebas futuras, no tras cada pérdida.
