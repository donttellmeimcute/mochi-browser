# Pruebas de Mochi 0.2.0

31 de diciembre de 2026, UTC. Esta página recoge las compilaciones que originan los archivos de [GitHub Releases](https://github.com/donttellmeimcute/mochi-browser/releases/tag/v0.2.0). Los registros de tiempo se conservan junto a las capturas. Los enlaces de la tabla de resultados llevan a las ejecuciones de GitHub Actions. Las pruebas de Windows 0.1.0 tienen un [informe independiente](PRUEBAS.md).

## Comprobar la descarga

Descarga [SHA256SUMS.txt](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/SHA256SUMS.txt) y el archivo que corresponda a tu equipo. En la carpeta de descargas ejecuta el comando de tu sistema. Compara los 64 caracteres del resultado con la línea del mismo nombre en el manifiesto. Si difieren, descarta el archivo. La coincidencia permite detectar cambios en la descarga. La suma del archivo no sustituye la firma de una aplicación.

| Sistema | Ejemplo para un archivo |
| --- | --- |
| Mac | `shasum -a 256 Mochi-0.2.0-macOS-universal.zip` |
| Proyecto de iPhone en Mac | `shasum -a 256 Mochi-0.2.0-Xcode.zip` |
| APK descargado en Linux | `sha256sum Mochi-0.2.0-android-arm64.apk` |
| Linux | `sha256sum "mochi-browser_0.2.0_$(dpkg --print-architecture).deb"` |
| Windows PowerShell | `Get-FileHash .\Mochi-0.1.0-windows-x64.zip -Algorithm SHA256` |

## Qué comprobamos

El [servidor de prueba](../tests/portable/fixture.py) solo escucha en la interfaz local. La sesión abre una página, comprueba el script normal, bloquea un script de publicidad y un píxel de seguimiento, y deja pasar ambos al pausar el filtro del sitio. Al volver a activarlo se espera que ambos recursos vuelvan a quedar bloqueados. Las pruebas también recorren el lector, el historial y los favoritos.

Para comprobar el vídeo usamos un [patrón de dos segundos](../tests/portable/README.md). Se exige que el reloj avance más de 0,5 segundos, que la resolución decodificada sea de 160 × 90 y que haya píxeles rojos y verdes en el fotograma. El script de control debe seguir funcionando al mismo tiempo. La prueba no cubre transmisiones en directo, publicidad insertada en el servidor ni contenido protegido por DRM.

| Plataforma | Paquete y entorno | Resultado |
| --- | --- | --- |
| [Linux x86-64 y ARM64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52910039330) | Ubuntu 24.04, archivos del .deb extraídos en un directorio temporal, WebKitGTK con Xvfb | Pestañas, reglas, caché, pausa por sitio, lector, restauración, navegación y vídeo. En cada arquitectura la biblioteca y los recursos de la versión portátil coinciden con los del .deb. |
| [Instalación de Linux](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52913059190) | Paquetes instalados con APT en equipos temporales y versiones portátiles tras quitar el .deb | Se comprobó la entrada del menú de aplicaciones, se abrió una URL de prueba desde cada lanzador y se verificó la reproducción desde la instalación. |
| [Mac con Apple Silicon](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52911236393) | Aplicación universal extraída del ZIP y pruebas de interfaz desde el proyecto descomprimido | Firma ad hoc verificada, apertura del binario de distribución, navegación, reglas y vídeo. |
| [Mac Intel](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52912886991) | Mac x86-64 con los mismos ZIP de aplicación y Xcode | Se comprobó la suma del ZIP universal, el arranque y la sesión WebKit. |
| [iPhone](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52911236393) | Simulador de iPhone 16 Pro ARM64 y compilación para dispositivo físico | Navegación, filtrado y vídeo en simulador. El código para teléfono físico compiló en Xcode sin firma de distribución. No se instaló en un iPhone real. |
| [Android](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52911634616) | El mismo APK ARM64 firmado para pruebas, emuladores x86-64 de Android 11, 14 y 15 con traducción ARM64 | Instalación, Intro, botón Ir, bloqueo y pausa, contadores tras dos recargas, vídeo, lector y reinicio. Los favoritos persistieron y el historial quedó vacío tras cerrar el proceso. |

En Apple la sesión de navegación completa usa una compilación de depuración y un perfil temporal. Una [segunda prueba de interfaz en iPhone](https://github.com/donttellmeimcute/mochi-browser/actions/runs/52912551812) usó la aplicación de distribución extraída del ZIP del simulador. XCTest escribió una dirección en la barra de inicio, pulsó Ir, comprobó que WebKit mostrara «Filtro activo» y abrió los interruptores de protección. La distribución no incluye el controlador de pruebas. Los archivos de Xcode se extrajeron en otra carpeta con espacios en el nombre. La compilación para iPhone se repitió allí sin descargar Blood.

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

### Android

| Emulador | Primera apertura tras instalar | Mediana de 3 reinicios con el proceso cerrado | Mediana de 3 retornos con el proceso abierto |
| --- | ---: | ---: | ---: |
| [Android 11](plataformas/arranque-android-11.json) | 1.591 ms | 695 ms | 114 ms |
| [Android 14](plataformas/arranque-android-14.json) | 3.546 ms | 1.195 ms | 211 ms |
| [Android 15](plataformas/arranque-android-15.json) | 2.387 ms | 1.454 ms | 113 ms |

Los tiempos se obtienen con `adb shell am start -W`. Se usa `TotalTime` cuando el sistema lo comunica. Los registros contienen también `WaitTime` y el estado de lanzamiento. Android ejecutaba el APK ARM64 mediante traducción en un emulador x86-64. El resultado no predice cuánto tardará un teléfono físico.

### iPhone

En el [simulador de iPhone 16 Pro con iOS 18.6](plataformas/arranque-iphone.json), la mediana de cinco aperturas de la aplicación distribuida fue de **2.425,7 ms**. La media fue de 2.539,9 ms. [XCTest](../tests/portable/ReleaseTests.swift) midió hasta que el primer fotograma respondía a la interacción con `XCTApplicationLaunchMetric(waitUntilResponsive: true)`. Se había completado una sesión previa. Un iPhone físico puede ofrecer tiempos distintos.

El objetivo de 500 ms se cumplió en parte de las mediciones. Las cifras no son directamente comparables entre sistemas, dado que las herramientas detectan hitos distintos.

## Diferencias entre plataformas

- **WebKit** recibió 102.353 reglas declarativas de dominios y rutas seleccionadas. El panel muestra el tamaño del conjunto preparado. **Android y Windows** cargaron 118.839 reglas en el filtro de Blood. Los contadores corresponden a solicitudes individuales. En Android se solicitó dos veces el mismo anuncio y una vez el píxel de seguimiento. El panel marcó dos intentos de publicidad y uno de rastreo. El servidor solo recibió el anuncio y el píxel al pausar el filtro.
- **YouTube y Twitch** se probaron en Windows en sesiones independientes de las comprobaciones locales. En las series finales se observaron cinco vídeos seguidos y diez directos, sin señales publicitarias visibles durante las muestras. El informe incluye el primer fallo en YouTube y la pausa breve de Twitch. En las nuevas plataformas se ha comprobado reproducción local con el bloqueo activado. Los servicios reales pueden variar según región, cuenta y momento.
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

[Volver al inicio](../README.md) · [Arquitectura](PORTING.md) · [Pruebas en Windows](PRUEBAS.md)
