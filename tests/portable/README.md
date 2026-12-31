# Pruebas en cada plataforma

La [prueba de vídeo de iPhone](../../.github/workflows/ios-public-test.yml) se ejecuta a petición desde GitHub Actions. Puedes seleccionar cinco vídeos de YouTube, diez canales de Twitch, ambas series o la prueba local. WebKit conserva la misma pestaña y un almacén temporal en toda la ejecución. Se usa una copia de depuración del proyecto. El observador de vídeo se queda fuera del navegador distribuido.

La opción `local` usa [cuatro escenarios sintéticos](../ios-media/local.js) en el servidor de bucle local. Lee el script que ha instalado la aplicación en WebKit y lo ejecuta en un contexto de prueba aislado. Comprueba una respuesta reproducible, un identificador de vídeo distinto, un acceso restringido y un contenedor publicitario de Twitch. Verifica que se mantengan los avisos, los datos de reproducción y los subtítulos, además de comprobar los colores del vídeo y los filtros de red. Las direcciones de los servicios son datos de prueba. Este escenario no abre sitios externos ni se cuenta como una reproducción pública.

La prueba emite una única petición de reproducción silenciada por página. Si el servicio exige autenticación, consentimiento o verificación, o avisa sobre el bloqueador, se detiene esa serie. El resultado queda incompleto si falta un vídeo, se observa publicidad o no se confirma la emisión en directo y su avance. El informe guarda identificadores públicos y medidas de reproducción. No registra el contenido de las páginas. La ausencia de señales visibles no demuestra que se hayan servido anuncios ni que todos se hayan bloqueado.

En la [última serie de Twitch](../../docs/PRUEBAS.md#vídeo-en-el-simulador-de-iphone), `playerAt` indica el tiempo desde la orden de navegación hasta la primera observación del reproductor y `firstProgressAt` hasta el primer avance medible del vídeo. La prueba espera hasta 80 segundos a que aparezca el reproductor. Después concede hasta 42 segundos para detectar avance, con un límite de 100 segundos desde el inicio de la navegación. No vuelve a abrir el canal ni adelanta el vídeo.

En Twitch se registra todo el tramo inicial. Para identificar el directo se requiere una etiqueta visible en dos muestras o una [duración infinita](https://developer.apple.com/documentation/webkitjs/htmlmediaelement/1630916-duration) en diez muestras con evidencia adicional. Esa evidencia puede ser el avance de la ventana de reproducción entre 12 y 50 segundos en dos o más actualizaciones, o una marca de emisión cercana al instante actual en diez muestras. Una duración desconocida queda excluida.

Una vez confirmado el directo comienza una segunda medición. El vídeo debe avanzar al menos 30 segundos, mostrar nuevas imágenes y volver a dar señales de directo. Se exigen intervalos entre muestras inferiores a 4 segundos y pausas menores de 5 segundos en toda la sesión de cada canal. La [prueba de fotogramas](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback) contabiliza llamadas del reproductor sin extraer las imágenes. La duración del tramo inicial incluye el tiempo necesario para reunir evidencia. Por sí sola no indica si hay publicidad.

Los escenarios locales cargan dos orígenes de bucle local. `fixture.py` publica una página con un script de control, otro que representa un anuncio y una imagen que representa un píxel de seguimiento. Con protección activa se exige que cargue el control y se bloqueen los otros dos. La pausa por sitio permite los tres. Al reactivar la protección se comprueba de nuevo el bloqueo.

Las pruebas de interfaz de iPhone y Android abren [un dibujo uniforme de 64 × 64 píxeles](graphics.html) en dos orígenes locales. Se comprueba que las lecturas de Canvas sean estables y que los recortes coincidan con la imagen completa. La prueba recarga la página y compara el patrón de variación con el de un segundo origen. En Android también se desactiva la opción, se exigen los colores originales y se reactiva la protección en la misma pestaña. Las imágenes y los valores de los píxeles quedan dentro del navegador. Esta comprobación cubre la variación de Canvas, una de varias señales que un sitio puede utilizar para identificar un navegador.

Con Node.js se puede ejecutar `node tests/portable/test-graphics.cjs` desde la raíz. Esta prueba usa píxeles sintéticos, ejecuta el script de la aplicación y comprueba la separación entre sesiones y el rechazo de mensajes procedentes de orígenes o ventanas ajenos al ensayo. La prueba en el emulador comprueba además el proveedor real de WebView.

El flujo [Archivo de iPhone sin firma](../../.github/workflows/ios-archive.yml) admite una medición opcional de una [aplicación mínima de UIKit](../ios-launch/Control.swift) antes o después de las pruebas de Mochi. Comparte el simulador y el método de medición de XCTest. El control se compila en un proyecto aparte y se excluye de los paquetes del navegador.

En Android, `/meter` crea de forma explícita una solicitud de script y otra de imagen. Se comprueba que el panel muestre un bloqueo de cada categoría. Al repetir una vez la solicitud del mismo anuncio, la prueba exige dos solicitudes publicitarias bloqueadas y una de seguimiento. Se repite el escenario tras dos recargas. El servidor cuenta cuántas peticiones llegaron y se exige que ninguna de las solicitudes del contador lo alcance. El HTML que referencia un recurso directamente puede dar lugar a más de un intento de WebView.

En el escenario predeterminado la página `/player` solicita un MP4 de prueba mediante HTTP con soporte para rangos de bytes. Para pasar, el reloj del vídeo tiene que avanzar más de medio segundo, la dimensión decodificada debe ser 160 × 90 y el fotograma debe contener suficientes muestras rojas y verdes. También se verifica el estado del filtro. Esto comprueba el reproductor integrado y las reglas locales con un vídeo progresivo. No mide publicidad real ni comprueba HLS, DRM o la inserción de anuncios del servidor.

El archivo `clip.mp4` es un patrón sintético sin sonido de dos segundos. Fue generado de cero con FFmpeg, sin archivos de entrada ni conexiones a servicios externos.

```bash
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=12:duration=2' -an \
  -c:v libx264 -preset medium -crf 29 -pix_fmt yuv420p -profile:v baseline \
  -level 3.0 -movflags +faststart -map_metadata -1 -fflags +bitexact \
  -flags:v +bitexact -threads 1 tests/portable/clip.mp4
```

## Pruebas de interfaz

- En Apple, `platforms/apple/test.sh` abre una aplicación de depuración y ejecuta el escenario local. La variante de distribución no incluye `--local-test`. El [flujo de Mac Intel](../../.github/workflows/mac-intel.yml) reutiliza el ZIP universal para medir ocho aperturas del ejecutable y comprueba el proyecto con el cliente de depuración.
- En el [flujo de iPhone](../../.github/workflows/iphone-test.yml), `platforms/apple/test-delivered.sh` compila el ejecutable de pruebas de XCTest, reemplaza la aplicación recién construida por la del ZIP del simulador y ejecuta las [pruebas de interfaz y arranque](ReleaseTests.swift) sobre esa copia. Las dos pruebas de descargas de Apple reciben el número de una ejecución correcta de `apple.yml` en la rama principal.
- En Android, `platforms/android/test.sh` usa una máquina virtual de prueba. `android_ui.py` recorre la interfaz del APK firmado con accesibilidad y acciones de Android Debug Bridge.
- En Linux, `webkit_smoke.py` comprueba la recepción en el servidor y `linux_ui.py` ejecuta la interfaz completa con un perfil desechable. `linux_startup.py` mide el primer dibujo de la ventana y la activación de todas las reglas en ocho procesos consecutivos.
- En la [prueba de instalación de Linux](../../.github/workflows/linux-test.yml), el parámetro `source_run` indica la ejecución de `linux.yml` que empaquetó la aplicación. En las máquinas de prueba desechables se instala el paquete Debian, se comprueba el archivo de escritorio y se arranca el navegador desde una carpeta de trabajo distinta. Tras quitar el paquete, el mismo escenario abre la versión portátil desde una ruta con espacios y caracteres acentuados. [El lanzador de prueba](linux_launch.py) comprueba el título de la ventana y las peticiones al servidor local.

Los flujos de GitHub se ejecutan manualmente. Las capturas muestran solo la interfaz y páginas sintéticas del escenario.

## Directo HLS de prueba

El [flujo de HLS](../../.github/workflows/live-test.yml) usa los archivos públicos de la versión 0.2.0 y comprueba su suma SHA-256 antes de ejecutar las pruebas. En Android instala el APK en emuladores de Android 11, 14 y 15. En Linux extrae los paquetes portátiles de x86-64 y ARM64. En Apple compila el cliente de depuración del ZIP de Xcode para poder controlar las páginas desde la aplicación. El parámetro `target` permite seleccionar una sola plataforma. La opción `apple-26` comprueba macOS 26 e iOS 26 en el mismo equipo de pruebas.

[El generador](live_stream.py) usa FFmpeg para repetir sin recodificar el MP4 local y dividirlo en 48 segmentos MPEG-TS de dos segundos. Desde que se pide la primera lista, el servidor ofrece los cinco segmentos de una ventana que avanza cada dos segundos. El número de secuencia aumenta y la lista no marca el final de la emisión. No se necesita una cuenta ni se contacta con un servicio de vídeo.

Hay dos formas de reproducir exactamente la misma señal. Mac e iPhone usan la reproducción HLS nativa del elemento de vídeo. En Linux, Android y Windows la página de prueba usa [HLS.js](https://github.com/video-dev/hls.js) con Media Source Extensions. El [preparador](hls_player.py) comprueba la integridad del paquete 1.7.5, extrae solo el reproductor y su licencia en la carpeta de pruebas y verifica el script antes de servirlo. Los paquetes del navegador no incluyen HLS.js. La prueba funciona sin red externa una vez preparados los recursos.

[La página](live.html) controla el avance desde el primer instante de reproducción. Descarta la posición inicial en el directo y saltos de 1,25 segundos o más. Para que el caso pase deben cumplirse estas condiciones a la vez.

- El reproductor avanza al menos 4,5 segundos y decodifica vídeo de 160 × 90. En una muestra reducida a 32 × 18 se detectan al menos ocho píxeles rojos y ocho verdes.
- El servidor entrega al menos tres segmentos distintos y devuelve la lista con dos números de secuencia diferentes como mínimo.
- El script normal se ejecuta y las solicitudes publicitaria y de seguimiento de la página de vídeo no llegan al servidor.

Para repetirlo en una máquina de pruebas, parte de la instalación local descrita en la guía de tu plataforma y usa una carpeta nueva para los segmentos. Ejecuta los comandos desde la raíz del repositorio.

```bash
python3 tests/portable/test_live.py
export MOCHI_STREAM_DIR="$(mktemp -d)"
python3 tests/portable/live_stream.py
# Solo para el escenario con Media Source Extensions
python3 tests/portable/hls_player.py
python3 tests/portable/fixture.py
```

Abre `http://127.0.0.1:18756/player` en el navegador de prueba de esa máquina y pulsa **Reproducir prueba**. Comprueba el mensaje **Vídeo activo** y la línea `HLS` en el servidor. Termina con Ctrl+C. Para probar automáticamente la interfaz usa los comandos del flujo de GitHub en vez de iniciar el servidor manualmente.

Para probar la reproducción nativa, omite el paso de `hls_player.py` y usa una carpeta nueva sin `hls.min.js`. El escenario usa un único nivel de calidad. Quedan fuera de la prueba los cambios de tasa de bits, DRM, publicidad insertada en los segmentos y el reproductor de Twitch.

### Windows

Con el núcleo y los archivos de desarrollo preparados según la [guía de Windows](../../docs/WINDOWS.md), instala FFmpeg en la ruta de búsqueda y abre PowerShell en la raíz del repositorio.

```powershell
.\tools\desktop.ps1 -QA -Out build/qa-stream
$env:MOCHI_STREAM_DIR = Join-Path (Get-Location) ("build/señal-" + [guid]::NewGuid())
python tests/portable/live_stream.py
python tests/portable/hls_player.py
python tests/portable/windows_hls.py build/qa-stream/MochiQA.exe
```

El [controlador de Windows](windows_hls.py) inicia un servidor temporal en la interfaz local y un perfil de prueba separado. Comprueba los contadores de bloqueo de Blood y guarda los datos en `build/mochi-hls-*/hls.json`. El comando de prueba solo está disponible en `MochiQA.exe`.

## Pausas de Twitch y vídeo protegido

En Windows, ejecuta desde la raíz del proyecto con el núcleo y WebView2 ya preparados

```powershell
.\tools\desktop.ps1 -QA -Out build\qa
python tests/portable/windows_break.py build/qa/MochiQA.exe
python tests/twitch.py --exe build/qa/MochiQA.exe --seconds 55 --count 10
```

Las dos primeras órdenes compilan y prueban el script incluido en el ejecutable con una señal de vídeo sintética y audio silencioso en bucle. La prueba controla el texto del reproductor y comprueba cobertura, estado de sonido, avance, ampliación de la imagen secundaria y recuperación. La tercera orden abre Twitch en Internet y mantiene la misma pestaña privada. Si Twitch no envía una pausa, solo sirve para medir la continuidad de reproducción y detectar coberturas indebidas.

Para probar el filtro sobre la estructura del reproductor de Twitch con el canal que elijas, puedes añadir `--simulate-label`. Por ejemplo, si el canal está emitiendo, ejecuta

```powershell
python tests/twitch.py --exe build/qa/MochiQA.exe --seconds 35 --count 1 --channels crittervision --simulate-label
```

Al terminar la observación del directo, el programa de pruebas añade un rótulo local con `Anuncio (0:17)` al reproductor. El filtro que ya está instalado en la página debe cubrir el vídeo, silenciarlo y conservar el temporizador. Se exige que los fotogramas sigan avanzando y que se recupere el estado de sonido inicial al retirar el rótulo. Los resultados de esta simulación se guardan en `probe-*.json` y quedan fuera de las cuentas de anuncios observados. El programa de distribución no contiene este diagnóstico.

En cada muestra se comprueba el centro y cuatro puntos cercanos a las esquinas de la parte visible del vídeo. Se calculan por separado las zonas visibles del vídeo y de la cubierta. `directHits` cuenta los puntos donde la cubierta está delante de todo. `dialogHits` cuenta los que tienen encima un diálogo del sitio sin medios ni controles de anuncios, con la cubierta aún por delante del vídeo. La prueba deja los diálogos abiertos. `firstCoverMs` mide hasta la primera muestra protegida, así que incluye el intervalo de sondeo.

Las pruebas de los clientes móviles, Mac y Linux usan la ruta local `/twitch-break?manual` para ensayar el mismo archivo de protección en una página de prueba. El sitio simulado se pasa como parámetro dentro de la página. La aplicación publicada nunca considera que el servidor de pruebas sea Twitch.

La página `/eme` consulta la API de contenido cifrado desde el servidor de pruebas. Rechaza identificadores distintivos y estado persistente. Las consultas se limitan a AVC y VP9 y no crean claves, sesiones de reproducción ni solicitudes de licencia. El resultado de una configuración web no equivale a una certificación L1.
