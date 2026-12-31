# Qué se ha portado a Blood

La referencia es [chromium/src en el commit 9a229ebfdda7f574642c3345d5da0a75b878b589](https://chromium.googlesource.com/chromium/src/+/9a229ebfdda7f574642c3345d5da0a75b878b589). La copia de referencia utilizada para desarrollar Mochi fue un clon de un solo commit, sin el historial anterior ni los repositorios externos de `DEPS`. Este repositorio contiene el código de Mochi. La compilación no requiere descargar el árbol completo de Chromium.

## Componentes

| Código de Mochi | Referencia o responsabilidad | Alcance implementado |
| --- | --- | --- |
| `src/url/` | `url/`, GURL, Origin, KURL y URLSearchParams de Blink | Análisis, resolución relativa, representación del origen, IPv4 e IPv6, IDNA, percent-encoding UTF-8, sustitución de componentes, parámetros repetidos y ordenación UTF-16. |
| `src/net/site.blood` | `net/base/registry_controlled_domains` | Sufijos públicos y privados con excepciones y comodines. Determina el dominio registrable para comparar el sitio y el recurso. |
| `src/filter/` | `components/url_pattern_index` y filtros de subrecursos | Índice de dominios y secuencias literales de cinco bytes, comparación de patrones y decisiones de red. `video.blood` separa recursos de reproducción de destinos publicitarios específicos. |
| `src/browser/` | Omnibox, TabStripModel, NavigationController, sesiones | Navegación y búsqueda, títulos, pestañas, favoritos, historial, zoom, registro de dominios bloqueados, ajustes y contenido de los paneles nativos. |
| `src/blink/` | Reconocimiento de etiquetas y referencias de caracteres de Blink | Extrae bloques de lectura desde una copia acotada del documento. Decodifica las 2.231 entradas de la tabla de entidades. El lector dibuja texto sin ejecutar HTML. |
| `src/bridge/` | Integración nativa de Mochi | La biblioteca nativa expone operaciones de sesión y de filtrado al anfitrión. La interfaz gráfica usa campos UTF-8 con longitudes en bytes. Hay una ruta JSON para contrastar sus resultados. |
| `main.blood` | Herramienta `cb.exe` | Comparaciones reproducibles de URL y parámetros contra los datos de Web Platform Tests. |

### Interfaces nativas

La misma API de Blood se compila como biblioteca compartida para Windows, Linux, Android y macOS. En iOS se enlaza de forma estática para el dispositivo y el simulador por separado. Cada instancia y su búfer de respuesta pertenecen al hilo que la creó. Android usa un ejecutor de un solo hilo para coordinar los eventos y las consultas de red. Los clientes de Apple y Linux despachan los eventos desde su hilo de interfaz.

- **Android** usa una interfaz en Java, un adaptador JNI en C y Android System WebView. Se cargan las cuatro listas de reglas de red en Blood. Las decisiones se aplican por pestaña con `shouldInterceptRequest`. Se infiere el tipo de recurso cuando el motor no lo comunica directamente.
- **Mac y iPhone** usan SwiftUI y WKWebView. **Linux** usa PyGObject y WebKitGTK. Ambos consumen una selección declarativa de dominios, rutas y tipos de recurso preparada por `tools/portable_assets.py`. WebKit no expone a estos clientes cada solicitud bloqueada. Su panel cuenta las reglas instaladas.
- El lector y los comandos de navegación comparten el mismo formato. Los scripts de página están incluidos en la aplicación y carecen de acceso al canal de comandos. En Android, las versiones antiguas de WebView que no admiten scripts al inicio del documento usan una inyección posterior.

### Windows

El núcleo se compila a `mochi_core.dll`. WinForms en C# gestiona las ventanas de Windows, el ratón, el teclado, el dibujo, el almacenamiento y los controles WebView2. La ilustración y los iconos proceden de `tools/artwork.html` y `desktop/atlas.png`. Las páginas web no tienen un puente de mensajes ni objetos nativos expuestos por Mochi. La barra y los paneles pertenecen a la ventana nativa.

WebView2 ejecuta el motor Chromium instalado. Se delegan en él el DOM, CSS, JS, renderizado, procesos, transporte de red, códecs y reproducción. La versión de este motor puede diferir de la del clon. El lector de texto es una implementación de alcance limitado. El proyecto no contiene una reescritura de Blink, V8, la GPU ni de la totalidad de Chromium.

## Filtrado en Windows y comportamiento por motor

La opción predeterminada aplica un criterio de compatibilidad inspirado en [el tratamiento de recursos propios y de terceros en Brave](https://brave.com/privacy-updates/9-web-compat-blocking/). Mochi tiene su propio filtro local en Blood. No usa el motor de Brave ni ofrece paridad con Shields.

1. WebView2 entrega las solicitudes disponibles por `WebResourceRequested`. Se excluye el documento principal de la página activa. El motor de Blood determina el sitio y tipo de recurso. Cada pestaña tiene un identificador estable.
2. Las solicitudes de reproducción conocidas conservan el acceso al reproductor, listas y segmentos, chat y subtítulos. La regla depende del sitio principal y del host de destino. La URL completa nunca se sustituye por una URL de otro proveedor.
3. El filtro interpreta un subconjunto de reglas de red de estilo Adblock Plus. Incluye patrones con `*` y `^`, límites, anclajes de dominio, excepciones `@@`, origen, tipo de recurso y restricciones de dominio. Las excepciones tienen prioridad. Se omiten expresiones regulares, filtros cosméticos genéricos y modificadores incompatibles. El total de entradas reconocidas incluye excepciones y duplicados.
4. Al bloquear una petición, el anfitrión responde localmente con un 403 vacío sin caché y cuenta su categoría. El registro de la interfaz solo conserva el nombre del host y la categoría. El bloqueo puede ser detectable.
5. En los sitios de vídeo compatibles, `desktop/video.js` oculta contenedores publicitarios concretos. `desktop/placements.js` filtra espacios publicitarios del documento inicial de una página `/watch` cuando coinciden el identificador del vídeo y un estado reproducible. Los cambios de vídeo internos de una página dinámica pueden tomar otra ruta. No se eliminan avisos, comprobaciones de acceso ni diálogos de consentimiento. Los segmentos con publicidad integrada en el flujo pueden llegar al reproductor.

## Datos y huella gráfica

El proceso genera una semilla nueva y `desktop/privacy.js` la combina con el origen superior y el del documento, siguiendo la idea de [variación por sitio y sesión](https://brave.com/privacy-updates/4-fingerprinting-defenses-2.0/). Se varían algunos bits de color al leer Canvas 2D de 8 bits de hasta 1.048.576 píxeles y se reordenan las extensiones WebGL disponibles. La imagen dibujada queda intacta. Las exportaciones pueden variar. La implementación en JavaScript cubre un subconjunto de superficies y puede ser detectada. No cambia IP, credenciales ni identificadores de cuenta.

Los límites de sesión son 32 pestañas, 80 entradas de historial, 100 favoritos y 128 excepciones. Las preferencias se validan antes de cargarlas. En Windows las páginas se abren en modo InPrivate y comparten estado dentro de la sesión. Apple y Linux crean un almacén web temporal. En Android se crea un perfil distinto cuando WebView lo admite. Los perfiles anteriores se limpian al comenzar otra sesión de WebView en un proceso nuevo. Puede quedar información de navegación en disco. Los perfiles de las pruebas se crean en `build/` dentro del proyecto y no se distribuyen.

[Pruebas multiplataforma](PLATAFORMAS.md) · [Volver al inicio](../README.md) · [Ver pruebas](PRUEBAS.md) · [Datos y licencias](../THIRD_PARTY.md)
