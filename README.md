# Mochi Browser

Navegador experimental de tema rosa con pestañas, lector de artículos y protección por sitio. El núcleo en [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28) gestiona direcciones, búsquedas, sesiones, favoritos y otras preferencias. El [port de Chromium](docs/PORTING.md) es parcial. Cada aplicación usa el motor web de su plataforma para mostrar las páginas.

**[Descargar Mochi 0.2.0](https://github.com/donttellmeimcute/mochi-browser/releases/tag/v0.2.0)** · [Pruebas y tiempos de arranque](docs/PLATAFORMAS.md) · [Código y licencias](THIRD_PARTY.md)

<p align="center">
  <img src="docs/plataformas/mac-inicio-3.png" width="68%" alt="Primera pestaña de Mochi en un Mac Intel con los accesos a YouTube, Twitch, Wikipedia y privacidad">
  <img src="docs/plataformas/iphone-inicio.png" width="21%" alt="La misma página de inicio en el simulador de iPhone">
</p>

## Elige tu plataforma

| Equipo | Descarga | Primer paso |
| --- | --- | --- |
| MacBook y otros Mac · macOS 15+ | [Aplicación universal](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-macOS-universal.zip) | Extrae `Mochi.app`. Incluye Intel y Apple Silicon. La firma es ad hoc y la aplicación no está notarizada. Si macOS impide abrirla, usa el [proyecto de Xcode](platforms/apple/README.md) con tu firma. |
| iPhone · iOS 17.4+ | [Proyecto de Xcode con bibliotecas](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-Xcode.zip) | En un Mac abre `Mochi.xcodeproj`, selecciona `MochiPhone` y tu dispositivo, y configura tu equipo de desarrollo y un identificador único. [Guía de firma e instalación](platforms/apple/README.md). |
| Simulador de iPhone · Apple Silicon | [Aplicación para Simulator](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-iPhone-simulator-arm64.zip) | Arrastra la aplicación extraída a un iPhone simulado en Xcode. Este archivo funciona solo en el simulador. |
| Android 9+ · ARM64 | [APK de prueba](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-android-arm64.apk) | Abre el APK en el teléfono. Utiliza una firma temporal. Otra compilación puede exigir desinstalar la anterior y perder sus datos. [Guía de Android](platforms/android/README.md). |
| Linux x86-64 | [Paquete .deb](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/mochi-browser_0.2.0_amd64.deb) · [Tarball](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-linux-amd64.tar.gz) | Probado en Ubuntu 24.04. Requiere GTK 3, WebKitGTK 4.1 y Python. [Instalación](platforms/linux/README.md). |
| Linux ARM64 | [Paquete .deb](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/mochi-browser_0.2.0_arm64.deb) · [Tarball](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-linux-arm64.tar.gz) | En la carpeta del .deb ejecuta `sudo apt install ./mochi-browser_0.2.0_arm64.deb`. [Dependencias y otras distribuciones](platforms/linux/README.md). |
| Windows x64 · 0.1.0 | [Versión portátil original](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.1.0-windows-x64.zip) | Extrae el ZIP completo y abre `Mochi.exe`. Requiere .NET Framework 4.8 y WebView2. [Guía de Windows](docs/WINDOWS.md). |

La publicación es preliminar. No hay una versión en App Store, TestFlight ni Google Play. Para [verificar la descarga](docs/PLATAFORMAS.md#comprobar-la-descarga), compara su suma SHA-256 con la de [SHA256SUMS.txt](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/SHA256SUMS.txt).

## Protección y reproducción

Pulsa el escudo para cambiar el filtrado general, crear una excepción para el sitio actual o ajustar la variación gráfica. La navegación espera a que las reglas estén listas. En la primera apertura, preparar las listas puede tomar unos segundos.

- Android y Windows filtran **anuncios y rastreadores** con 118.839 reglas locales de Blood. Mac, iPhone y Linux usan 102.353 reglas compatibles con WebKit. En WebKit, la cifra indica reglas preparadas. En Android y Windows, el panel también cuenta solicitudes bloqueadas.
- Para reproducir **vídeos**, el nivel estándar conserva las rutas conocidas de reproducción. El nivel agresivo también examina más recursos del propio sitio. Si un reproductor falla, pausa el filtrado del dominio desde el escudo. Un sitio puede detectar el bloqueo y un vídeo puede incluir publicidad dentro de la transmisión.
- Para variar la **huella gráfica** por sitio y sesión, Mochi modifica algunas lecturas de Canvas y el orden de las extensiones WebGL. Puede alterar imágenes exportadas. No anonimiza la conexión.
- El **historial de Mochi** dura la sesión y se conserva en memoria. Se conservan favoritos, buscador y preferencias. El almacenamiento de las páginas depende del motor. En Android, WebView puede conservar archivos en disco. Las listas incluidas son locales y se actualizan al instalar otra compilación.

<p align="center">
  <img src="docs/plataformas/android-inicio.png" width="23%" alt="Inicio de Mochi en Android">
  <img src="docs/plataformas/android-proteccion.png" width="23%" alt="Bloqueos y controles por sitio en Android">
  <img src="docs/plataformas/iphone-lectura.png" width="23%" alt="Modo de lectura en el simulador de iPhone">
</p>

## Qué se ha probado

Los [escenarios locales](tests/portable/README.md) abren la aplicación, filtran un anuncio y un píxel de prueba y verifican que se siga reproduciendo vídeo. El [ensayo de un directo HLS](docs/PLATAFORMAS.md#directo-hls-local) comprobó el avance del vídeo, la actualización de la lista y la recepción de varios segmentos en Mac, iPhone, Android, Linux y Windows. En Linux funcionó el reproductor de la página con HLS.js. La carga nativa de una lista `.m3u8` falló en las dos arquitecturas.

En [Windows](docs/PRUEBAS.md) terminaron cinco vídeos seguidos de YouTube y se reprodujeron diez directos de Twitch. En el [simulador de iPhone](docs/PRUEBAS.md#vídeo-en-el-simulador-de-iphone) se verificaron los diez directos en la última serie. YouTube pidió una verificación en el primer vídeo, por lo que esa serie quedó pendiente en iPhone. En las reproducciones verificadas no se observaron señales visibles de publicidad. El resultado puede cambiar según la sesión, la región y la forma en que se inserten los anuncios.

[Capturas, mediciones y ejecuciones de prueba](docs/PLATAFORMAS.md) · [Inicio en Linux](docs/plataformas/linux-inicio.png) · [Inicio en Windows](docs/inicio.png)

## Compilar desde las fuentes

```bash
git clone https://github.com/donttellmeimcute/mochi-browser.git
cd mochi-browser
```

Cada guía incluye los comandos para compilar y probar su cliente. El código de referencia de Chromium está separado y las pruebas locales incluyen los datos necesarios.

| Código | Función |
| --- | --- |
| [src](src/) | Núcleo Blood, API nativa, URL, sesiones, reglas y lector |
| [platforms/apple](platforms/apple/README.md) | SwiftUI y WKWebView para Mac y iPhone |
| [platforms/android](platforms/android/README.md) | Java, JNI y Android System WebView |
| [platforms/linux](platforms/linux/README.md) | PyGObject, GTK 3 y WebKitGTK |
| [desktop](docs/WINDOWS.md) | WinForms, WebView2 y scripts de protección compartidos |
| [Flujos manuales](.github/workflows/) | Compilación y pruebas en GitHub Actions |

Mochi es un proyecto independiente. Los nombres de Chromium, Brave, YouTube y Twitch identifican referencias técnicas y servicios web. Consulta los [avisos de terceros](THIRD_PARTY.md) y la [licencia](LICENSE).
