package io.github.donttellmeimcute.mochi;

import java.util.Objects;

public final class DocumentStartTest {
    private static final String A = "https://one.example/page";
    private static final String B = "https://two.example/next";
    private static int checks;

    private static void eq(String expected, String actual) {
        if (!Objects.equals(expected, actual))
            throw new AssertionError("Expected " + expected + " but received " + actual);
        ++checks;
    }

    public static void main(String[] args) {
        DocumentStart page = new DocumentStart();
        // Reuse the same tab to exercise reloads.
        for (int load = 0; load < 2; load++) {
            for (boolean prepared : new boolean[]{false, true}) {
                // Both the ad and the tracker arrive before the UI callback.
                page.clear();
                if (prepared) page.prepared(A + "#section");
                page.intercepted(A);
                eq(prepared ? null : A, page.beforeResource());
                eq(null, page.beforeResource());
                eq("source", page.started(A + "#section"));
                eq(null, page.beforeResource());

                // The callback occurs between the two requests.
                page.clear();
                if (prepared) page.prepared(A);
                page.intercepted(A);
                eq(prepared ? null : A, page.beforeResource());
                eq("source", page.started(A));
                eq(null, page.beforeResource());

                // Both regular orderings with no early subresources.
                page.clear();
                if (prepared) page.prepared(A);
                page.intercepted(A);
                eq(prepared ? "source" : "start", page.started(A));
                eq(null, page.beforeResource());
                page.clear();
                if (prepared) page.prepared(A);
                eq(prepared ? "source" : "start", page.started(A));
                page.intercepted(A);
                eq(null, page.beforeResource());
            }

            page.clear();
            page.intercepted(A);
            eq(A, page.beforeResource());
            eq("source", page.started(B));
            eq(null, page.beforeResource());
            page.clear();
            page.intercepted(A);
            page.clear(); // Stop, failed load or tab teardown.
            eq(null, page.beforeResource());
            eq("start", page.started(A));
            page.clear();
            page.intercepted(A);
            page.intercepted(B);
            eq(B, page.beforeResource());
            eq("source", page.started(B));

            // An explicit navigation can also redirect while the first
            // site's filters are paused. Check the new host on the first hit.
            page.prepared(A);
            page.intercepted(A);
            page.intercepted(B);
            eq(B, page.beforeResource());
            eq(null, page.beforeResource());
            eq("source", page.started(B));

            DocumentStart other = new DocumentStart();
            page.prepared(A);
            other.intercepted(B);
            eq(null, page.beforeResource());
            eq(B, other.beforeResource());
            eq("source", page.started(A));
            eq("source", other.started(B));
        }
        System.out.println("PASS " + checks + " document callback ordering checks");
    }
}
