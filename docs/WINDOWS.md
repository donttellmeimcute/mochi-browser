# Mochi para Windows 0.1.3

Navegador experimental para Windows x64 con interfaz rosa, núcleo en [Blood](https://github.com/anomalyco/blood/releases/tag/v0.0.28) y páginas en Microsoft Edge WebView2. Mochi usa Blood para la gestión de la sesión, la barra de direcciones, el análisis de URL, el filtrado de red, los paneles y un lector de texto. El [port de Chromium](PORTING.md) es parcial. WebView2 sigue ejecutando Blink, V8 y la pila de red.

![Inicio de Mochi con ilustración de un conejo y accesos a sitios](inicio.png)

[Informe local de Twitch, YouTube y arranque](resultados.html) · [Resultados en GitHub](ACTUALIZACION.md) · [Cómo se hicieron las pruebas](PRUEBAS.md)

## Instalar y actualizar

1. Cierra Mochi. Descarga el [instalador para Windows x64](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0-preview.7/Mochi-0.1.3-windows-x64.msi) y [comprueba su suma SHA-256](PLATAFORMAS.md#comprobar-la-descarga). El paquete es de prueba y carece de firma de distribución. Windows puede indicar que el editor es desconocido.
2. Abre el archivo `.msi`. El asistente comprueba que estén instalados .NET Framework 4.8 y [Microsoft Edge WebView2 Evergreen](https://developer.microsoft.com/microsoft-edge/webview2/). Si falta alguno, instálalo desde Microsoft y vuelve a abrir el MSI.
3. Si quieres un acceso directo en el escritorio, marca la casilla. Pulsa **Instalar** y abre **Mochi Browser** desde el menú Inicio. La aplicación se instala para la cuenta actual en `%LOCALAPPDATA%\Mochi Browser`. El instalador no cambia el navegador predeterminado ni añade servicios o tareas de inicio.

Si instalaste la 0.1.2, puedes abrir el nuevo MSI sin desinstalar la anterior. La 0.1.3 corrige la visibilidad de la casilla del escritorio. Si venías del ZIP, conserva tu carpeta portátil hasta comprobar la nueva instalación y usa el acceso del menú Inicio. Las dos ediciones comparten la carpeta de preferencias. Para reparar la instalación vuelve a abrir el mismo MSI. Para quitar la aplicación usa **Configuración de Windows → Aplicaciones → Aplicaciones instaladas → Mochi Browser → Desinstalar**. La desinstalación conserva la carpeta `%LOCALAPPDATA%\MochiBlood`, que incluye los favoritos, los ajustes y los archivos del motor.

También puedes descargar el [ZIP portátil](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0-preview.7/Mochi-0.1.3-windows-x64.zip). Extrae la carpeta `Mochi` completa en una ubicación nueva, conserva los archivos juntos y ejecuta `Mochi.exe`. Evita descomprimir el ZIP encima de la aplicación instalada.

## Abrir el navegador

La pantalla de inicio es local. WebView2 se inicia al abrir un sitio. Escribe una dirección o una búsqueda y pulsa Intro. Puedes elegir DuckDuckGo, Google o Brave Search en Ajustes. También puedes iniciar `Mochi.exe "https://www.twitch.tv/"`.

Comprueba que al final de **Ajustes** se lea **Mochi 0.1.3**. Para Twitch activa **Bloquear anuncios** y **Filtrar en este sitio** en el escudo de la pestaña y recarga la página.

Desde 0.1.2, Mochi prepara el índice del filtro mientras Windows crea la ventana. El núcleo de Blood procesa cada solicitud en el mismo hilo en el que se inició. La página de inicio espera a que el núcleo esté listo antes de abrir direcciones. Puedes medir el tiempo con [la prueba de arranque del ejecutable](../tests/startup_release.py).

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
.\tools\build.ps1 -Bootstrap -Check -BrowserTest -Package
.\out\Mochi\Mochi.exe
```

En el espacio de trabajo ya preparado puedes omitir `-Bootstrap`. El comando `-Check` compara las URL con los datos de `..\chromium` cuando existen y utiliza las copias incluidas si se compila por separado. `-BrowserTest` abre una versión de prueba con un servidor local y perfil independiente. Las pruebas con sitios públicos son voluntarias y requieren conexión. Consulta [las mediciones y los comandos](PRUEBAS.md).

La opción `-Package` genera en `dist` el instalador MSI, la edición portátil, las fuentes y las sumas SHA-256. Usa [WiX 3.14.1](https://github.com/wixtoolset/wix3/releases/tag/wix3141rtm) desde el archivo verificado de la caché de herramientas. El empaquetador descarga el archivo si falta. En una copia ya compilada puedes usar `python tools/package.py` para volver a crear ambos formatos. Comprueba los paquetes sin instalar con `python tests/windows_installer.py`. El [flujo de Windows](../.github/workflows/windows.yml) reserva las pruebas de instalación, actualización, reparación y desinstalación para una máquina temporal de GitHub.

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
