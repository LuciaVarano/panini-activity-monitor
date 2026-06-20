# Panini Activity Monitor

Monitor de publicaciones de vendedores de Mercado Libre Argentina. Revisa cada 5 a 15 segundos, detecta publicaciones nuevas y envia a Telegram el enlace directo de compra. Para PANINI utiliza la pagina publica de su tienda, ya que la API puede restringir aplicaciones personales no certificadas.

Esta segunda version monitorea la actividad completa del vendedor PANINI. Detecta publicaciones nuevas, reactivaciones, publicaciones retiradas o pausadas y cambios de precio. Una desaparicion debe repetirse en dos consultas antes de notificarse.

## Requisitos

- Python 3.10 o superior.
- Token de un bot creado con `@BotFather`.
- ID del chat o grupo de Telegram.
- `seller_id` de PANINI, ya configurado como `179589170`.

## Instalacion en VS Code (Windows)

Abrir la carpeta `panini-monitor` en VS Code y ejecutar en la terminal:

```powershell
py -m venv .venv
.venv\Scripts\activate
copy .env.example .env
```

Editar `.env` con los valores reales. Luego ejecutar:

```powershell
python run.py
```

La primera consulta registra las publicaciones existentes sin notificarlas. Las publicaciones detectadas posteriormente generan una alerta una sola vez.

Para comprobar Telegram sin esperar una publicacion nueva:

```powershell
py test_alert.py
```

## Despliegue en Railway

1. Crear un repositorio privado en GitHub y subir el proyecto sin el archivo `.env`.
2. En Railway, crear un proyecto con **Deploy from GitHub repo** y seleccionar el repositorio.
3. En **Variables**, cargar las mismas variables del `.env`.
4. Definir `ACTIVITY_STATE_FILE=/app/data/seller_activity.json`.
5. Agregar un volumen y montarlo en `/app/data` para conservar el estado.
6. Verificar en **Deployments > Logs** que se haya creado la linea base.

Railway detecta el `Dockerfile` y ejecuta `python run.py`. No es necesario configurar un dominio ni un puerto porque el monitor es un proceso de fondo.

## Obtener datos de Telegram

1. Crear el bot con `@BotFather` usando `/newbot` y guardar el token.
2. Agregar el bot al grupo de alertas y enviar un mensaje cualquiera.
3. Visitar `https://api.telegram.org/bot<TOKEN>/getUpdates`.
4. Copiar el valor de `message.chat.id` en `TELEGRAM_CHAT_ID`.

Para un chat privado, primero hay que abrir el bot y pulsar **Iniciar**.

## Configuracion de PANINI

```env
MELI_STORE_URLS=https://listado.mercadolibre.com.ar/_CustId_179589170
ACTIVITY_SELLER_ID=179589170
ACTIVITY_STATE_FILE=data/seller_activity.json
ACTIVITY_MISSING_CONFIRMATIONS=2
```

No se deben intentar sortear CAPTCHAs ni protecciones del sitio. Ante respuestas `429` o errores temporales, el monitor aplica reintentos y debe conservar un intervalo moderado.

## Pruebas

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s tests -v
```

## Notas operativas

- El estado se escribe atomicamente en `data/seller_activity.json`.
- Los errores HTTP temporales se reintentan automaticamente.
- Las desapariciones se confirman dos veces para reducir falsos positivos.
- No puede detectar ventas ni la cantidad exacta de stock, datos que la pagina publica no expone de forma confiable.
