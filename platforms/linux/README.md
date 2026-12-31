# Mochi para Linux

[Resultados de preview 6 y límites del filtro de Twitch](../../docs/ACTUALIZACION.md)

El cliente GTK 3 usa WebKitGTK 4.1 y el mismo núcleo de Blood que las demás plataformas. Los paquetes están compilados y probados en Ubuntu 24.04, tanto para Intel y AMD de 64 bits (`amd64`) como ARM de 64 bits (`arm64`).

## Instalar

Descarga de [GitHub Releases](https://github.com/donttellmeimcute/mochi-browser/releases/tag/v0.2.0-preview.6) el archivo .deb de tu arquitectura. Puedes comprobarla con `dpkg --print-architecture`. Abre una terminal en la carpeta de la descarga y ejecuta lo siguiente.

```bash
sudo apt install "./mochi-browser_0.2.0-2_$(dpkg --print-architecture).deb"
mochi-browser
```

El paquete agrega Mochi al menú de aplicaciones. Para abrir una dirección desde la terminal usa `mochi-browser https://www.youtube.com/`.

Si prefieres mantener el programa en tu carpeta personal, descarga el archivo .tar.gz correspondiente y descomprímelo. Todavía se necesitan las bibliotecas del sistema.

```bash
sudo apt install python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
  gstreamer1.0-libav gstreamer1.0-plugins-good gstreamer1.0-plugins-bad
tar xzf "Mochi-0.2.0-2-linux-$(dpkg --print-architecture).tar.gz"
./Mochi/mochi-browser
```

En otras distribuciones se puede compilar desde las fuentes con una versión compatible de glibc, Python 3.10 o posterior, PyGObject, Cairo, GTK 3 y WebKitGTK 4.1 (2.40 o superior). Recomendamos mantener actualizado el motor del sistema.

## Sesiones

Con Ctrl+L puedes escribir una dirección. Ctrl+T y Ctrl+W abren y cierran pestañas. Ctrl+Mayús+T recupera una pestaña cerrada durante la sesión. Pulsa **Protección** para cambiar los filtros o pausar el filtrado del sitio actual.

### Vídeo protegido opcional

En la revisión `0.2.0-2`, abre una página HTTPS de confianza, espera a que termine de cargar y elige **Protección → Vídeo protegido → Permitir y recargar**. Si [WebKitGTK ofrece la API](https://webkitgtk.org/reference/webkit2gtk/stable/property.Settings.enable-encrypted-media.html) y admite un módulo Widevine instalado en el equipo, Mochi puede atender su [solicitud de permiso](https://webkitgtk.org/reference/webkit2gtk/stable/class.MediaKeySystemPermissionRequest.html). Las demás solicitudes de dispositivos y módulos se rechazan.

La opción viene desactivada. Abarca la página y sus reproductores integrados, incluso de otros sitios, porque WebKitGTK 4.1 solo identifica el módulo en esta solicitud. El contenido protegido puede reconocer tu dispositivo. Puedes elegir **Desactivar y recargar**. El permiso se pierde al cerrar la pestaña o cambiar de origen, incluido un cambio de puerto o una redirección a otro dominio. Mochi no instala módulos propietarios. La disponibilidad del botón no certifica Widevine L1 ni la reproducción de un título.

- El historial del navegador se conserva en la ventana actual. WebKitGTK usa un contexto web temporal.
- Los favoritos, el buscador, las excepciones y los interruptores se guardan en `$XDG_CONFIG_HOME/mochi-browser/preferencias.json`. La ubicación habitual es `~/.config/mochi-browser/`.
- Las listas locales se compilan en la primera apertura y se reutilizan desde `$XDG_CACHE_HOME/mochi-browser/rules/`, normalmente en `~/.cache/`. Puedes escribir una dirección mientras se preparan. La navegación espera a que terminen.
- Las descargas guardadas con el selector de archivos permanecen en disco. Los formatos de vídeo disponibles dependen de los códecs multimedia de la distribución.

## Vídeo en directo

En Ubuntu 24.04, la prueba de un directo con [HLS.js](https://github.com/video-dev/hls.js) y Media Source Extensions funcionó con el filtro activo en ambas arquitecturas. Una página que asignaba la misma lista `.m3u8` directamente al elemento de vídeo devolvió `NotSupportedError`. [WebKit desactiva la reproducción HLS nativa de GStreamer por defecto](https://github.com/WebKit/WebKit/blob/main/Source/WebCore/platform/graphics/gstreamer/GStreamerCommon.cpp#L518-L537). Para estos directos usa el reproductor web ofrecido por el sitio. La prueba local conserva las preferencias del motor y no instala HLS.js en el navegador. Consulta el [procedimiento de prueba](../../tests/portable/README.md#directo-hls-de-prueba).

## Compilar y comprobar

Con las dependencias de ejecución instaladas, ejecuta los siguientes comandos en la raíz de una copia del repositorio en Ubuntu 24.04.

```bash
sudo apt install build-essential clang curl ca-certificates xvfb xauth dbus-x11 fonts-dejavu-core gstreamer1.0-libav gstreamer1.0-plugins-good gstreamer1.0-plugins-bad
export PATH="$(bash tools/install-blood.sh):$PATH"
bash platforms/linux/stage.sh
python3 tests/portable/test_rules.py
dbus-run-session -- xvfb-run -a /usr/bin/python3 tests/portable/webkit_smoke.py build/mochi-linux
dbus-run-session -- xvfb-run -a /usr/bin/python3 tests/portable/linux_ui.py build/mochi-linux build/captures
dbus-run-session -- xvfb-run -a /usr/bin/python3 tests/portable/linux_startup.py build/mochi-linux build/captures/startup.json
bash platforms/linux/package.sh
```

Los dos paquetes quedan en `dist/`. Las pruebas usan perfiles temporales y un servidor local. El [flujo de compilación de Linux](../../.github/workflows/linux.yml) también extrae el .deb y ejecuta las pruebas del núcleo contra su biblioteca.
