package io.github.donttellmeimcute.mochi;

import android.media.MediaDrm;
import android.media.MediaDrmException;
import android.media.NotProvisionedException;
import android.media.ResourceBusyException;

import java.util.UUID;

/** On-demand local capability check. WebView owns all website playback and licenses. */
final class Widevine {
    private static final UUID ID = UUID.fromString("edef8ba9-79d6-4ace-a3c8-27dcd51d21ed");

    private Widevine() {}

    static String report() {
        try {
            if (!MediaDrm.isCryptoSchemeSupported(ID))
                return "Widevine no está disponible en este dispositivo.";
            try (MediaDrm drm = new MediaDrm(ID)) {
                String level = "";
                try {
                    String reported = drm.getPropertyString("securityLevel");
                    if ("L1".equals(reported) || "L2".equals(reported) || "L3".equals(reported))
                        level = " " + reported;
                } catch (RuntimeException unsupported) {
                    // Some providers only expose the standard Android session API.
                }
                String provider = "Widevine" + level;
                try {
                    // Use the system's default level. Never set a security level,
                    // extract a device ID or request provisioning or content keys.
                    byte[] session = drm.openSession();
                    try {
                        int protection = drm.getSecurityLevel(session);
                        if (protection == MediaDrm.SECURITY_LEVEL_HW_SECURE_ALL)
                            return provider + " · Sesión de prueba con ruta de vídeo protegida por hardware.";
                        if (protection == MediaDrm.SECURITY_LEVEL_HW_SECURE_DECODE)
                            return provider + " · Decodificación de prueba protegida por hardware.";
                        if (protection == MediaDrm.SECURITY_LEVEL_HW_SECURE_CRYPTO)
                            return provider + " · Criptografía de prueba protegida por hardware.";
                        if (protection == MediaDrm.SECURITY_LEVEL_SW_SECURE_CRYPTO ||
                                protection == MediaDrm.SECURITY_LEVEL_SW_SECURE_DECODE)
                            return provider + " · Sesión de prueba por software.";
                        return provider + " · Android no identificó el nivel de la sesión.";
                    } finally {
                        drm.closeSession(session);
                    }
                } catch (NotProvisionedException pending) {
                    return provider + " · Android necesita preparar el módulo antes de probar la sesión.";
                } catch (ResourceBusyException busy) {
                    return provider + " · Módulo ocupado. Vuelve a intentarlo después de cerrar otros vídeos.";
                }
            }
        } catch (MediaDrmException | RuntimeException | LinkageError unavailable) {
            return "Widevine · No se pudo comprobar la protección en este dispositivo.";
        }
    }
}
