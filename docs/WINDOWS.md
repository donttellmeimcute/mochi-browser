# Mochi para Windows 0.1.2

Navegador experimental para Windows x64 con interfaz rosa, núcleo en [Blood](https://github.com/anomalyco/blood/releases/tag/v0.0.28) y páginas en Microsoft Edge WebView2. Mochi usa Blood para la gestión de la sesión, la barra de direcciones, el análisis de URL, el filtrado de red, los paneles y un lector de texto. El [port de Chromium](PORTING.md) es parcial. WebView2 sigue ejecutando Blink, V8 y la pila de red.

![Inicio de Mochi con ilustración de un conejo y accesos a sitios](inicio.png)

[Ver resultados de Twitch, YouTube y arranque](resultados.html) · [Cómo se hicieron las pruebas](PRUEBAS.md)

## Abrir el navegador

1. Cierra la versión anterior. Extrae la carpeta `Mochi` completa del ZIP de Windows en una carpeta nueva. Conserva los archivos juntos. Las versiones usan la misma ubicación de preferencias.
2. Ejecuta `Mochi.exe`. Requiere Windows x64, .NET Framework 4.8 y [WebView2 Evergreen](https://developer.microsoft.com/microsoft-edge/webview2/). La pantalla de inicio es local. WebView2 se inicia al abrir un sitio.
3. Escribe una dirección o una búsqueda y pulsa Intro. Puedes elegir DuckDuckGo, Google o Brave Search en Ajustes. También puedes iniciar `Mochi.exe "https://www.twitch.tv/"`.

En 0.1.2, Mochi prepara el índice del filtro mientras Windows crea la ventana. El núcleo de Blood procesa cada solicitud en el mismo hilo en el que se inició. La página de inicio espera a que el núcleo esté listo antes de abrir direcciones. Puedes medir el tiempo con [la prueba de arranque del ejecutable](../tests/startup_release.py).

## Protección

Pulsa el escudo para consultar los bloqueos, el dominio y las opciones. Cada contador mide solicitudes clasificadas por el filtro. Varias solicitudes pueden corresponder a un anuncio y una solicitud bloqueada no demuestra que se evitó un anuncio visible.

- **Estándar** filtra recursos de terceros y rutas publicitarias concretas de YouTube y Twitch. Es la configuración usada para las pruebas de reproducción. **Agresivo** amplía el filtrado al propio sitio y puede afectar a algunas páginas.
- **Filtrar en este sitio** activa o pausa las reglas de red y el filtrado de espacios publicitarios para el nombre de host actual. Si un reproductor falla, prueba a pausar el filtro. Puedes reactivarlo desde el panel.
- **Variar la huella gráfica** funciona por separado. Usa una variación estable por origen, sitio superior y proceso. Afecta a algunas lecturas de Canvas y al orden de las extensiones WebGL. Puede modificar imágenes exportadas. Desactívala al editar imágenes si necesitas los píxeles exactos.
- **Twitch** reconoce las pausas con rótulos del reproductor y temporizadores como `Anuncio (0:17)`. Si Twitch mantiene un [vídeo secundario](https://help.twitch.tv/s/article/picture-by-picture-ads?language=es) visible y silenciado sobre el chat, Mochi intenta ampliarlo durante la pausa. En los demás casos muestra una espera y silencia el anuncio. El botón **Mostrar reproductor** te permite ver el original. Al terminar, Mochi restaura el estado de sonido previo.
- El filtro conserva las rutas de reproducción y las listas de segmentos. Un anuncio integrado en la transmisión puede seguir descargándose y durar lo mismo. Si el servicio cambia sus rótulos o no muestra señales reconocibles, el anuncio puede verse u oírse. Los sitios pueden detectar el bloqueo o mostrar avisos. Esta versión no garantiza anonimato ni acceso a contenido restringido.

Las listas incluidas son copias locales. No se descargan actualizaciones en segundo plano. Su procedencia, versión y licencia se indican en [Avisos de terceros](../THIRD_PARTY.md).

![Panel de protección durante la prueba local](proteccion.png)

## Datos y navegación

Las pestañas usan un perfil InPrivate. Los favoritos, el buscador, las excepciones y los interruptores se guardan en `%LOCALAPPDATA%\MochiBlood\preferencias.json`. El historial de Mochi y las pestañas cerradas se mantienen en memoria. El motor administra sus propios archivos en la subcarpeta `WebView`. Las descargas elegidas por el usuario permanecen en el disco.

En Ajustes puedes copiar una dirección sin parámetros de rastreo conocidos. Esto solo afecta a la copia. El navegador conserva la URL de la pestaña y evita limpiar enlaces que contienen campos reconocidos de autorización o firma. Revisa los enlaces antes de compartirlos.

| Acción | Tecla |
| --- | --- |
| Escribir una dirección | Ctrl+L |
| Abrir, cerrar o recuperar una pestaña | Ctrl+T, Ctrl+W, Ctrl+Mayús+T |
| Cambiar de pestaña | Ctrl+Tab, Ctrl+Mayús+Tab |
| Volver, avanzar o ir al inicio | Alt+←, Alt+→, Alt+Inicio |
| Recargar | Ctrl+R o F5 |
| Guardar o ver favoritos | Ctrl+D, Ctrl+B |
| Historial, búsqueda en la página o descargas | Ctrl+H, Ctrl+F, Ctrl+J |
| Aumentar, reducir o restablecer el zoom | Ctrl++, Ctrl+−, Ctrl+0 |

[Vista del lector con una página local](lectura.png)

## Compilar el proyecto

Abre PowerShell 7 x64 en la raíz del código fuente. Usa Windows con .NET Framework 4.8, `curl.exe` y `tar.exe`. Python 3.11 o superior permite ejecutar las pruebas. La primera compilación descarga herramientas con versiones y SHA-256 fijados en `tools/bootstrap.ps1` y las extrae en `..\.tools`. Puedes elegir otra carpeta con `-ToolRoot`. Los datos para las pruebas locales vienen en el ZIP de fuentes.

```powershell
.\tools\build.ps1 -Bootstrap -Check -BrowserTest
.\out\Mochi\Mochi.exe
```

En el espacio de trabajo ya preparado puedes omitir `-Bootstrap`. El comando `-Check` compara las URL con los datos de `..\chromium` cuando existen y utiliza las copias incluidas si se compila por separado. `-BrowserTest` abre una versión de prueba con un servidor local y perfil independiente. Las pruebas con sitios públicos son voluntarias y requieren conexión. Consulta [las mediciones y los comandos](PRUEBAS.md).

Para medir diez aperturas del ejecutable publicado usa `python tests/startup_release.py --runs 10`. Para volver a generar el informe local con los registros incluidos y empaquetar los archivos usa `python tools/report.py`, `.\tools\desktop.ps1` y `python tools/package.py`.

También hay una utilidad para procesar direcciones sin abrir el navegador.

```powershell
.\out\Mochi\cb.exe url '../gato' 'https://example.org/a/b'
.\out\Mochi\cb.exe set 'https://example.org/' pathname '/mi página'
.\out\Mochi\cb.exe params 'b=2&a=una+flor' sort
.\out\Mochi\cb.exe clean 'https://example.org/?utm_medium=correo&x=1'
```

Los modos `url-batch` y `params-batch` reciben un objeto JSON por línea con `input` y, opcionalmente, `base`, `field` y `value`. `tests/wpt_url.py` y `tests/params.py` incluyen ejemplos.

## Alcance

Mochi es un prototipo local sin firma de distribución, servicio de sincronización ni tienda de extensiones. La carpeta de fuentes contiene el código de Mochi y los datos de prueba. El árbol de referencia de [Chromium](https://chromium.googlesource.com/chromium/src/+/9a229ebfdda7f574642c3345d5da0a75b878b589) se conserva aparte, en `..\chromium` en el espacio de trabajo original. El ejecutable utiliza el motor instalado en Windows. [Arquitectura y límites](PORTING.md) · [Resultados de pruebas](PRUEBAS.md) · [Licencias](../THIRD_PARTY.md)
