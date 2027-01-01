# Mochi 0.2.0 preview 7

[Instalador para Windows x64](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0-preview.7/Mochi-0.1.3-windows-x64.msi) · [Todas las descargas](../README.md#elige-tu-plataforma) · [Verificar SHA-256](PLATAFORMAS.md#comprobar-la-descarga)

El instalador de **Windows 0.1.3** muestra la casilla para crear el acceso del escritorio desde el primer momento. En 0.1.2 la ilustración podía taparla hasta que se pulsaba Tab. Para actualizar, cierra Mochi y abre el nuevo MSI. [Cómo instalar y actualizar](WINDOWS.md#instalar-y-actualizar).

Las descargas públicas de los demás sistemas conservan los archivos de preview 6. Para iPhone también se distribuyó la [beta privada 0.2.0 (6) en TestFlight](../platforms/apple/README.md#beta-privada-de-iphone). La descarga del simulador solo se ejecuta en un Mac con Apple Silicon.

Las pruebas de vídeo se hicieron el 31 de diciembre de 2026 en UTC. Las mediciones de Windows 0.1.3 son del 1 de enero de 2027 en UTC.

## Twitch

Abre el canal y comprueba **Bloquear anuncios** y **Filtrar en este sitio** en el escudo de Windows. Recarga si cambiaste la protección. Los números del escudo indican solicitudes bloqueadas. Un anuncio puede llegar junto con el directo aunque el contador aumente.

Si el reproductor muestra «Anuncio (0:17)», una cuenta atrás reconocible o un control publicitario, Mochi silencia y cubre el vídeo. Cuando Twitch mantiene una [imagen secundaria del directo](https://help.twitch.tv/s/article/picture-by-picture-ads?language=es) sobre el chat, Mochi intenta ampliarla sin sonido. Esto requiere un reproductor compatible y que la imagen secundaria siga avanzando. Si no está disponible verás la espera. **Mostrar reproductor** retira la protección para esa pausa. Al volver al directo se restaura el estado de sonido anterior.

| Espera | Imagen secundaria disponible | Regreso al directo |
| --- | --- | --- |
| ![Cuenta atrás de 17 segundos](pruebas/twitch-pausa.png) | ![Señal de prueba ampliada sin audio](pruebas/twitch-secundario.png) | ![Señal original después de la prueba](pruebas/twitch-directo.png) |

Las imágenes muestran una prueba local con barras de color. Mochi deja avanzar el reproductor. Si el servidor solo envía publicidad en esos segundos, se mantiene la espera y puede continuar la descarga de los segmentos. Un anuncio sin rótulo identificable puede verse u oírse. La protección depende del documento principal del reproductor y puede variar en ventanas flotantes, marcos o reproductores nativos. Un sitio puede detectar el filtro.

### Qué pasó durante las emisiones

En Windows se usó una sola pestaña privada por serie, sin iniciar sesión, con el filtro estándar y la variación gráfica activados. Se silenció la salida del controlador de prueba. El diagnóstico comprobó por separado la propiedad de silencio del vídeo y del audio de la página. Las pruebas no cambiaron el volumen del equipo.

| Observación en vivo | Tiempo de vídeo | Muestras | Solicitudes de publicidad y rastreo bloqueadas | Señales de anuncio detectadas |
| --- | ---: | ---: | ---: | ---: |
| [0.1.1, diez canales](pruebas/twitch-011.json) | 561,48 s | 581 | 40 y 99 | 0 |
| [0.1.2, diez canales en serie](pruebas/twitch-012.json) | 607,03 s | 630 | 40 y 109 | 0 |
| [0.1.2, diez minutos adicionales en el primer canal](pruebas/twitch-largo-012.json) | 610,87 s | 607 | 4 y 19 | 0 |

Los diez reproductores de la serie de 0.1.2 alcanzaron 1280 × 720 y al menos un minuto de vídeo. El último canal registró cuatro muestras de pausa y cuatro con falta de datos. Se recuperó sin recargar. El intervalo máximo entre muestras fue de 3,436 s. En la observación larga no hubo muestras de pausa ni falta de datos después de comenzar el avance. No se activó la cubierta por error. **En estas sesiones no hubo una pausa publicitaria real identificable que permitiera comprobar su cobertura.**

### Qué se probó mediante simulación

Al terminar la observación de cada canal se añadió «Anuncio (0:17)» al reproductor real con la compilación de prueba. Los diez reproductores se cubrieron y silenciaron. El reloj siguió avanzando, con 694 fotogramas adicionales en conjunto. Se recuperó el estado de sonido original de los diez. La mediana hasta la primera muestra protegida fue de 135 ms, con un intervalo de 120 a 362 ms que incluye el sondeo.

En una primera serie de 606 segundos, un diálogo del sitio impidió validar el centro en el último canal. Se mejoró la medición para comprobar el área visible en cinco puntos sin cerrar diálogos. En la repetición completa de diez canales y diez muestras por simulación, la cubierta estuvo en primer plano en 490 de los 500 puntos. En los otros diez se verificó que el diálogo no contenía medios ni controles de anuncios y que la cubierta seguía entre el diálogo y el vídeo.

El [ensayo local](pruebas/twitch-pausa-local.json) verificó 41 condiciones en Windows, Mac y el simulador de iPhone. Se probaron rótulos en español e inglés, tres anuncios consecutivos, el cambio de vídeo, la pérdida de la imagen secundaria, el sonido silenciado desde el inicio y la navegación a otro canal. También se probó la pausa local en Android y Linux. La compilación pública no incluye la función de insertar rótulos. [Protocolo y comandos](PRUEBAS.md#revisión-012-para-windows).

## YouTube

En [Windows 0.1.2](pruebas/youtube-012.json) y en la [serie anterior](pruebas/youtube-011.json) se completaron los cinco vídeos en una pestaña por sesión. La última serie sumó 301,905 segundos y 1.019 observaciones. Se bloquearon 29 solicitudes publicitarias. Se registraron cero señales de anuncios y cero avisos de bloqueo. Estos resultados no permiten concluir que se hayan evitado 29 anuncios. El [ensayo anterior en el simulador de iPhone](PRUEBAS.md#vídeo-en-el-simulador-de-iphone) quedó limitado por la verificación de YouTube.

## Vídeo protegido

- **Android** permite consultar el nivel local en **Ajustes → Vídeo protegido**. Solo una página HTTPS activa puede solicitar el permiso para su propio origen. Puedes denegarlo. Los tres emuladores declararon L3 pendiente de preparación. No se verificó L1 en hardware físico. [Detalles de Android](../platforms/android/README.md#vídeo-protegido).
- **Linux** permite activar **Protección → Vídeo protegido → Permitir y recargar** por origen HTTPS. WebKitGTK debe admitir el módulo. El navegador probado en Ubuntu no expuso la API web necesaria. [Alcance del permiso](../platforms/linux/README.md#vídeo-protegido-opcional).
- **Windows, Mac y simulador de iPhone** dependen del motor instalado. WebView2 aceptó una consulta de compatibilidad Widevine normal. WKWebView no la ofreció. Ninguno aceptó la configuración de vídeo `HW_SECURE_ALL`. [Consultas web](pruebas/eme-011.json), repetidas con el mismo resultado en la revisión actual.

La consulta web no pidió licencias, identificadores distintivos ni estado persistente. No se reprodujo un título cifrado de un servicio de suscripción. El nivel local de [MediaDrm](https://developer.android.com/reference/android/media/MediaDrm) y la disponibilidad de [Widevine](https://developers.google.com/widevine/drm/overview) en una página son mediciones distintas. Mochi no distribuye el módulo de descifrado ni modifica la certificación del equipo.

## Inicio

| Sistema | Primera apertura | Reaperturas | Hito observado |
| --- | ---: | ---: | --- |
| Windows 0.1.3 · MSI en GitHub Actions | 518 ms | 200 ms | Inicio dibujado y buscador interactivo |
| Windows 0.1.3 · ZIP en el equipo local | 4.567 ms | 219 ms | Inicio dibujado y buscador interactivo |
| Windows 0.1.2 · compilación local | 1.824 ms | 518 ms | Inicio dibujado y buscador interactivo |
| Mac Apple Silicon | 1.598 ms | 317 ms | Primera ventana |
| Mac Intel | 1.672 ms | 400 ms | Primera ventana |
| Ubuntu 24.04 x86-64 | 195 ms | 202 ms | Primer dibujo de GTK |
| Ubuntu 24.04 ARM64 | 246 ms | 226 ms | Primer dibujo de GTK |
| Android 11 emulado | 1.818 ms | 858 ms | Proceso nuevo, 216 ms al volver al proceso abierto |
| Android 14 emulado | 2.359 ms | 1.007 ms | Proceso nuevo, 120 ms al volver al proceso abierto |
| Android 15 emulado | 3.312 ms | 1.275 ms | Proceso nuevo, 208 ms al volver al proceso abierto |

La columna de reaperturas indica la mediana. Cada muestra inicia otro proceso. En la [serie de Windows 0.1.3](pruebas/inicio-windows-013.json), las diez reaperturas con el MSI y las veinte del ZIP tardaron menos de 500 ms. **La primera apertura superó el objetivo en ambos equipos.** La primera vez que se ejecutó el ZIP extraído, transcurrieron 2.074 ms hasta entrar en `Main`. El MSI y el ZIP contienen el mismo ejecutable y se midieron en equipos distintos. La diferencia entre tiempos no se puede atribuir al formato de distribución.

En la [serie de Windows 0.1.2](pruebas/inicio-012.json), 8 de las 20 aperturas tardaron menos de 500 ms. En otra prueba alternando ejecutables, la mediana de doce reaperturas bajó de 568,3 ms en 0.1.1 a 510,2 ms en 0.1.2. Esas dos pruebas usaron ejecutables compilados localmente. Las sesiones de vídeo usan la compilación de diagnóstico con los mismos scripts incorporados.

Las siete reaperturas de Mac quedaron por debajo de 500 ms en cada arquitectura. En Ubuntu las reglas tardaron 3.322 y 3.611 ms en estar listas la primera vez. En el simulador de iPhone la mediana de cinco mediciones de XCTest fue de 3.139 ms hasta el primer fotograma interactivo. Los equipos y los hitos difieren. Ningún tiempo incluye cargar una página externa. [Muestras de las demás plataformas](pruebas/inicio-preview-6.json).

## Compilaciones verificadas

- La [prueba del MSI 0.1.3](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53059408476) comprobó que los 90 archivos instalados coincidían con los del ZIP. Probó una instalación limpia, la actualización desde el MSI 0.1.2 publicado y desde un paquete de ensayo, el acceso de Inicio, la opción del escritorio, el rechazo de una versión anterior, la reparación de una lista y la conservación de preferencias al desinstalar.
- [Mac Apple Silicon e iPhone](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53051926093) y [Mac Intel](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53053086866) probaron el paquete universal y el proyecto. El ZIP de macOS tiene firma local y carece de notarización. La [prueba de iPhone en Xcode](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53051938847) completó dos pruebas de interfaz y arranque. El proyecto público requiere configurar la firma para un teléfono.
- [Android ARM64](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53051893653) usó el mismo APK en Android 11, 14 y 15. Para Android 15 se repitió la preparación del emulador. Pasaron 57 comprobaciones de permisos de vídeo y 72 de inicio de documento. En WebView 83 la protección gráfica empieza más tarde y puede ser parcial.
- [Ubuntu en dos arquitecturas](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53051908766) y [prueba de instalación de los dos .deb](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53052542660) comprobaron la revisión 0.2.0-2. La biblioteca y los recursos coinciden con los paquetes portátiles respectivos.

[Arquitectura y límites](PORTING.md) · [Guía de Windows](WINDOWS.md) · [Pruebas de la primera publicación](PLATAFORMAS.md)
