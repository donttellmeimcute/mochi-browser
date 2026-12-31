# Pruebas de Mochi 0.2.0

**Revisión actual** · [Resultados de preview 6](ACTUALIZACION.md) · [Descargas actualizadas](../README.md#elige-tu-plataforma). Este informe conserva las mediciones anteriores.

31 de diciembre de 2026, UTC. Esta página recoge las compilaciones que originan los archivos de [GitHub Releases](https://github.com/donttellmeimcute/mochi-browser/releases/tag/v0.2.0). Los registros de tiempo se conservan junto a las capturas. Los enlaces de la tabla de resultados llevan a las ejecuciones de GitHub Actions. Las pruebas de Windows 0.1.0 tienen un [informe independiente](PRUEBAS.md).

## Comprobar la descarga

Descarga [SHA256SUMS.txt](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0-preview.6/SHA256SUMS.txt) de preview 6 y el archivo que corresponda a tu equipo. Si tienes un paquete anterior, emplea el manifiesto de su misma versión. En la carpeta de descargas ejecuta el comando de tu sistema. Compara los 64 caracteres del resultado con la línea del mismo nombre en el manifiesto. Si difieren, descarta el archivo. La coincidencia permite detectar cambios en la descarga. La suma del archivo no sustituye la firma de una aplicación.

| Sistema | Ejemplo para un archivo |
| --- | --- |
| Mac | `shasum -a 256 Mochi-0.2.0-macOS-universal.zip` |
| Proyecto de iPhone en Mac | `shasum -a 256 Mochi-0.2.0-Xcode.zip` |
| APK descargado en Linux | `sha256sum Mochi-0.2.0-android-arm64.apk` |
| Linux | `sha256sum "mochi-browser_0.2.0-2_$(dpkg --print-architecture).deb"` |
| Windows PowerShell, instalador | `Get-FileHash .\Mochi-0.1.2-windows-x64.msi -Algorithm SHA256` |
| Windows PowerShell, portátil | `Get-FileHash .\Mochi-0.1.2-windows-x64.zip -Algorithm SHA256` |

## Qué comprobamos en la primera publicación

El [servidor de prueba](../tests/portable/fixture.py) solo escucha en la interfaz local. La sesión abre una página, comprueba el script normal, bloquea un script de publicidad y un píxel de seguimiento, y deja pasar ambos al pausar el filtro del sitio. Al volver a activarlo se espera que ambos recursos vuelvan a quedar bloqueados. Las pruebas también recorren el lector, el historial y los favoritos.

Para comprobar el vídeo usamos un [patrón de dos segundos](../tests/portable/README.md). Se exige que el reloj avance más de 0,5 segundos, que la resolución decodificada sea de 160 × 90 y que haya píxeles rojos y verdes en el fotograma. El script de control debe seguir funcionando al mismo tiempo. Este primer escenario cubre vídeo MP4 progresivo. Hay una [prueba separada de HLS](#directo-hls-local).

| Plataforma | Paquete y entorno | Resultado |
| --- | --- | --- |
| [Linux x86-64 y ARM64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52910039330) | Ubuntu 24.04, archivos del .deb extraídos en un directorio temporal, WebKitGTK con Xvfb | Pestañas, reglas, caché, pausa por sitio, lector, restauración, navegación y vídeo. En cada arquitectura la biblioteca y los recursos de la versión portátil coinciden con los del .deb. |
| [Instalación de Linux](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52913059190) | Paquetes instalados con APT en equipos temporales y versiones portátiles tras quitar el .deb | Se comprobó la entrada del menú de aplicaciones, se abrió una URL de prueba desde cada lanzador y se verificó la reproducción desde la instalación. |
| [Mac con Apple Silicon](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52911236393) | Aplicación universal extraída del ZIP y pruebas de interfaz desde el proyecto descomprimido | Firma ad hoc verificada, apertura del binario de distribución, navegación, reglas y vídeo. |
| [Mac Intel](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52912886991) | Mac x86-64 con los mismos ZIP de aplicación y Xcode | Se comprobó la suma del ZIP universal, el arranque y la sesión WebKit. |
| [iPhone](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52911236393) | Simulador de iPhone 16 Pro ARM64 y compilación para dispositivo físico | Navegación, filtrado y vídeo en simulador. El código para teléfono físico compiló en Xcode sin firma de distribución. No se instaló en un iPhone real. |
| [Android](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52911634616) | El mismo APK ARM64 firmado para pruebas, emuladores x86-64 de Android 11, 14 y 15 con traducción ARM64 | Instalación, Intro, botón Ir, bloqueo y pausa, contadores tras dos recargas, vídeo, lector y reinicio. Los favoritos persistieron y el historial quedó vacío tras cerrar el proceso. |

En Apple la sesión de navegación completa usa una compilación de depuración y un perfil temporal. Una [segunda prueba de interfaz en iPhone](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52912551812) usó la aplicación de distribución extraída del ZIP del simulador. XCTest escribió una dirección en la barra de inicio, pulsó Ir, comprobó que WebKit mostrara «Filtro activo» y abrió los interruptores de protección. La distribución no incluye el controlador de pruebas. Los archivos de Xcode se extrajeron en otra carpeta con espacios en el nombre. La compilación para iPhone se repitió allí sin descargar Blood.

## Directo HLS local

Después de publicar la versión 0.2.0 generamos un [directo local](../tests/portable/README.md#directo-hls-de-prueba) con el mismo patrón de color. La lista de reproducción avanza cada dos segundos. Se usaron los paquetes portátiles de Linux, el APK en emuladores de Android, el proyecto de Xcode en modo de depuración y el cliente de pruebas de Windows. Cada ejecución de GitHub Actions verificó la suma de su descarga pública. Los enlaces de la tabla apuntan al trabajo que produjo cada medición. Algunos trabajos se repitieron por separado.

Para pasar se exigen al menos 4,5 segundos de avance, píxeles de ambos colores, tres segmentos diferentes y dos versiones de la lista. La prueba termina en cuanto se cumplen las condiciones. La última columna indica cuántas solicitudes del anuncio y del rastreador de la página de vídeo llegaron al servidor.

| Plataforma | Reproductor | Avance | Versiones de la lista | Segmentos distintos | Solicitudes recibidas |
| --- | --- | ---: | ---: | ---: | ---: |
| [macOS 15 · Apple Silicon](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915153749/job/163821855558) | HLS nativo | 4,518 s | 3 | 5 | 0 |
| [macOS 26.7.3 · Apple Silicon](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52917396314/job/163829213024) | HLS nativo | 4,579 s | 3 | 5 | 0 |
| [iPhone 16 Pro simulado](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915669542/job/163823518448) | HLS nativo | 4,738 s | 3 | 5 | 0 |
| [iPhone 17 Pro simulado · iOS 26.5](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52917396314/job/163829213024) | HLS nativo | 4,701 s | 3 | 5 | 0 |
| [Android 11](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915669542/job/163823518489) | HLS.js | 4,503 s | 4 | 6 | 0 |
| [Android 14](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915669542/job/163823518476) | HLS.js | 4,594 s | 4 | 6 | 0 |
| [Android 15](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52916199451/job/163825340047) | HLS.js | 4,525 s | 4 | 5 | 0 |
| [Linux x86-64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915669542/job/163823518452) | HLS.js | 4,749 s | 3 | 4 | 0 |
| [Linux ARM64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915669542/job/163823518428) | HLS.js | 4,747 s | 2 | 4 | 0 |
| [Windows x64](../tests/portable/windows_hls.py) | HLS.js | 4,536 s | 2 | 4 | 0 |

En Ubuntu 24.04, la reproducción HLS nativa falló al leer la lista en [x86-64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915153749/job/163821855637) y en [ARM64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915153749/job/163821855624). El motor indicó `NotSupportedError` antes de pedir segmentos. En la misma versión del navegador funcionó el reproductor de la página con [HLS.js y Media Source Extensions](https://github.com/video-dev/hls.js). HLS.js es una dependencia del sitio de prueba. Un enlace directo a una lista `.m3u8` puede seguir fallando en Linux.

En macOS 15 se conserva la prueba completada con el proyecto descargado. GitHub canceló otra ejecución en la cola por falta de equipos disponibles. En iOS 26.5, la [primera preparación del simulador](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52916326615/job/163825721613) excedió cinco minutos durante la migración de datos antes de abrir Mochi. La repetición con Xcode 26.6 dejó hasta quince minutos para arrancar el simulador. Se mantuvieron los mismos criterios de reproducción.

En [la primera prueba de Android 15 con HLS.js](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52915669542/job/163823518413) un diálogo del sistema indicaba que Pixel Launcher no respondía. La prueba se detuvo antes de iniciar la reproducción. La fila de Android 15 corresponde a una nueva ejecución con el mismo APK en otro emulador y con el lanzador operativo.

Los [datos de la prueba](plataformas/hls.json) incluyen las secuencias de la lista, los segmentos solicitados y las muestras de color. Cada segmento repite el mismo patrón de dos segundos. El reloj dibujado en el patrón se reinicia en cada repetición. El ensayo usa una señal local con una sola calidad, sin cifrado y sin publicidad incrustada en los segmentos. No simula el reproductor de Twitch ni verifica su servicio de anuncios. [Ver captura del directo de prueba en Android 11](plataformas/android-directo.png).

## Arranque

Los tiempos corresponden a equipos de GitHub Actions y a las versiones indicadas. Se midieron procesos nuevos o retornos a la aplicación según la fila. Un primer dibujo rápido no implica que una página externa haya terminado de cargar. La latencia de red y la disponibilidad de los servicios externos no intervienen en estas mediciones.

### Linux y Mac

| Entorno | Primera ventana | Mediana de 7 reaperturas | Primera preparación de filtros | Mediana con caché |
| --- | ---: | ---: | ---: | ---: |
| [Linux x86-64](plataformas/arranque-linux-amd64.json) | 236,9 ms | 233,9 ms | 3.652,7 ms | 243,2 ms |
| [Linux ARM64](plataformas/arranque-linux-arm64.json) | 179,1 ms | 164,8 ms | 2.697,0 ms | 173,5 ms |
| [Mac con Apple Silicon](plataformas/arranque-mac-arm64.json) | 1.894,3 ms | 285,5 ms | Sin medir | Sin medir |
| [Mac Intel](plataformas/arranque-mac-intel.json) | 1.845,0 ms | 559,0 ms | Sin medir | Sin medir |

Linux mide desde el lanzamiento de Python hasta el primer dibujo de GTK con la barra de búsqueda visible. También registra el tiempo total hasta que WebKitGTK tiene listas todas las reglas. En Mac se inicia el binario de distribución extraído y se comprueba que el sistema informe de una ventana visible de ese proceso, de al menos 700 × 520 puntos. Cada muestra parte de un proceso nuevo. No se mide la descarga ni la verificación inicial de una aplicación en cuarentena por macOS.

Después de los cambios de inicio para iPhone volvimos a probar el código compartido en Mac. Los dos equipos ejecutaron [el mismo ZIP universal](plataformas/arranque-mac-actualizado.json) generado desde la rama principal. La tabla anterior conserva los tiempos del ZIP de la publicación original.

| Mac | Primera ventana | Mediana de 7 reaperturas | Reaperturas por debajo de 500 ms |
| --- | ---: | ---: | ---: |
| [Apple Silicon](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53026530508) | 1.545,3 ms | 351,0 ms | 6 de 7 |
| [Intel](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53030890946) | 1.999,3 ms | 584,3 ms | 0 de 7 |

En ambas arquitecturas pasaron las pruebas locales de WebKit con 102.353 reglas, la pausa para una página, el lector, las pestañas, los favoritos, el historial y el vídeo. Los equipos de GitHub Actions pueden variar entre ejecuciones.

#### Primera pestaña en AppKit

Para medir el coste de dibujar la primera pestaña en Intel preparamos versiones con marcas de tiempo. En cada Mac alternamos el orden de las variantes, hicimos una ronda de preparación y medimos otras doce. Estos son los resultados de las [dos comparaciones](plataformas/comparacion-mac-intel.json) entre la referencia en SwiftUI y la pestaña en AppKit. La ventana ya tenía campos de texto y botones. El tiempo hasta que las reglas estaban listas se midió desde el mismo punto de partida.

| Ensayo en Intel | Ventana con SwiftUI | Ventana con AppKit | AppKit por debajo de 500 ms | Reglas listas con SwiftUI | Reglas listas con AppKit |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Primera comparación](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53035924341) | 695,55 ms | 567,10 ms | 1 de 12 | 807,95 ms | 665,00 ms |
| [Tras corregir el repintado de la barra](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53037086219) | 642,90 ms | 498,15 ms | 6 de 12 | 717,00 ms | 565,20 ms |

Los tiempos son medianas. AppKit abrió la ventana antes en 22 de las 24 parejas. Los datos incluyen otras dos variantes experimentales. La variante compacta obtuvo una mediana de ventana similar en el segundo ensayo (497,60 ms), pero sus reglas tardaron más (590,40 ms). La compilación 3 de Mac usa la primera pestaña de AppKit sin las marcas de tiempo.

#### Compilación 3 para Mac

En la prueba de distribución se extrajo [el mismo ZIP universal](plataformas/arranque-mac-3.json) en dos Mac. La suma SHA-256 del archivo y la del paquete que lo contenía coincidieron. En las dos primeras aperturas se superaron los 500 ms. En las reaperturas, 13 de 14 ventanas aparecieron antes de ese límite.

| Entorno | Primera ventana | Mediana de 7 reaperturas | Intervalo de reapertura | Por debajo de 500 ms |
| --- | ---: | ---: | ---: | ---: |
| [Apple Silicon](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53039906299) | 1.303,7 ms | 253,1 ms | 246,4 a 294,2 ms | 7 de 7 |
| [Intel](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53040983892) | 951,4 ms | 448,0 ms | 350,5 a 523,4 ms | 6 de 7 |

Las pruebas funcionales comprueban ⌘L, la escritura y el borrado de direcciones, la apertura de pestañas y la navegación en espera mientras se preparan los filtros. También pasaron las pruebas de lector, historial, favoritos, pausa por sitio y reproducción. La aparición de la ventana y la preparación de las reglas son dos momentos distintos. Conservamos capturas del [inicio original](plataformas/mac-inicio.png) y de la [compilación 3](plataformas/mac-inicio-3.png).

### Android

| Emulador | Primera apertura tras instalar | Mediana de 3 reinicios con el proceso cerrado | Mediana de 3 retornos con el proceso abierto |
| --- | ---: | ---: | ---: |
| [Android 11](plataformas/arranque-android-11.json) | 1.591 ms | 695 ms | 114 ms |
| [Android 14](plataformas/arranque-android-14.json) | 3.546 ms | 1.195 ms | 211 ms |
| [Android 15](plataformas/arranque-android-15.json) | 2.387 ms | 1.454 ms | 113 ms |

Los tiempos se obtienen con `adb shell am start -W`. Se usa `TotalTime` cuando el sistema lo comunica. Los registros contienen también `WaitTime` y el estado de lanzamiento. Android ejecutaba el APK ARM64 mediante traducción en un emulador x86-64. El resultado no predice cuánto tardará un teléfono físico.

### iPhone

En el [simulador de iPhone 16 Pro con iOS 18.6](plataformas/arranque-iphone.json), la mediana de cinco aperturas de la aplicación distribuida fue de **2.425,7 ms**. La media fue de 2.539,9 ms. [XCTest](../tests/portable/ReleaseTests.swift) midió hasta que el primer fotograma respondía a la interacción con `XCTApplicationLaunchMetric(waitUntilResponsive: true)`. Se había completado una sesión previa. Un iPhone físico puede ofrecer tiempos distintos.

Después de la publicación de 0.2.0 comparamos dos compilaciones de iPhone en modo Release. La 4 prepara las listas de WebKit después de mostrar el inicio, agrupa los cambios del contador y carga la tabla de entidades HTML cuando se abre el lector. Si se solicita una página antes de que estén listas las reglas, la navegación queda en espera.

Cada fila corresponde a un simulador de iPhone 17 Pro ARM64. Medimos cinco aperturas de cada compilación en el mismo Mac y alternamos el orden entre los dos equipos. Las cifras son medianas hasta el primer fotograma que responde a la interacción.

| Simulador | Orden | Compilación 3 | Compilación 4 | Reducción |
| --- | --- | ---: | ---: | ---: |
| [iOS 26.2](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53023150314) | 3 → 4 | 3.886,4 ms | 3.345,7 ms | 13,9 % |
| [iOS 26.5](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53023260193) | 4 → 3 | 3.720,1 ms | 3.169,4 ms | 14,8 % |

Ninguna de las [20 aperturas](plataformas/arranque-iphone-26.json) bajó de 500 ms. La prueba de navegación local de la compilación 4 verificó las 102.353 reglas de WebKit, la pausa por sitio, el lector, las pestañas, los favoritos, el historial y la reproducción de vídeo. Los resultados del simulador no permiten estimar el tiempo en un teléfono físico.

Para conocer el efecto del simulador medimos también una [aplicación mínima de UIKit](../tests/ios-launch/Control.swift) con un campo de texto. XCTest escribió en él antes de tomar las muestras. En cada equipo se usó el mismo simulador para las dos aplicaciones, con cinco aperturas de cada una en modo Release.

| Simulador | Orden | Mediana del control | Mediana de Mochi 0.2.0 (4) |
| --- | --- | ---: | ---: |
| [iOS 26.2](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53028838452) | Control → Mochi | 3.802,4 ms | 3.512,9 ms |
| [iOS 26.5](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53027484295) | Mochi → Control | 2.613,7 ms | 3.395,5 ms |

La menor de las [diez mediciones del control](plataformas/control-iphone-26.json) fue de 2.506,9 ms. El orden de las medianas cambió de un equipo a otro, así que no restamos un supuesto tiempo fijo del sistema. Para comprobar el objetivo de 500 ms en un iPhone hace falta medir en el dispositivo.

En iOS 26.2 también verificamos la variante Release con [dos orígenes locales](../tests/portable/graphics.html). Canvas devolvió lecturas estables, los recortes coincidieron con la imagen completa y el patrón se mantuvo al recargar la página. Al cambiar el origen del dibujo, el patrón cambió. Esta prueba cubre Canvas 2D y deja fuera otras técnicas de identificación.

Las cifras entre sistemas operativos miden hitos distintos. Consulta el método de cada plataforma antes de compararlas con el objetivo de 500 ms.

## Diferencias entre plataformas

- **WebKit** recibió 102.353 reglas declarativas de dominios y rutas seleccionadas. El panel muestra el tamaño del conjunto preparado. **Android y Windows** cargaron 118.839 reglas en el filtro de Blood. Los contadores corresponden a solicitudes individuales. En Android se solicitó dos veces el mismo anuncio y una vez el píxel de seguimiento. El panel marcó dos intentos de publicidad y uno de rastreo. El servidor solo recibió el anuncio y el píxel al pausar el filtro.
- **YouTube y Twitch** se probaron en [Windows](PRUEBAS.md) en sesiones independientes de las comprobaciones locales. En las series finales se observaron cinco vídeos seguidos y diez directos sin señales publicitarias visibles durante las muestras. En el [simulador de iPhone](PRUEBAS.md#vídeo-en-el-simulador-de-iphone) se confirmaron los diez directos de Twitch. YouTube solicitó una verificación en el primer vídeo. Las pruebas de vídeo de Mac, Android y Linux usan un servidor local. Los servicios reales pueden variar según región, cuenta y momento.
- Se [compilaron las bibliotecas del **núcleo común**](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52903768638) y pasaron las 36 pruebas tanto en máquina virtual como en código nativo. Las pruebas de integración comprueban 80 decisiones sobre publicidad y reproducción, las 2.231 entidades de Blink, 300 entradas HTML malformadas y el aislamiento de los contadores entre pestañas.

## Capturas de las sesiones

<p align="center">
  <img src="plataformas/linux-inicio.png" width="48%" alt="Inicio de Mochi en Linux">
  <img src="plataformas/linux-proteccion.png" width="48%" alt="Protección en Linux">
</p>
<p align="center">
  <img src="plataformas/android-video.png" width="23%" alt="Patrón local de vídeo reproducido en Android">
  <img src="plataformas/android-proteccion.png" width="23%" alt="Contadores del anuncio y el rastreador de prueba">
  <img src="plataformas/iphone-proteccion.png" width="23%" alt="Reglas de WebKit en iPhone">
  <img src="plataformas/iphone-lectura.png" width="23%" alt="Lector de artículos en iPhone">
</p>

[Volver al inicio](../README.md) · [Arquitectura](PORTING.md) · [Vídeo en Windows y iPhone](PRUEBAS.md)

<details>
<summary>Descargas de la publicación inicial del 31 de diciembre de 2026</summary>

Esta edición precede al cambio de Twitch. Para actualizar, usa los [paquetes de preview 6](../README.md#elige-tu-plataforma).

- [Mochi-0.2.0-macOS-universal.zip](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-macOS-universal.zip)
- [Mochi-0.2.0-Xcode.zip](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-Xcode.zip)
- [Mochi-0.2.0-iPhone-simulator-arm64.zip](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-iPhone-simulator-arm64.zip)
- [Mochi-0.2.0-android-arm64.apk](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-android-arm64.apk)
- [mochi-browser_0.2.0_amd64.deb](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/mochi-browser_0.2.0_amd64.deb)
- [Mochi-0.2.0-linux-amd64.tar.gz](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-linux-amd64.tar.gz)
- [mochi-browser_0.2.0_arm64.deb](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/mochi-browser_0.2.0_arm64.deb)
- [Mochi-0.2.0-linux-arm64.tar.gz](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-linux-arm64.tar.gz)
- [Mochi-0.1.0-windows-x64.zip](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.1.0-windows-x64.zip)
- [SHA256SUMS.txt](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/SHA256SUMS.txt)

</details>
