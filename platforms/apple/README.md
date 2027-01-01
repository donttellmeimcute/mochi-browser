# Mochi para Mac y iPhone

[Pruebas y límites del filtro de Twitch](../../docs/ACTUALIZACION.md)

El proyecto de Xcode usa el núcleo de Mochi en Blood y WebKit con un almacén web temporal. El target `MochiMac` es para macOS 15 o posterior. `MochiPhone` se compila para iPhone con iOS 17.4 o posterior y para el simulador ARM64.

En Mac, AppKit muestra la primera pestaña vacía. Puedes escribir en la barra con ⌘L o usar el buscador y los accesos de inicio. Al abrir una página, otra pestaña o un panel, SwiftUI recibe la misma sesión y la conserva hasta el cierre. En iPhone toda la interfaz usa SwiftUI. En ambos sistemas, si escribes una dirección mientras se preparan los filtros, la página espera a que estén listos.

## Beta privada de iPhone

La versión **0.2.0 (6)** se distribuyó en una prueba interna de TestFlight para iPhone con iOS 17.4 o posterior. La invitación de Apple es personal. No hay un enlace público de inscripción.

1. Instala [TestFlight](https://apps.apple.com/app/id899247664) en el iPhone.
2. Abre el correo de invitación en ese teléfono y pulsa **Ver en TestFlight**.
3. Acepta la invitación, pulsa **Instalar** y abre Mochi. Puedes enviar comentarios desde TestFlight.

[Apple limita cada compilación a 90 días](https://testflight.apple.com/) desde la subida. TestFlight muestra el tiempo restante. Si tienes una invitación, puedes instalar la beta directamente en el teléfono sin usar Xcode. Las descargas públicas de GitHub para iOS son el proyecto y el paquete del simulador.

## Probar en Mac

Para descargar la aplicación universal de prueba, el proyecto o la versión del simulador, abre [Mochi 0.2.0 preview 7 en GitHub](https://github.com/donttellmeimcute/mochi-browser/releases/tag/v0.2.0-preview.7). La aplicación universal del ZIP de macOS incluye código para Intel y Apple Silicon. Se firma localmente durante la compilación y carece de notarización de Apple. Si macOS impide abrirla, utiliza el proyecto de Xcode y tu propia firma. No es necesario reducir la seguridad del Mac.

## Proyecto precompilado

Descomprime `Mochi-0.2.0-Xcode.zip` en una carpeta vacía y abre `Mochi.xcodeproj` en Xcode. La carpeta `Generated` debe permanecer junto al proyecto. Contiene los recursos, avisos de licencia y las bibliotecas nativas para Intel y Apple Silicon en Mac, y ARM64 en iOS y el simulador.

- Para Mac selecciona el esquema `MochiMac` y tu Mac como destino.
- Para el simulador selecciona `MochiPhone` y un iPhone simulado en un Mac con Apple Silicon.
- Para un iPhone físico selecciona `MochiPhone` y tu teléfono en Xcode. En **Signing & Capabilities** selecciona tu equipo de desarrollo, activa la gestión automática y elige un identificador de paquete único. Ejecuta el proyecto con el botón de reproducción de Xcode. Apple puede requerir que autorices el Mac y que actives el modo de desarrollador en el iPhone. La aplicación se firma con tu cuenta en el Mac.

El ZIP del simulador incluye una aplicación ya compilada. Abre Simulator desde Xcode, inicia un iPhone con iOS 17.4 o posterior en un Mac con Apple Silicon y arrastra a su ventana la aplicación extraída. Para un teléfono real usa la invitación de TestFlight o el proyecto de Xcode con tu propia firma de desarrollo.

## Uso y privacidad

En la parte superior tienes la barra de direcciones y el escudo de protección. Puedes seleccionar el buscador, abrir favoritos e historial y ajustar el zoom en Ajustes. El lector muestra texto nativo y el historial de navegación solo dura la sesión. El navegador guarda las preferencias y los favoritos en Application Support, en la carpeta propia de la aplicación en iPhone. El almacén web es temporal y WebKit conserva una caché local de las reglas.

El contador de WebKit indica cuántas reglas se han preparado. El motor no informa de las solicitudes individuales bloqueadas. Los formatos y servicios web compatibles dependen de WebKit y de las condiciones de acceso de cada sitio.

## Compilación desde el repositorio

Usa un Mac con Apple Silicon, macOS 15+, Xcode 16.3 o posterior con los SDK de iOS y Python 3.10+. En la raíz del repositorio ejecuta los comandos siguientes.

```bash
export PATH="$(bash tools/install-blood.sh):$PATH"
bash platforms/apple/prepare.sh
open platforms/apple/Mochi.xcodeproj
```

Con el proyecto generado, `bash platforms/apple/build.sh mac` crea el ZIP universal. Las variantes `simulator`, `device` y `project` compilan el simulador, verifican la compilación sin firma para iPhone y empaquetan el proyecto. El ZIP del simulador contiene una aplicación de uso exclusivo en el simulador. No se incluyen certificados ni perfiles de aprovisionamiento.

## Archivo para TestFlight

Con Xcode 26 o posterior y el SDK de iOS 26 o posterior, `bash platforms/apple/build.sh archive` prepara un archivo de dispositivo en `dist/MochiPhone-unsigned.xcarchive.zip`. La tarea manual de GitHub **Archivo de iPhone sin firma** también genera el proyecto de Xcode y comprueba la navegación en el simulador. El archivo de dispositivo necesita una firma de distribución antes de poder instalarse.

Para subir desde un Mac, abre el proyecto generado, configura el equipo de desarrollo en el target `MochiPhone` y comprueba el identificador y el número de compilación. Selecciona **Any iOS Device (arm64)** y usa **Product → Archive**. En el organizador de Xcode selecciona **Distribute App → TestFlight Internal Only** para una beta interna. Una vez que Apple la procese, asigna la compilación al grupo privado que corresponda. Mantén las claves, certificados y perfiles fuera del repositorio y de los artefactos públicos.

Consulta las instrucciones de [ejecución en un dispositivo de Apple](https://developer.apple.com/documentation/xcode/running-your-app-in-simulator-or-on-a-device), [carga de compilaciones](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds/) y [pruebas internas](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/).
