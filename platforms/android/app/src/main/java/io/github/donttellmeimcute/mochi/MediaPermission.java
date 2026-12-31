package io.github.donttellmeimcute.mochi;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

/** No WebView permission is inferred from a domain suffix or a page-supplied string. */
final class MediaPermission {
    private MediaPermission() {}

    private static String origin(String text, boolean requester) {
        if (text == null || text.isEmpty() || text.length() > 8192) return null;
        try {
            URI url = new URI(text).parseServerAuthority();
            String host = url.getHost();
            if (!"https".equalsIgnoreCase(url.getScheme()) || host == null || host.isEmpty()
                    || url.getRawUserInfo() != null || url.getRawAuthority().endsWith(":")
                    || host.indexOf('%') >= 0) return null;
            if (requester && (url.getRawQuery() != null || url.getRawFragment() != null
                    || !(url.getRawPath().isEmpty() || "/".equals(url.getRawPath())))) return null;
            int port = url.getPort();
            if (port == 0 || port > 65535) return null;
            return "https://" + host.toLowerCase(Locale.ROOT)
                    + (port < 0 || port == 443 ? "" : ":" + port);
        } catch (URISyntaxException | IllegalArgumentException invalid) {
            return null;
        }
    }

    static String eligible(String page, String requester, String[] resources,
                           String mediaResource, boolean foreground) {
        if (!foreground || resources == null || resources.length != 1 ||
                mediaResource == null || !mediaResource.equals(resources[0])) return null;
        String site = origin(requester, true);
        return site != null && site.equals(origin(page, false)) ? site : null;
    }
}
