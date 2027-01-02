<p align="center">
  <img src="docs/assets/brand/banner.svg" alt="OpsHub · Observatorio Unificado de Servidores" width="100%">
</p>

<h1 align="center">OpsHub · Observatorio Unificado de Servidores</h1>

<p align="center"><b>Reúne en una sola página web los servidores dispersos por distintos centros de datos.</b><br>
Un host de entrada gestiona todos los nodos por SSH: métricas en vivo, alertas, terminal web, contenedores, tareas programadas y páginas de estado públicas, todo en un mismo panel.</p>

<p align="center">
  <a href="README.en.md">English</a> · <a href="README.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <b>Español</b>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-v1.31.0-142a36?style=flat-square" alt="Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-d99a24?style=flat-square" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-12a98c?style=flat-square" alt="Python"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-single%20process-12a98c?style=flat-square" alt="FastAPI"></a>
  <a href="https://threejs.org/"><img src="https://img.shields.io/badge/three.js-r160%20%2B%20Bloom-d99a24?style=flat-square" alt="three.js"></a>
  <a href="android/"><img src="https://img.shields.io/badge/Android-WebView%20shell-142a36?style=flat-square" alt="Android"></a>
</p>

<p align="center"><b>Listo en tres minutos</b>: <code>git clone</code> → instalar dependencias → editar un archivo YAML → abrir el navegador. No hace falta instalar ningún agente en los servidores gestionados.</p>

> **Sobre los datos de demostración**: la animación y las capturas son demos creadas con datos sintéticos anonimizados (`Nube Demo`, `203.0.113.x`, `*.example.com`). No representan ningún servidor real y el repositorio no contiene inventarios, IPs, dominios ni claves reales.

## Descúbrelo en 30 segundos

<p align="center">
  <img src="docs/assets/brand/demo.gif" alt="Demo de OpsHub: resumen → servicios → catálogo → detalle de nodo → contenedores → sondas de red" width="94%">
</p>
<p align="center"><sub><b>Recorrido rápido</b> · Resumen 3D → Estado de servicios → Catálogo → Detalle de nodo → Contenedores Docker → Calidad de red</sub></p>

## Por qué OpsHub

- **Todo en una sola vista**: CPU / memoria / disco / carga / swap / tráfico de red / E/S de disco / temperatura / SMART / ZFS / certificados TLS / actualizaciones y reinicio pendientes. Muestreo cada 20 segundos, gráficas de 1 h a 180 días y un observatorio 3D basado en datos reales.
- **No solo observar: también actuar**: terminal web en el navegador, inicio/parada/reinicio de unidades systemd en lista blanca, contenedores Docker y stacks Compose (iniciar/parar/reiniciar, acciones por lotes, inspect, exec, logs), explorador de archivos de solo lectura, diagnóstico del host y logs de journald. Todas las escrituras quedan auditadas.
- **Alertas, guardia y páginas de estado públicas**: comprobaciones HTTP avanzadas, sondas TCP / Ping / DNS / TLS / protocolos de base de datos / heartbeats push, sondas de red desde varios orígenes, barras de 48 latidos con disponibilidad de 24 h / 7 d / 90 d; ciclo de vida de incidentes con MTTR, ventanas de mantenimiento, horas silenciosas, más de 20 canales de notificación y varias páginas de estado públicas con historial de incidentes.
- **Seguridad lista para producción**: RBAC multiusuario (administrador / operador / solo lectura), API tokens, 2FA TOTP, bóveda de credenciales cifrada con Fernet, CSRF y CSP, límite de intentos de inicio de sesión; contraseñas solo como hashes Argon2id y acceso a los nodos únicamente por clave SSH.
- **Ligero y sin compilación**: FastAPI en un solo proceso + SQLite en un único archivo; SPA en JavaScript nativo con three.js / ECharts / xterm.js empaquetados localmente, sin CDN externo ni cadena de build Node; incluye PWA y una carcasa Android WebView sin dependencias.

## Capturas de pantalla

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="Resumen: observatorio 3D, estado de servicios y certificados" width="100%">
</p>
<p align="center"><sub><b>Resumen</b> · La matriz 3D refleja el estado real (arrastrar para rotar, rueda para zoom, doble clic para restablecer); a la derecha, salud de servicios y certificados</sub></p>

<table>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/server.png" alt="Detalle del servidor: núcleo 3D y métricas en vivo" width="100%">
  <p align="center"><sub><b>Detalle del servidor</b> · Núcleo 3D, métricas en vivo, gráficas, tarjeta de hardware y comandos rápidos</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/containers.png" alt="Contenedores Docker: stacks Compose, inspect y exec" width="100%">
  <p align="center"><sub><b>Contenedores Docker</b> · Agrupación por stacks Compose, acciones por lotes, inspect censurado, exec y descarga de logs</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/services.png" alt="Estado de servicios: latidos y disponibilidad de 7 días" width="100%">
  <p align="center"><sub><b>Estado de servicios</b> · Sondas HTTP / TCP / Ping / DNS / TLS / protocolos / push con 48 latidos y disponibilidad de 7 días</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/probes.png" alt="Calidad de red: matriz de sondas multi-origen" width="100%">
  <p align="center"><sub><b>Calidad de red</b> · Sondas TCP / Ping / HTTP multi-origen × multi-destino con latencia, pérdida, jitter y minigráficas</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/status.png" alt="Página de estado pública: mantenimiento, latidos y disponibilidad" width="100%">
  <p align="center"><sub><b>Página de estado pública</b> · <span class="mono">/status</span> sin inicio de sesión; servicios en lista blanca, mantenimiento, latidos y disponibilidad 24 h / 7 d / 90 d</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/mobile.png" alt="Resumen responsive en móvil" width="100%">
  <p align="center"><sub><b>Móvil</b> · Diseño responsive de 390 px; el 3D se sustituye automáticamente por un anillo SVG ligero</sub></p>
</td>
</tr>
</table>

En los README en [chino](README.md) e [inglés](README.en.md) encontrarás más capturas: catálogo, historial de incidentes, centro de tareas, equipo y tokens, inicio de sesión, etc.

## Funciones principales

| Módulo | Qué ofrece |
|---|---|
| Resumen | Estado en línea / salud / certificados, flota 3D, tarjetas de recursos, salud de servicios y eventos recientes |
| Servidores | Búsqueda y filtros por grupo / estado, métricas en vivo, minigráficas y curvas de 1 h a 180 días |
| Detalle del servidor | Resumen (swap / red / E/S de disco / temperatura y batería / actualizaciones / reinicio), CPU por núcleo, SMART / ZFS, unidades systemd, contenedores Docker y stacks Compose, archivos, diagnóstico, journald, terminal web, auditoría |
| Servicios y red | Comprobaciones HTTP avanzadas, sondas TCP / Ping / DNS / TLS / MySQL / PostgreSQL / Redis / MQTT / SMTP / FTP / SFTP / WebSocket / Docker / push y sondas de red multi-origen |
| Catálogo y estado | Enlaces de servicios agrupados y etiquetados; páginas públicas de solo lectura en `/status` con mantenimiento e historial público de incidentes |
| Alertas y tareas | Umbrales de recursos con duración, ciclo de incidentes y MTTR, horas silenciosas, notificaciones por Webhook / Feishu / WeCom / DingTalk / correo / Bark / Telegram y más; copias de seguridad, refresco, diagnóstico y comandos rápidos programados |
| Equipo y seguridad | Roles RBAC, API tokens, TOTP, bóveda cifrada, auditoría y gestión de sesiones activas |
| Extras | ACL por recurso, variables de despliegue, procedimientos multipaso, acciones por lotes entre hosts, DDNS, agente ligero, Widget SDK, `/metrics` de Prometheus, marcadores / grupos / búsqueda global, caja de herramientas |
| Clientes | PWA responsive; carcasa Android WebView (`android/`, sin Gradle: solo Android SDK y JDK) |

## Inicio rápido (local)

Requisitos: Python 3.11+ (se recomienda 3.12).

```bash
git clone https://github.com/badhope/opshub.git && cd opshub
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config/inventory.example.yml config/inventory.yml     # edítalo con tus servidores; ignorado por git
cd backend
OPSHUB_DATA=/tmp/opshub-dev \
OPSHUB_INVENTORY=../config/inventory.yml \
OPSHUB_ADMIN_PASSWORD='replace-with-a-strong-password' \
OPSHUB_INSECURE_COOKIE=1 \
../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 17800
```

Abre <http://127.0.0.1:17800> e inicia sesión como `admin` con la contraseña anterior. Comprobación previa opcional: `.venv/bin/python scripts/doctor.py --inventory config/inventory.yml`.
`OPSHUB_INSECURE_COOKIE=1` solo sirve para depurar por HTTP local; en producción usa HTTPS y elimina esa variable. Si no defines `OPSHUB_ADMIN_PASSWORD`, en el primer arranque se genera una contraseña inicial aleatoria en `$OPSHUB_DATA/initial-password.txt` (0600).

## Despliegue en un servidor Linux

Un único host de entrada puede gestionar todos los demás servidores; los gestionados no necesitan agente. Los pasos completos, la configuración de Nginx, las variables de entorno y los campos del inventario están en la **[Guía de despliegue y reutilización](docs/DEPLOY.md)**.

```bash
sudo useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
sudo git clone https://github.com/badhope/opshub.git /opt/opshub
sudo python3 -m venv /opt/opshub/venv && sudo /opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt
sudo cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
sudo chown opshub:opshub /opt/opshub/config/inventory.yml && sudo chmod 600 /opt/opshub/config/inventory.yml
sudo vim /opt/opshub/config/inventory.yml
# Crea /etc/opshub.env (0600) y configura Nginx + HTTPS (deploy/nginx-opshub.conf.example) y systemd (deploy/opshub.service)
sudo systemctl enable --now opshub && curl -fsS http://127.0.0.1:17800/api/health
```

## Configura tus servidores

Solo necesitas un archivo `config/inventory.yml` (ignorado por git; el colector lo recarga automáticamente al guardar, sin reiniciar):

```yaml
site:
  name: OpsHub
  public_url: https://ops.example.com

servers:
  - id: app-1
    name: Servidor de aplicaciones 01
    host: 203.0.113.20
    user: ubuntu
    key: /opt/opshub/.ssh/id_ed25519
    transport: ssh              # usa local para el propio host de entrada
    spec: 2C 4G / 60 GB
    units: [app.service, nginx.service]
    services:
      - id: app
        name: App
        unit: app.service
        health_url: https://app.example.com/api/health
      - id: ssh
        name: Puerto SSH
        type: tcp
        target_host: app-1.example.com
        port: 22
      - id: cron
        name: Latido de copia de seguridad
        type: push
        push_token: change_me_to_a_long_random_token
        grace_minutes: 5
```

Para todos los campos (`certificates`, `notifications`, `quick_commands`, ventanas de mantenimiento, tareas programadas, reglas de sondas, páginas de estado, etc.), consulta la [Guía de despliegue](docs/DEPLOY.md#清单字段说明).

## Seguridad y límites

- RBAC multiusuario: administrador (todo, incluida la bóveda y la gestión de cuentas), operador (ver todo y ejecutar refresco / inicio-parada / contenedores / tareas / pruebas de notificación) y solo lectura. Activa TOTP 2FA y conserva al menos un administrador activo.
- Los API tokens empiezan por `opshub_`; solo se guarda su resumen SHA-256 y el texto plano se muestra una vez al crearlo. Los permisos siguen el rol del creador, con caducidad opcional y revocación individual.
- Solo se exponen los servidores, servicios y unidades systemd en lista blanca declarados en el inventario; los comandos rápidos son cadenas de solo lectura configuradas explícitamente, nunca comandos arbitrarios desde el frontend.
- Las contraseñas de consola se guardan solo como hashes Argon2id; los servidores gestionados se acceden solo con claves SSH; la bóveda se cifra con Fernet en SQLite y las APIs de listado nunca devuelven usuarios ni contraseñas.
- Las cookies de sesión son `HttpOnly; Secure; SameSite=Lax`; las APIs de escritura exigen `X-CSRF-Token`; hay límite de intentos de inicio de sesión, validación de Origin en WebSocket y cabeceras de seguridad como CSP.
- El repositorio público solo contiene código, plantillas y capturas anonimizadas; `inventory.yml`, `.env`, claves SSH, `vault.key`, `data/`, el keystore de firma y el APK reales nunca se confirman; CI incluye un escaneo de privacidad.

Consulta [`SECURITY.md`](SECURITY.md) para reportar vulnerabilidades y conocer las bases de despliegue.

## Tecnologías

| Área | Elección |
|---|---|
| Framework web / validación | FastAPI + uvicorn + httpx; Pydantic v2 |
| SSH / terminal / resaltado | asyncssh + ptyprocess + xterm.js 5.3; Pygments |
| Gráficas / búsqueda difusa | ECharts 5.5.1; Fuse.js 7.1.0 |
| Observatorio 3D | three.js r160 + OrbitControls + Bloom (recursos locales, texturas PBR) |
| Seguridad / datos | Argon2id, cryptography.Fernet, pyotp + segno; SQLite WAL en un solo archivo |
| Móvil / Android | PWA responsive; carcasa Android WebView sin dependencias (`android/`) |

El frontend es una SPA en JavaScript nativo sin compilación, con todos los recursos de terceros empaquetados localmente y sin CDN externo. La recolección usa únicamente scripts POSIX de solo lectura por SSH; no se instala nada en los servidores gestionados.

## Documentación

- [Guía de despliegue y reutilización](docs/DEPLOY.md) (en chino)
- [Resumen de la API](docs/API.md) (en chino)
- [Registro de cambios](CHANGELOG.md)
- [Seguridad](SECURITY.md)

## Licencia

[MIT](LICENSE)
