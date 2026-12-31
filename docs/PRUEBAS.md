# Protocolo de pruebas de Mochi

**31 de diciembre de 2026, UTC.** Consulta el [informe de Windows 0.1.2 para abrir sin conexión](resultados.html), la [comparación en el simulador de iPhone](#vídeo-en-el-simulador-de-iphone) y los [registros de cada serie](pruebas/).

En Windows x64 se usaron perfiles InPrivate de prueba, sin iniciar sesión, con el filtro estándar y la variación gráfica activos. Se silenció únicamente la pestaña de pruebas. Cada serie conservó el mismo proceso, controlador WebView2 y pestaña de principio a fin. Una serie nueva usa su propio perfil.

## Revisión 0.1.2 para Windows

La [serie actual](ACTUALIZACION.md#twitch) separa las señales reales del reproductor de los rótulos añadidos en pruebas. Los [datos de Twitch](pruebas/twitch-012.json) contienen la sesión de diez canales y las simulaciones posteriores. Los [datos de YouTube](pruebas/youtube-012.json) recogen los cinco vídeos reproducidos en una pestaña. Las [mediciones de inicio](pruebas/inicio-012.json) incluyen una serie de veinte aperturas y una comparación alternando los ejecutables.

Para repetir las pruebas con sitios públicos usa una compilación de diagnóstico en un equipo con conexión. Cada ejecución guarda informes separados en la carpeta de compilación. Si quieres limitarte a observar la emisión, omite `--simulate-label`.

```powershell
.\tools\desktop.ps1 -QA -Out build/qa
python tests/portable/windows_break.py build/qa/MochiQA.exe
python tests/twitch.py --exe build/qa/MochiQA.exe --count 10 --seconds 60 --simulate-label
python tests/youtube.py build/qa/MochiQA.exe
python tests/startup_release.py --exe out/Mochi/Mochi.exe --runs 20
```

El comando de inicio requiere haber generado la [versión de distribución](WINDOWS.md). Los canales predeterminados pueden no estar emitiendo. El archivo de [pruebas portátiles](../tests/portable/README.md) explica cómo seleccionar canales. El resto de esta página conserva los ensayos anteriores.

## Twitch

Los diez canales de la [serie principal](pruebas/twitch.json) mostraron el contador de directo y permitieron reproducir vídeo. En las diez observaciones finales la resolución era 1280 × 720. Se registraron 324 muestras, 299,84 s de avance acumulado y 0 señales publicitarias visibles. Se bloquearon 40 solicitudes de publicidad y 76 de rastreo.

| Canal | Avance (s) | Muestras | Pausa máx. en muestras | Señales de anuncio | Publicidad bloqueada | Rastreo bloqueado |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CritterVision | 30,37 | 36 | 0 | 0 | 4 | 7 |
| WildlifeCam | 29,94 | 32 | 0 | 0 | 4 | 7 |
| BirdGardensOfNaples | 30,00 | 32 | 0 | 0 | 4 | 8 |
| CaliforniaBirbs | 30,39 | 32 | 0 | 0 | 4 | 8 |
| TheWorldBirdSanctuary | 27,93 | 32 | 2 | 0 | 4 | 8 |
| WolfConservationCenter | 29,82 | 32 | 0 | 0 | 4 | 7 |
| Dalscone | 30,32 | 32 | 0 | 0 | 4 | 8 |
| HootHouseLivestream | 29,81 | 32 | 0 | 0 | 4 | 7 |
| Alveus | 31,21 | 32 | 0 | 0 | 4 | 8 |
| City_Cat_TV | 30,05 | 32 | 0 | 0 | 4 | 8 |

**Pausa breve.** TheWorldBirdSanctuary tuvo dos muestras seguidas sin avance. En una [repetición aparte](pruebas/twitch-repeticion.json) con 120 intervalos se midieron 116,89 s de avance, 3.052 fotogramas y ninguno descartado. El vídeo figuró en pausa en 3 muestras. No se registraron muestras con `readyState < 3` tras comenzar el seguimiento. Volvió a avanzar sin recargar el canal. La causa sigue sin determinarse.

**Criterio de reproducción.** Una vez por segundo se consulta el canal, la visibilidad y resolución del vídeo, el reloj de reproducción, las señales de directo y los indicadores de publicidad. La prueba cuenta el canal con al menos 30 observaciones desde el primer avance, 25 avances superiores a 0,2 s y como máximo 5 muestras consecutivas sin avance. Si hay un salto, se suman como máximo 2 s por intervalo. El tiempo que tarda en abrirse un canal está incluido en `elapsed` y queda fuera del avance de vídeo `seconds`. Los canales desconectados y las grabaciones sin señal de directo no satisfacen el criterio. Los intentos fallidos también se conservan en el registro.

## YouTube

Los cinco vídeos se abrieron consecutivamente navegando a cada dirección de reproducción en la misma pestaña. Cada vídeo debía comenzar, avanzar y emitir `ended` antes de pasar al siguiente. Se comprobó el identificador del vídeo, el estado del reproductor, la visibilidad de espacios y etiquetas publicitarias, avisos de bloqueo y ventanas de consentimiento. Las muestras se solicitan a intervalos de 280 ms más el tiempo necesario para procesar cada una.

En la [primera serie](pruebas/youtube-inicial.json) el cuarto vídeo mostró un estado publicitario al cargar. El ajuste limitó el filtrado a espacios publicitarios identificados y a solicitudes concretas, manteniendo las rutas de reproducción. En la [primera repetición](pruebas/youtube-corregido.json) terminaron los cinco vídeos con 1.047 observaciones y 301,905 s de vídeo. No se observaron estados publicitarios ni avisos. Se bloquearon 29 solicitudes clasificadas como publicidad.

En la [última verificación](pruebas/youtube-final.json) se abrieron de nuevo los mismos cinco vídeos. Los cinco terminaron. El intervalo más largo entre dos observaciones fue inferior a 0,96 s. El detector no registró estados, fotogramas ni rótulos publicitarios ni el aviso sobre la reproducción de tres vídeos. Las 1.079 observaciones abarcaron 301,905 segundos de vídeo.

| Vídeo | Duración (s) | Observaciones | Solicitudes publicitarias bloqueadas |
| --- | ---: | ---: | ---: |
| Me at the zoo | 19,021 | 68 | 7 |
| Surprised Kitty (Original) | 16,721 | 60 | 6 |
| Sneezing Baby Panda | 18,081 | 64 | 5 |
| Talking cat says Oh Long Johnson | 38,901 | 152 | 5 |
| Yosemitebear Mountain Double Rainbow 1-8-10 | 209,181 | 735 | 6 |

Las pruebas de YouTube usaron direcciones de reproducción completas para cada vídeo. No evalúan todos los cambios de página que puede iniciar la reproducción automática de YouTube.

## Vídeo en el simulador de iPhone

Las siguientes sesiones usaron un iPhone 17 Pro simulado con iOS 26.2, Xcode 26.3 y una copia de depuración de Mochi. Cada serie conservó una única pestaña y un almacén temporal de WebKit. Se activaron las listas de publicidad y rastreo, sin excepciones por sitio. Las pruebas se ejecutaron sin iniciar sesión.

En la [primera sesión](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53024035523) con la compilación 3, YouTube solicitó una verificación en el primer vídeo. La serie se detuvo sin reproducción verificable. Los cinco vídeos de Windows siguen siendo una prueba independiente. En Twitch avanzaron los diez reproductores durante un total de 312,66 segundos. El observador no encontró la etiqueta de directo en la página móvil. El [registro inicial](pruebas/iphone-inicial.json) conserva ese resultado.

Repetimos los mismos canales en el mismo orden con la compilación 4. Entre estas pruebas se cambió únicamente el método de observación. El [protocolo](../tests/portable/README.md) comprueba la duración indefinida, la ventana de reproducción y la hora de emisión, además de las señales visibles y los fotogramas.

| Serie | Directos verificados | Qué se observó |
| --- | ---: | --- |
| [30 segundos desde el primer avance](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53027844549) | 9 de 10 | Avanzaron los diez. En CritterVision, el [registro de vídeo](pruebas/iphone-twitch-30s.json) muestra una sola actualización de la ventana de reproducción. |
| [30 segundos después de confirmar la emisión](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53030690230) | 8 de 10 | [CritterVision](pruebas/iphone-twitch.json) llegó al límite inicial de tiempo al aparecer el reproductor. TheWorldBirdSanctuary avanzó 30,38 s tras la confirmación, pero solo se observó una actualización del contador de fotogramas. |
| [Espera separada para abrir la página y el reproductor](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53032905798) | **10 de 10** | En los [diez registros](pruebas/iphone-twitch-final.json) hay al menos 30 segundos de avance tras la confirmación, ocho actualizaciones del contador de fotogramas y diez señales posteriores de directo por canal como mínimo. |

La última serie acumuló **388,94 segundos** de vídeo. De ellos, **303,28 segundos** transcurrieron después de confirmar las emisiones. Las 460 muestras del reproductor no mostraron rótulos publicitarios ni avisos del bloqueador. Los diez canales se abrieron seguidos en la misma pestaña, sin recargar ni adelantar el vídeo. Se registró una pausa de 0,92 segundos en CaliforniaBirbs y ningún salto del reloj del vídeo.

Desde la orden de abrir cada canal hasta detectar que el vídeo avanzaba pasaron entre 6,05 y 24,30 segundos, con una mediana de 9,52 segundos. El primer canal, CritterVision, tardó 21,51 segundos en mostrar el reproductor y 24,30 segundos en registrar avance. Esos tiempos incluyen la carga del sitio y el propio muestreo. Los tiempos de inicio de la aplicación se miden [por separado](PLATAFORMAS.md).

Los resultados del simulador no acreditan el rendimiento de un teléfono físico. Los anuncios integrados en la señal pueden carecer de indicadores visibles. La prueba tampoco permite deducir cuántos anuncios habría recibido esta sesión sin filtros.

Después de estas sesiones ampliamos las [pruebas sin conexión del observador](../tests/ios-media/test-probe.cjs) para detectar el aviso de que el reproductor se bloqueará después de tres vídeos. Cubren variantes en español e inglés y cuadros de diálogo visibles al final de una página larga. El observador se limita a registrar la categoría y detener la serie si hay un aviso. YouTube sigue sin verificarse en iPhone.

### Anuncios y avisos en el reproductor local de iPhone

Ejecutamos [cuatro casos en WebKit](https://github.com/donttellmeimcute/mochi-browser/actions/runs/53036578238/job/164225599430) con iOS 26.2. El servidor de prueba recibió las siguientes peticiones. Cada lectura parcial del MP4 devolvió el código HTTP 206.

| Caso simulado | Script normal | Lecturas del vídeo | Script de anuncio | Píxel de rastreo |
| --- | ---: | ---: | ---: | ---: |
| Vídeo y anuncio con el mismo identificador | 1 | 2 | 0 | 0 |
| Respuesta de otro vídeo | 1 | 2 | 0 | 0 |
| Respuesta con inicio de sesión obligatorio | 1 | 2 | 0 | 0 |
| Anuncio de pantalla de Twitch | 1 | 2 | 0 | 0 |

En los cuatro casos, el vídeo MP4 mostró el patrón de color esperado. La [prueba del filtro de página](../tests/ios-media/local.js) también comprobó que se conservaran los datos de subtítulos y reproducción. Solo se vaciaron las listas de anuncios cuando coincidían el identificador y el estado reproducible. Los mensajes de prueba siguieron visibles y el observador distinguió el aviso de tres vídeos de una pausa publicitaria. Todos los recursos se sirvieron desde el equipo de pruebas.

## Tiempo de inicio

Se midió el [ejecutable distribuido](pruebas/inicio-publicado.json) con la opción `--medir-inicio`. El primer arranque después de compilar tardó **2.212,09 ms** y de ellos 1.583,86 ms transcurrieron antes de la entrada en la función principal. En las nueve aperturas siguientes se registraron entre **254,93 y 283,39 ms**, con mediana de **261,25 ms**. Nueve de diez quedaron por debajo de 500 ms. No se alcanzó ese objetivo de forma universal. La mediana al incluir la primera apertura fue 262,77 ms.

El SHA-256 de `Mochi.exe` medido es `5b5b1124ccf53a5dc268785b66bfb06139081c7e947b705210381fa2258f640c`. La opción de medida emite tres contadores en la salida estándar y termina sin navegar.

**Comprobación del ZIP bajo carga.** Al abrir el [ejecutable recién extraído](pruebas/inicio-descomprimido.json) en otra ruta mientras se compilaban las fuentes, se midieron 1.647,42 ms, 580,63 ms y 352,49 ms. Una de esas tres aperturas quedó por debajo de 500 ms. Es una serie aparte, en condiciones diferentes. Incluso una reapertura puede superar el objetivo.

Se utilizó el contador monotónico de Windows desde antes de crear el proceso. El resultado `interactive` se toma tras el primer dibujo de la ventana, con búsqueda y barra de direcciones disponibles y las listas cargadas. La ventana inicial funciona sin arrancar WebView2. El tiempo de la primera navegación depende además del motor y de la red. No se mantuvo un proceso de Mochi residente entre aperturas.

La [medición instrumentada](pruebas/inicio.json) también comprobó que se podía escribir, abrir otra pestaña y enviar una dirección válida al núcleo. Esa comprobación posterior se registra como `verified`. En esta serie adicional la primera apertura tardó 1.817,96 ms y la mediana de las nueve siguientes fue de 267,64 ms.

## Pruebas locales

| Comprobación | Resultado |
| --- | --- |
| Blood 0.0.28 | 36 pruebas en la máquina virtual y las mismas 36 en código nativo, todas superadas. |
| URL | 4.238 casos seleccionados de Web Platform Tests. Incluyen 987 de análisis, 284 de modificación, 261 de conversión de dominios, 2.675 y 20 de los conjuntos IDNA, 3 exclusivos de JavaScript tras conversión a USVString y 8 de codificación UTF-8. |
| Parámetros | 8 casos de ordenación del árbol de Chromium más 1.000 operaciones generadas con semilla fija. |
| DLL nativa | 118.839 entradas de reglas reconocidas, 80 decisiones de vídeo y publicidad en cuatro modos, 2.231 referencias HTML y 300 entradas de marcado malformado. Se contrastaron los datos de la interfaz y de preferencias con la ruta JSON. |
| [Escritorio y WebView2](pruebas/escritorio.json) | Pestañas, lectura, botones, desplazamiento, preferencias, favoritos, navegación, excepciones, control por sitio, cambio de huella y reinicio. Se verificó que la cookie y el almacenamiento de prueba no reaparecieran en el siguiente proceso. |
| Controles de vídeo | Los detectores identificaron anuncios, contador, estado de canal desconectado y aviso de bloqueo simulados. Dejaron de indicarlos al retirar los elementos. Se comprobó que el filtrado de espacios preservara subtítulos, formatos y respuestas con reproducción restringida. |

Con el filtrado activado, solo llegó al servidor local el recurso ordinario. Con el filtro pausado también llegaron el script publicitario y el píxel de rastreo de prueba. Se comprobó el efecto en el origen además de los contadores de la interfaz.

## Repetir las pruebas

Desde la raíz de las fuentes, en PowerShell 7 x64 con Python 3.11 o superior. Usa `-Bootstrap` la primera vez si faltan herramientas.

```powershell
.\tools\build.ps1 -Check -BrowserTest
python tests/startup_release.py --runs 10
python tests/startup.py --runs 10
```

Los siguientes comandos son independientes y abren sitios públicos. Los canales disponibles y la publicidad servida pueden cambiar. El último comando repite un solo canal durante dos minutos.

```powershell
python tests/twitch.py --count 10
python tests/youtube.py
python tests/twitch.py --channels theworldbirdsanctuary --count 1 --seconds 120
```

Las pruebas nuevas se guardan en `build/`, fuera de los ZIP. El ejecutable de pruebas `MochiQA.exe` se genera con `-BrowserTest`. El ejecutable distribuido `Mochi.exe` incluye únicamente la opción de medición del inicio, sin los recorridos de sitios ni el servidor de prueba.

## Límites

Las mediciones describen estas sesiones, con cámaras de animales y vídeos públicos concretos. No permiten concluir que todos los canales vayan a servir publicidad, ni que todos los anuncios sean detectables. Las piezas ya integradas en los fotogramas, las apariciones más breves que el intervalo de muestreo y las interfaces distintas podrían pasar inadvertidas. Un bloqueo de red cuenta una solicitud y puede haber varias por anuncio. No se comprobó el comportamiento con cuentas autenticadas ni se alteraron avisos o controles de acceso.

[Inicio](../README.md) · [Arquitectura](PORTING.md) · [Informe de resultados](resultados.html)
