# Mochi para Mac y iPhone

El proyecto de Xcode usa SwiftUI para la interfaz, el núcleo de Mochi en Blood y WebKit con un almacén web temporal. El target `MochiMac` es para macOS 15 o posterior. `MochiPhone` se compila para iPhone con iOS 17.4 o posterior y para el simulador ARM64.

## Proyecto precompilado

Descomprime `Mochi-0.2.0-Xcode.zip` en una carpeta vacía y abre `Mochi.xcodeproj` en Xcode. La carpeta `Generated` debe permanecer junto al proyecto. Contiene los recursos, avisos de licencia y las bibliotecas nativas para Intel y Apple Silicon en Mac, y ARM64 en iOS y el simulador.

- Para Mac selecciona el esquema `MochiMac` y tu Mac como destino.
- Para el simulador selecciona `MochiPhone` y un iPhone simulado en un Mac con Apple Silicon.
- Para un iPhone físico selecciona `MochiPhone` y tu teléfono en Xcode. En **Signing & Capabilities** selecciona tu equipo de desarrollo, activa la gestión automática y elige un identificador de paquete único. Ejecuta el proyecto con el botón de reproducción de Xcode. Apple puede requerir que autorices el Mac y que actives el modo de desarrollador en el iPhone. La aplicación se firma con tu cuenta en el Mac.

La aplicación de Mac preparada en la compilación pública usa firma ad hoc. No cuenta con firma Developer ID ni notarización. Para obtener una aplicación firmada con tu identidad puedes compilarla directamente desde este proyecto.

## Compilación desde el repositorio

Usa un Mac con Apple Silicon, macOS 15+, Xcode 16.3 o posterior con los SDK de iOS y Python 3.10+. En la raíz del repositorio ejecuta los comandos siguientes.

```bash
export PATH="$(bash tools/install-blood.sh):$PATH"
bash platforms/apple/prepare.sh
open platforms/apple/Mochi.xcodeproj
```

Con el proyecto generado, `bash platforms/apple/build.sh mac` crea el ZIP universal. Las variantes `simulator`, `device` y `project` compilan el simulador, verifican la compilación sin firma para iPhone y empaquetan el proyecto. El ZIP del simulador contiene una aplicación de uso exclusivo en el simulador. No se incluyen certificados ni perfiles de aprovisionamiento.

Consulta las instrucciones de [ejecución en un dispositivo de Apple](https://developer.apple.com/documentation/xcode/running-your-app-in-simulator-or-on-a-device) y el [repositorio de Mochi](https://github.com/donttellmeimcute/mochi-browser).
