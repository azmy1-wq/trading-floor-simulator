package com.tradingfloor.simulator;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Message;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;

/**
 * Shows the site in full screen. Accounts, orders and prices stay on the server, so the phone and
 * the computer always show the same portfolio.
 */
public class MainActivity extends Activity {
    private static final String ADDRESS = "address";
    /** Sends signed-in users to their first page, and the others to the sign-in page. */
    private static final String START = "/start";

    private SharedPreferences settings;
    private FrameLayout root;
    private WebView web;
    private View notice;
    private TextView title;
    private TextView text;
    private EditText address;
    private Button go;
    private Button change;
    /** The page that failed to open. "Try again" asks for it once more. */
    private String failed;
    /** A video in full screen. */
    private View video;
    private WebChromeClient.CustomViewCallback videoClosed;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.main);
        settings = getPreferences(MODE_PRIVATE);
        root = findViewById(R.id.root);
        web = findViewById(R.id.web);
        notice = findViewById(R.id.notice);
        title = findViewById(R.id.title);
        text = findViewById(R.id.text);
        address = findViewById(R.id.address);
        go = findViewById(R.id.go);
        change = findViewById(R.id.change);
        change.setOnClickListener(view -> askAddress());
        address.setOnEditorActionListener((view, action, event) -> go.performClick());
        leaveRoomForSystemBars();
        prepareWeb();

        if (site().isEmpty()) askAddress();
        else if (state == null || web.restoreState(state) == null) web.loadUrl(site() + START);
    }

    /** The address chosen on this phone, or else the one given when the application was built. */
    private String site() {
        return settings.getString(ADDRESS, BuildConfig.APP_URL);
    }

    /** Recent versions of Android draw applications under the clock, the buttons and the keyboard. */
    private void leaveRoomForSystemBars() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return;
        getWindow().setDecorFitsSystemWindows(false);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            Insets bars = insets.getInsets(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsets.CONSUMED;
        });
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void prepareWeb() {
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
        web.setBackgroundColor(getColor(R.color.page));
        WebSettings options = web.getSettings();
        options.setJavaScriptEnabled(true);
        options.setDomStorageEnabled(true);
        options.setAllowFileAccess(false);
        options.setAllowContentAccess(false);
        // The site leaves lost connections to this application (frontend/src/lib/install.ts).
        options.setUserAgentString(options.getUserAgentString() + " TradingFloorApp");
        // Links that ask for a new window go to onCreateWindow.
        options.setSupportMultipleWindows(true);
        web.setWebViewClient(new Pages());
        web.setWebChromeClient(new Windows());
    }

    private boolean isOurs(Uri link) {
        Uri site = Uri.parse(site());
        return link.getScheme() != null && link.getScheme().equals(site.getScheme())
                && link.getAuthority() != null && link.getAuthority().equals(site.getAuthority());
    }

    private void openOutside(Uri link) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, link).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (ActivityNotFoundException none) {
            Toast.makeText(this, R.string.no_browser, Toast.LENGTH_LONG).show();
        }
    }

    private void askAddress() {
        title.setText(R.string.address_title);
        text.setText(R.string.address_text);
        address.setText(site());
        address.setVisibility(View.VISIBLE);
        change.setVisibility(View.GONE);
        go.setText(R.string.open);
        go.setOnClickListener(view -> saveAddress());
        notice.setVisibility(View.VISIBLE);
    }

    private void saveAddress() {
        Uri typed = Uri.parse(address.getText().toString().trim());
        boolean isSafe = "https".equals(typed.getScheme()) || (BuildConfig.DEBUG && "http".equals(typed.getScheme()));
        if (!isSafe || typed.getHost() == null || typed.getHost().isEmpty()) {
            address.setError(getString(R.string.address_wrong));
            return;
        }
        // Only the site: a page copied from the browser is not part of the address.
        String site = typed.getScheme() + "://" + typed.getEncodedAuthority();
        settings.edit().putString(ADDRESS, site).apply();
        open(site + START);
    }

    private void showOffline(String url) {
        failed = url;
        title.setText(R.string.offline_title);
        text.setText(R.string.offline_text);
        address.setVisibility(View.GONE);
        change.setVisibility(View.VISIBLE);
        go.setText(R.string.retry);
        go.setOnClickListener(view -> open(failed));
        notice.setVisibility(View.VISIBLE);
    }

    private void open(String url) {
        failed = null;
        web.loadUrl(url);
    }

    // The manifest keeps this method for Android 16 and later, which this check does not read.
    @SuppressLint("GestureBackNavigation")
    @Override
    public void onBackPressed() {
        if (video != null) closeVideo();
        else if (notice.getVisibility() != View.VISIBLE && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onPause() {
        super.onPause();
        // Otherwise, a phone that stops the application now forgets the last session.
        CookieManager.getInstance().flush();
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        web.saveState(state);
    }

    @Override
    protected void onDestroy() {
        root.removeView(web);
        web.destroy();
        super.onDestroy();
    }

    private void closeVideo() {
        root.removeView(video);
        video = null;
        web.setVisibility(View.VISIBLE);
        videoClosed.onCustomViewHidden();
    }

    /** The site stays here. Every other address opens in the browser of the phone. */
    private class Pages extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if (!request.isForMainFrame() || isOurs(request.getUrl())) return false;
            openOutside(request.getUrl());
            return true;
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) showOffline(request.getUrl().toString());
        }

        /** The web server answers, but the application behind it is stopped. */
        @Override
        public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse answer) {
            if (request.isForMainFrame() && answer.getStatusCode() >= 500) showOffline(request.getUrl().toString());
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            // Also called after a failure, whose message must stay.
            if (failed == null) notice.setVisibility(View.GONE);
        }
    }

    private class Windows extends WebChromeClient {
        /** The new window only exists to learn its address. */
        @Override
        public boolean onCreateWindow(WebView view, boolean isDialog, boolean isUserGesture, Message result) {
            if (!isUserGesture) return false;
            WebView window = new WebView(MainActivity.this);
            window.setWebViewClient(new WebViewClient() {
                @Override
                public boolean shouldOverrideUrlLoading(WebView child, WebResourceRequest request) {
                    openOutside(request.getUrl());
                    child.post(child::destroy);
                    return true;
                }
            });
            ((WebView.WebViewTransport) result.obj).setWebView(window);
            result.sendToTarget();
            return true;
        }

        @Override
        public void onShowCustomView(View view, CustomViewCallback closed) {
            if (video != null) {
                closed.onCustomViewHidden();
                return;
            }
            video = view;
            videoClosed = closed;
            web.setVisibility(View.GONE);
            root.addView(view);
        }

        @Override
        public void onHideCustomView() {
            if (video != null) closeVideo();
        }
    }
}
