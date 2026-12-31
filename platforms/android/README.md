# Mochi para Android

El proyecto genera un APK para teléfonos ARM64 (`arm64-v8a`). Requiere Android 9 o posterior, un proveedor de Android System WebView actualizado y acceso a Internet para consultar sitios. La aplicación solicita únicamente el permiso `INTERNET`.

## Probar el APK

Descarga [Mochi para Android](https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0/Mochi-0.2.0-android-arm64.apk) desde la [versión de prueba](https://github.com/donttellmeimcute/mochi-browser/releases/tag/v0.2.0). Puedes comprobar la suma SHA-256 de la descarga antes de instalarla. Abre el APK desde Archivos y sigue las indicaciones del instalador del sistema.

El APK se publica fuera de Google Play. Es una compilación de prueba con una clave temporal. Esa clave no se guarda en el repositorio. Android solo permite actualizar sobre una versión anterior si la firma es compatible. Para cambiar a otra compilación firmada por separado puede ser necesario desinstalar la primera, lo que elimina los favoritos y los ajustes locales. [Información sobre la firma de aplicaciones](https://developer.android.com/studio/publish/app-signing).

## Uso y datos locales

- Pulsa el escudo para ver los bloqueos de solicitudes, pausar el filtro de un sitio o ajustar la protección gráfica. Las reglas se procesan localmente en Blood.
- El botón con un número abre las pestañas. La estrella guarda favoritos, el libro abre el lector y los controles de la esquina inferior derecha abren los ajustes.
- Los favoritos y preferencias de Mochi se guardan dentro de la aplicación. Su historial se mantiene en memoria. Si el proveedor admite perfiles múltiples, se usa un perfil nuevo por sesión. Se intenta retirar los perfiles anteriores en el siguiente proceso que abre WebView. La eliminación puede ser diferida. En proveedores antiguos se borran las cookies y el almacenamiento web al preparar la primera navegación. WebView puede dejar datos en disco.
- Se permiten páginas HTTPS y HTTP de prueba en `localhost` y `127.0.0.1`. Se deshabilitan el acceso a archivos y los permisos de captura de audio y vídeo. La protección gráfica y los ajustes de vídeo usan el inicio del documento cuando lo admite el proveedor de WebView. En otras versiones se intenta inyectarlos al empezar la carga.
- La API de Android no ofrece todas las solicitudes del motor con su tipo exacto. Parte de la clasificación usa el destino, las cabeceras y la extensión de la URL. No se garantiza la eliminación de los anuncios dentro de una transmisión.

## Compilar

Usa Linux x86_64 o macOS con Apple Silicon, JDK 17, Python 3.10 o posterior y las herramientas de línea de comandos del SDK de Android. Configura `ANDROID_HOME` con la carpeta del SDK. Instala las herramientas y un NDK reciente con soporte para páginas de 16 KiB. Los comandos siguientes parten de la raíz del repositorio.

```bash
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$PATH"
sdkmanager 'platforms;android-36' 'build-tools;35.0.0' 'ndk;28.2.13676358' 'platform-tools'
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export PATH="$(bash tools/install-blood.sh):$PATH"
bash platforms/android/build.sh
```

El script comprueba el compilador y Gradle 8.13, compila la biblioteca de Blood, enlaza el adaptador JNI y prepara las listas. Android Gradle Plugin 8.11.1 produce `platforms/android/app/build/outputs/apk/release/app-release-unsigned.apk`. También puedes abrir `platforms/android` como proyecto de Android Studio una vez generados los recursos. Si limpias la carpeta de compilación, vuelve a ejecutar `build.sh`.

Para obtener un APK desechable de prueba, usa `bash platforms/android/sign-test.sh` con OpenSSL, keytool y apksigner. Queda en `dist/`. Para distribuir actualizaciones que conserven los datos, utiliza tu propia clave estable con el APK sin firmar y guarda la clave fuera de Git.

El [flujo de compilación](../../.github/workflows/android.yml) verifica la firma y la alineación de los binarios. Instala el APK en un emulador desechable de Linux con KVM y traducción ARM64. Los [escenarios locales](../../tests/portable/README.md) se ejecutan con Android Debug Bridge.
