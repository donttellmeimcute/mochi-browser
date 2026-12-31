package io.github.donttellmeimcute.mochi;

import java.util.Objects;

public final class MediaPermissionTest {
    private static final String SITE = "https://movies.example";
    private static final String PAGE = SITE + "/watch?v=23#start";
    private static final String MEDIA = "android.webkit.resource.PROTECTED_MEDIA_ID";
    private static final String[] ONLY = { MEDIA };
    private static int checks;

    private static void check(String expected, String page, String requester,
                              String[] resources, boolean visible) {
        String actual = MediaPermission.eligible(page,requester,resources,MEDIA,visible);
        if (!Objects.equals(expected, actual)) throw new AssertionError("Media origin check " + checks);
        checks++;
    }

    public static void main(String[] args) {
        check(SITE, PAGE, SITE, ONLY, true);
        check(SITE, PAGE, "https://MOVIES.example:443/", ONLY, true);
        check(SITE + ":8443", SITE + ":8443/watch", SITE + ":8443/", ONLY, true);
        check(null, PAGE, SITE, ONLY, false);
        for (String el : new String[]{null, "", "null", "file:///video", "about:blank",
                "data:text/html,x", "blob:" + SITE + "/test", "http://movies.example",
                "https://cdn.movies.example", SITE + ".invalid", SITE + ":8443",
                "https://other.example", SITE + "@example.org", "https://user@movies.example",
                "https://@movies.example", "https://%6dovies.example", "https://movies.example:0",
                "https://movies.example:70000", "https://movies.example:",
                "https://movies.example\\@other.example", "https://movies.example\n"}) {
            check(null, PAGE, el, ONLY, true);
            check(null, el, SITE, ONLY, true);
        }
        for (String item : new String[]{"/watch", "/?v=12", "#hash"})
            check(null, PAGE, SITE + item, ONLY, true);
        for (String[] items : new String[][]{null, {}, {null}, {"camera"}, {"unknown"}, {MEDIA,MEDIA},
                {MEDIA,"android.webkit.resource.AUDIO_CAPTURE"}, {"android.webkit.resource.VIDEO_CAPTURE",MEDIA}})
            check(null, PAGE, SITE, items, true);
        System.out.println("PASS " + checks + " checks of the protected video permission");
    }
}
