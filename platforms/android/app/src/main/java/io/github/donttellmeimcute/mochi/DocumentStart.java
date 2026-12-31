package io.github.donttellmeimcute.mochi;

/**
 * One instance per tab, owned by the same serial executor as the Blood handle.
 * WebView's loader can receive the document and several subresources before
 * onPageStarted runs on the UI thread. Either ordering must reset exactly once.
 */
final class DocumentStart {
    private String prepared;
    private String intercepted;
    private String visible;

    private static String key(String url) {
        int hash = url.indexOf('#');
        return hash < 0 ? url : url.substring(0, hash);
    }

    void clear() {
        prepared = intercepted = visible = null;
    }

    // User navigation and explicit reload already reset counters in Blood.
    void prepared(String url) {
        clear();
        prepared = key(url);
    }

    // A main request alone can be cancelled or become a download.
    void intercepted(String url) {
        if (key(url).equals(visible)) return;
        visible = null;
        intercepted = url;
    }

    // Called immediately before deciding a subresource on the same executor.
    String beforeResource() {
        if (intercepted == null || key(intercepted).equals(prepared)) return null;
        prepared = key(intercepted);
        return intercepted;
    }

    String started(String url) {
        // WebView may intercept the initial URL and report a redirect target
        // on the UI thread. Update the address without erasing early counts.
        boolean counted = key(url).equals(prepared)
                || (intercepted != null && key(intercepted).equals(prepared));
        visible = key(url);
        prepared = intercepted = null;
        return counted ? "source" : "start";
    }
}
