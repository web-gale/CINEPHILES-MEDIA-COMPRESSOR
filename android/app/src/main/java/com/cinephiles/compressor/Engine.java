package com.cinephiles.compressor;

import android.content.Context;
import android.os.Build;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import org.json.JSONArray;
import android.util.Log;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

final class Engine {
    static final ExecutorService workers = Executors.newFixedThreadPool(4);
    static final ExecutorService files = Executors.newSingleThreadExecutor();
    private static volatile PyObject instance;

    static String read(InputStream source, int limit) throws IOException {
        try (InputStream stream = source; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            for (int n; (n = stream.read(buffer)) != -1;) {
                if (out.size() + n > limit) throw new IOException("Archivo demasiado grande");
                out.write(buffer, 0, n);
            }
            return new String(out.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static String hardwareAvc() {
        JSONArray names = new JSONArray();
        if (Build.VERSION.SDK_INT < 29) return names.toString();
        try {
            MediaCodecList codecs = new MediaCodecList(MediaCodecList.REGULAR_CODECS);
            for (MediaCodecInfo info : codecs.getCodecInfos()) {
                if (!info.isEncoder() || info.isAlias() || !info.isHardwareAccelerated()
                        || info.isSoftwareOnly()) continue;
                for (String type : info.getSupportedTypes()) {
                    if ("video/avc".equalsIgnoreCase(type)) names.put(info.getName());
                }
            }
        } catch (RuntimeException unavailable) {
            Log.w("Cinephiles", "MediaCodec no respondió. Se usará la CPU.");
        }
        return names.toString();
    }

    static synchronized PyObject start(Context context) throws Exception {
        if (instance == null) {
            Context app = context.getApplicationContext();
            if (!Python.isStarted()) Python.start(new AndroidPlatform(app));
            PyObject module = Python.getInstance().getModule("mobile");
            JSONObject links = new JSONObject(read(app.getAssets().open("libraries.json"), 65536));
            String abi = Build.SUPPORTED_ABIS[0];
            module.callAttr("init", app.getFilesDir().toString(), app.getApplicationInfo().nativeLibraryDir,
                    links.getJSONObject(abi).toString(), hardwareAvc(), Build.FINGERPRINT);
            instance = module;
            Log.i("Cinephiles", "Motor preparado: " + abi);
        }
        return instance;
    }

    static String status() {
        return instance == null ? "" : instance.callAttr("status").toString();
    }
}
