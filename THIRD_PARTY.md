# Procedencia de componentes y datos

Este proyecto local es independiente de Chromium, Brave, Microsoft, Twitch y YouTube. Los nombres de servicios identifican sus sitios, la compatibilidad probada o las referencias de diseño.

## Código y pruebas

- Se adaptaron partes del árbol [Chromium src, 9a229ebf](https://chromium.googlesource.com/chromium/src/+/9a229ebfdda7f574642c3345d5da0a75b878b589). Se conserva la [licencia BSD de Chromium](LICENSE) y los avisos de [KURL](licenses/kurl.txt) y [HTMLEntitySearch](licenses/html_entity_search.txt). El [mapa del port](docs/PORTING.md) detalla los componentes en Blood.
- La tabla `html_entity_names.csv` se copió de `third_party/blink/renderer/core/html/parser/html_entity_names.csv`. El aviso de Blink está en `assets/BLINK-LICENSE.txt` en las fuentes y en `BLINK-LICENSE.txt` en la distribución. Su SHA-256 es `cbe0e84e1991ef897e4acdac48e9856401b6465c1c30b88acf7cb6cf3fe4b305`.
- Los datos de prueba de `tests/fixtures/url` proceden de [Web Platform Tests](https://github.com/web-platform-tests/wpt/tree/master/url), tal como se incorporaron en la revisión de Chromium indicada. Se incluyen con la [licencia BSD de tres cláusulas](licenses/WPT-LICENSE.md).
- La compilación usa [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28) de Anomaly. Véanse la [licencia MIT](licenses/blood/LICENSE), los [avisos adicionales](licenses/blood/THIRD-PARTY-NOTICES.md) y la [licencia Unicode](licenses/blood/UNICODE-LICENSE.txt). La tabla generada `src/url/unicode_data.blood` agrupa intervalos de las propiedades DerivedBidiClass, DerivedCombiningClass y DerivedJoiningType de [Unicode 18.0.0](https://www.unicode.org/Public/18.0.0/ucd/extracted/). El generador conserva las sumas de verificación de los originales.
- [Microsoft.Web.WebView2 1.0.4402.50](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.4402.50) proporciona el cargador x64 y los ensamblados Core y WinForms bajo la [licencia de Microsoft](licenses/WEBVIEW2-LICENSE.txt). El entorno de ejecución se instala por separado. Las herramientas de LLVM, Windows SDK y Visual C++ se obtienen para la compilación mediante `tools/bootstrap.ps1`.
- El instalador de Windows se genera con [WiX Toolset 3.14.1](https://github.com/wixtoolset/wix3/releases/tag/wix3141rtm) y usa sus cuadros de diálogo de Windows Installer. Copyright (c) .NET Foundation and contributors. [Microsoft Reciprocal License](licenses/WIX-LICENSE.txt).

## Plataformas adicionales

- En Android se usan [AndroidX WebKit 1.14.0](https://developer.android.com/jetpack/androidx/releases/webkit#1.14.0), [AndroidX Core 1.15.0](https://developer.android.com/jetpack/androidx/releases/core#1.15.0), componentes de AndroidX de The Android Open Source Project y la biblioteca estándar de [Kotlin](https://kotlinlang.org/docs/faq.html) de JetBrains. Se incluyen sus avisos disponibles y la [licencia Apache 2.0](licenses/APACHE-2.0.txt). El motor Android System WebView pertenece al sistema.
- Los clientes de Apple usan SwiftUI y WebKit del sistema. El generador de proyectos [XcodeGen 2.49.1](https://github.com/yonaskolb/XcodeGen/releases/tag/2.49.1) solo participa en la compilación. El cliente de Linux usa GTK 3, WebKitGTK 4.1 y PyGObject instalados por la distribución.
- Las bibliotecas generadas de Blood y la tabla de entidades se redistribuyen con los avisos citados en la sección anterior.

## Listas de filtrado

Las copias completas sin modificar de EasyList y EasyPrivacy son obra de **The EasyList authors**. Esta distribución utiliza la opción [CC BY-SA 3.0](licenses/CC-BY-SA-3.0.txt) ofrecida en la [página de licencias](https://easylist.to/pages/licence.html). La selección y adaptación de selectores de ocultación de espacios publicitarios de `desktop/video.js` se ofrece bajo la misma licencia. Los ficheros `mochi-ads.txt` y `mochi-privacy.txt` contienen reglas adicionales de este proyecto.

| Lista | Versión y revisión | SHA-256 del fichero incluido |
| --- | --- | --- |
| [EasyList](https://easylist.to/easylist/easylist.txt) | 202612310242 · `4f82d3f63c5a57a80df359a232d708fc43dcbc2a` | `3461694be0f481eaaf1d50cb380810fb7c05500adf7afca736bf6b755d2ecaf4` |
| [EasyPrivacy](https://easylist.to/easylist/easyprivacy.txt) | 202612310232 · `e8dac593b126a3ad698b0dadacaaef4000c024d2` | `7a58887819e5bc22cd35448d49cb457add9964fc2193160834d810080f37b4fe` |

La [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat) se distribuye como `suffixes.dat`, sin cambios respecto a `net/base/registry_controlled_domains/effective_tld_names.dat` del árbol de referencia, bajo la [Mozilla Public License 2.0](licenses/MPL-2.0.txt). Su SHA-256 es `d4d5c24befb4a21306ace7f28cb04d35121d90f300f8c56c442937f9d1b5e278`.

Las listas originales están en `assets/lists/`. Las versiones para Windows y Android las incluyen en `lists/` y en los recursos del APK respectivamente. En Apple y Linux, `tools/portable_assets.py` genera una selección de reglas declarativas compatibles con WebKit a partir de los dominios de ambas listas. Esas adaptaciones se redistribuyen con atribución a The EasyList authors bajo la misma CC BY-SA 3.0. Se incluyen las licencias en los recursos de cada aplicación. Los enlaces a los proyectos originales pueden ofrecer versiones posteriores.
