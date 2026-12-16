package com.cinephiles.compressor;

import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.util.Base64;
import android.util.Log;
import android.webkit.*;
import android.widget.Toast;
import com.chaquo.python.PyObject;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

public final class MainActivity extends Activity {
    private static final String ORIGIN = "https://appassets.androidplatform.net/";
    private static final int OPEN=1, TREE=2, CHOOSE=3, CONFIG=4, EXPORT=5;
    private final Map<String,byte[]> previews = new ConcurrentHashMap<>();
    private String exporting;
    private byte[] exportData;
    private Storage storage;
    WebView web;
    private QuickPanel cover;
    private android.widget.FrameLayout frame;
    private boolean compact;
    private boolean showing;

    void useCompact() {
        compact = true;
        if (web != null) {
            frame.removeView(web);
            web.removeJavascriptInterface("CineAndroid");
            web.destroy();
            web = null;
        }
        cover.setVisibility(android.view.View.VISIBLE);
        cover.compact();
    }

    void retryFull() {
        getIntent().removeExtra("basic");
        recreate();
    }

    @Override protected void onNewIntent(Intent incoming) {
        super.onNewIntent(incoming);
        setIntent(incoming);
        if (incoming.getBooleanExtra("basic", false) && !compact) useCompact();
    }

    void openVideos() { new Bridge().pick("files"); }
    void chooseDestination() { openTree(CHOOSE); }
    void exportFile(String id) { new Bridge().save(id, null); }

    void foreground() {
        if (Engine.status().isEmpty()) return;
        try { startForegroundService(new Intent(this, ProcessingService.class)); }
        catch (RuntimeException e) { notice("Mantén la aplicación abierta durante el proceso."); }
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        storage = new Storage(getApplicationContext());
        frame = new android.widget.FrameLayout(this);
        cover = new QuickPanel(this);
        frame.addView(cover);
        setContentView(frame);
        if (getIntent().getBooleanExtra("basic",false) || WebView.getCurrentWebViewPackage() == null) { useCompact(); return; }
        try { web = new WebView(this); }
        catch (RuntimeException error) { useCompact(); return; }
        web.setBackgroundColor(Color.rgb(9,12,18));
        if (Build.VERSION.SDK_INT >= 35) {
            frame.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets bars = insets.getInsets(android.view.WindowInsets.Type.systemBars()
                        | android.view.WindowInsets.Type.displayCutout() | android.view.WindowInsets.Type.ime());
                v.setPadding(bars.left,bars.top,bars.right,bars.bottom);
                return insets;
            });
        }
        frame.addView(web,0);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(ConsoleMessage event) {
                if (event.messageLevel()==ConsoleMessage.MessageLevel.ERROR)
                    Log.e("Cinephiles","Interfaz " + event.lineNumber() + ": " + event.message());
                return true;
            }
        });
        web.setWebViewClient(new LocalAssets());
        web.addJavascriptInterface(new Bridge(), "CineAndroid");
        web.loadUrl(ORIGIN+"index.html");
    }

    private final class LocalAssets extends WebViewClient {
        @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            if (!isDestroyed() && view == web) useCompact();
            return true;
        }

        @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return true;
        }

        @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            String url = request.getUrl().toString();
            if (url.startsWith(ORIGIN)) {
                String name = url.substring(ORIGIN.length());
                try {
                    String mime;
                    InputStream body;
                    if (name.equals("index.html")) {
                        String html = Engine.read(getAssets().open(name),65536)
                                .replace("<script src=\"icons.js\">","<script src=\"android.js\"></script><script src=\"icons.js\">");
                        body = new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8));
                        mime = "text/html";
                    } else if (name.startsWith("preview/")) {
                        byte[] bytes = previews.remove(name);
                        if (bytes == null) throw new IOException();
                        body = new ByteArrayInputStream(bytes);
                        mime = name.endsWith(".mp4")?"video/mp4":"image/jpeg";
                    } else {
                        switch (name) {
                            case "icon.svg": mime="image/svg+xml"; break;
                            case "reel.webp": mime="image/webp"; break;
                            case "style.css": mime="text/css"; break;
                            case "icons.js": case "android.js": case "app.js": mime="application/javascript"; break;
                            default: throw new IOException();
                        }
                        body = getAssets().open(name);
                    }
                    Map<String,String> headers = new HashMap<>();
                    headers.put("Cache-Control","no-store");
                    headers.put("Content-Security-Policy","default-src 'self'; img-src 'self' blob:; media-src blob:; style-src 'self' 'unsafe-inline'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'");
                    return new WebResourceResponse(mime, "utf-8", 200, "OK", headers, body);
                } catch (IOException ignored) { }
            }
            return new WebResourceResponse("text/plain","utf-8",404,"Not Found",Collections.emptyMap(),null);
        }
    }

    private void js(String script) {
        runOnUiThread(() -> {
            if (web != null && !isDestroyed() && !isFinishing()) web.evaluateJavascript(script, null);
        });
    }

    void notice(String message) {
        runOnUiThread(() -> Toast.makeText(this,message,Toast.LENGTH_LONG).show());
    }

    private final class Bridge {
        @JavascriptInterface public void ready() {
            runOnUiThread(() -> {
                if (!compact && !showing) {
                    showing = true;
                    cover.setVisibility(android.view.View.GONE);
                    Log.i("Cinephiles","Panel listo");
                }
            });
        }
        @JavascriptInterface public void request(int id, String route, String data) {
            Engine.workers.execute(() -> {
                try {
                    PyObject module = Engine.start(MainActivity.this);
                    PyObject value = module.callAttr("request",route,data);
                    String json;
                    if (route.equals("clip") || route.equals("frame")) {
                        String key = "preview/"+UUID.randomUUID()+(route.equals("clip")?".mp4":".jpg");
                        previews.put(key,value.toJava(byte[].class));
                        json = JSONObject.quote(key);
                    } else json = value.toString();
                    if ((route.equals("action") || route.equals("enqueue")) && !Engine.status().isEmpty()) {
                        runOnUiThread(() -> {
                            try { startForegroundService(new Intent(MainActivity.this, ProcessingService.class)); }
                            catch (RuntimeException e) { notice("Mantén la aplicación abierta durante el proceso."); }
                        });
                    }
                    js("androidReply("+id+",null,"+json+")");
                } catch (Exception e) {
                    Log.e("Cinephiles", "Operación fallida: "+ route, e);
                    if (route.equals("state")) runOnUiThread(()->cover.error(e.toString()));
                    js("androidReply("+id+","+JSONObject.quote(e.toString())+",null)");
                }
            });
        }

        @JavascriptInterface public void pick(String what) {
            runOnUiThread(() -> {
                if (what.equals("folder")) openTree(TREE);
                else if (what.equals("output")) openTree(CHOOSE);
                else if (what.equals("clear")) {
                    storage.choose(null);
                    js("render()");
                } else {
                    Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                            .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                            .putExtra(Intent.EXTRA_ALLOW_MULTIPLE,what.equals("files"));
                    startActivityForResult(intent,what.equals("config")?CONFIG:OPEN);
                }
            });
        }

        @JavascriptInterface public String destination() {
            String uri = storage.folder();
            return uri.isEmpty() ? "Elegir al exportar" : android.provider.DocumentsContract.getTreeDocumentId(Uri.parse(uri));
        }

        @JavascriptInterface public void clipboard(String value) {
            runOnUiThread(() -> getSystemService(ClipboardManager.class)
                    .setPrimaryClip(ClipData.newPlainText("CINEPHILES",value)));
        }

        @JavascriptInterface public void notifications() {
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=PackageManager.PERMISSION_GRANTED)
                runOnUiThread(() -> requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},12));
        }

        @JavascriptInterface public void save(String key, String content) {
            if (content == null && !key.matches("[0-9a-f]{32}")) return;
            if (content != null && !key.matches("[A-Za-z0-9_-]+[.](png|txt|json)")) return;
            byte[] data = content == null ? null : Base64.decode(content,Base64.DEFAULT);
            runOnUiThread(() -> {
                if (storage.folder().isEmpty()) {
                    exporting = key;
                    exportData = data;
                    openTree(EXPORT);
                } else write(key,data,storage.folder());
            });
        }
    }

    private void openTree(int code) {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        if (code != TREE) intent.addFlags(Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION |
                Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivityForResult(intent,code);
    }

    private void write(String key, byte[] content, String uri) {
        Engine.files.execute(() -> {
            try {
                if (content==null) storage.export(key,uri);
                else storage.write(uri,key,new ByteArrayInputStream(content));
                notice("Archivo guardado en la carpeta elegida");
            } catch (Exception e) { notice("Error de exportación. Comprueba la carpeta. "+e.getMessage()); }
        });
    }

    @Override protected void onActivityResult(int code,int result,Intent data) {
        super.onActivityResult(code,result,data);
        if (result!=RESULT_OK || data==null) return;
        if (code==CHOOSE || code==EXPORT) {
            try {
                storage.choose(data.getData());
                if (code==EXPORT && exporting!=null) write(exporting,exportData,storage.folder());
                exportData = null;
                exporting = null;
                if (code==CHOOSE) js("render()");
            } catch (Exception e) { notice("No se pudo usar esta carpeta. "+e.getMessage()); }
            return;
        }
        if (compact && code != CONFIG) cover.importing();
        js("toast('Leyendo archivos…')");
        Engine.files.execute(() -> {
            try {
                if (code==CONFIG) {
                    String settings = storage.config(data.getData());
                    js("androidSettings("+JSONObject.quote(settings)+")");
                } else {
                    JSONObject list = storage.load(data,code==TREE);
                    runOnUiThread(() -> {
                        if (compact) cover.imported(list);
                        else js("androidImported("+list+")");
                    });
                }
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (compact) cover.failed(e.toString());
                    else notice(e.toString());
                });
            }
        });
    }

    @Override public void onBackPressed() {
        if (web == null) { moveTaskToBack(true); return; }
        web.evaluateJavascript("typeof androidBack==='function' && androidBack()", result -> {
            if (!"true".equals(result)) moveTaskToBack(true);
        });
    }

    @Override public void onDestroy() {
        if (web != null) {
            frame.removeView(web);
            web.removeJavascriptInterface("CineAndroid");
            web.destroy();
        }
        super.onDestroy();
    }
}
