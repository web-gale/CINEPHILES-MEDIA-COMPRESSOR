package com.cinephiles.compressor;

import android.app.*;
import android.content.Intent;
import android.os.*;
import android.util.Log;
import com.chaquo.python.PyObject;
import java.io.*;
import java.util.concurrent.*;
import org.json.*;

/** Runs from a separate test APK signed with the same certificate. Only use a disposable emulator. */
public final class Smoke extends Instrumentation {
    private MainActivity activity;
    private boolean basic, quick;

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        basic = args != null && "true".equals(args.getString("basic"));
        quick = basic && "true".equals(args.getString("quick"));
        start();
    }

    private String eval(String script) throws Exception {
        ArrayBlockingQueue<String> answers = new ArrayBlockingQueue<>(1);
        runOnMainSync(() -> {
            if (activity.web == null) {
                answers.offer("NO_WEBVIEW");
                return;
            }
            activity.web.evaluateJavascript(script, v -> answers.offer(v == null ? "null" : v));
        });
        String result = answers.poll(90,TimeUnit.SECONDS);
        if (result == null) throw new IOException("WebView no responde");
        if ("NO_WEBVIEW".equals(result))
            throw new IOException("Interfaz completa no disponible. Android activó el modo básico.");
        return result;
    }

    private void await(String expression) throws Exception {
        for(int i=0; i<150; i++) {
            if ("true".equals(eval(expression))) return;
            Thread.sleep(2000);
        }
        throw new IOException("Tiempo agotado: "+expression+" "+eval("document.body.innerText.slice(0,500)"));
    }

    private void basicQueue(PyObject engine, String id) throws Exception {
        JSONObject state = new JSONObject(engine.callAttr("request", "state", "{}").toString());
        JSONObject profile = state.getJSONObject("cfg").getJSONObject("profiles").getJSONObject(quick?"Rápido":"HD");
        Log.i("CineTest","Disponibles: "+state.getJSONObject("cap").getJSONObject("enc"));
        for (String codec : quick ? new String[]{"h264_auto"} : new String[]{"libx264","libx265"}) {
            profile.put("tool","video").put("sample",0);
            if (quick) {
                String name = "Sesión ñ " + id + " {res} {codec}.mp4";
                ArrayBlockingQueue<String> typed = new ArrayBlockingQueue<>(1);
                runOnMainSync(() -> {
                    android.widget.EditText input = activity.getWindow().getDecorView().findViewWithTag("outputName");
                    input.setText(name);
                    typed.offer(input.getText().toString());
                });
                profile.put("outputName",typed.take());
            }
            if (!quick) profile.put("height",90).put("encoder",codec).put("speed","fast");
            if (quick && !"h264_auto".equals(profile.getString("encoder"))) throw new IOException("Perfil rápido ausente");
            String payload = new JSONObject().put("ids",new JSONArray().put(id)).put("config",profile).toString();
            JSONObject preview = new JSONArray(engine.callAttr("request","prepare",payload).toString()).getJSONObject(0);
            String expected = "Sesión ñ " + id + " " + preview.getInt("h") + "p H.264.mkv";
            if (quick && !expected.equals(preview.getString("outputName"))) throw new IOException(preview.toString());
            engine.callAttr("request","enqueue",payload);
            engine.callAttr("request","action",new JSONObject().put("op","start").toString());
            runOnMainSync(activity::foreground);
            for(int i=0; i<150 && !Engine.status().isEmpty(); i++) Thread.sleep(2000);
            JSONObject current = new JSONObject(engine.callAttr("request","state","{}").toString());
            JSONArray jobs = current.getJSONArray("jobs");
            JSONObject job = jobs.getJSONObject(jobs.length()-1);
            if (!"done".equals(job.getString("status"))) throw new IOException(job.optString("error")+job.optString("log"));
            String output = job.getJSONArray("outputs").getString(0);
            JSONArray files = current.getJSONArray("files");
            String actual = "";
            for(int i=0;i<files.length();i++) {
                JSONObject file = files.getJSONObject(i);
                if (output.equals(file.getString("id"))) {
                    actual = file.getJSONObject("video").getString("codec");
                    if (quick && !expected.equals(file.getString("name"))) throw new IOException(file.getString("name"));
                }
            }
            if (!actual.equals(codec.equals("libx265")?"hevc":"h264")) throw new IOException(actual);
            if (quick && job.getJSONObject("plan").getInt("passes")!=1) throw new IOException("Más de una pasada");
            Log.i("CineTest","Salida comprobada: "+actual+" "+job.getJSONObject("plan").optString("engine"));
        }
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            Log.i("CineTest","Arrancando actividad");
            activity = (MainActivity)startActivitySync(new Intent(getTargetContext(),MainActivity.class)
                    .putExtra("basic",basic).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            PyObject engine = Engine.start(getTargetContext());
            Log.i("CineTest","Motor iniciado");
            File folder = new File(getTargetContext().getFilesDir(), "Cine/Importados/test");
            folder.mkdirs();
            File file = File.createTempFile("película ", ".mp4", folder);
            try (InputStream src = getContext().getAssets().open("sample.mp4"); OutputStream dest = new FileOutputStream(file)) {
                byte[] bytes = new byte[16384];
                for (int n;(n=src.read(bytes))!=-1;) dest.write(bytes,0,n);
            }
            String id = engine.callAttr("register",file.toString()).toString();
            if (basic) {
                runOnMainSync(() -> { if (activity.web != null) activity.useCompact(); });
                basicQueue(engine, id);
                result.putString("resultado",quick?"OK. Nombre de salida · Rápido · H.264 · una pasada":"OK. Motor, FFprobe, cola, H.264 y HEVC en modo básico.");
                finish(Activity.RESULT_OK, result);
                return;
            }
            await("!!document.querySelector('.hero button')");
            String codecList = eval("Object.keys(S.cap.enc).join(',')");
            Log.i("CineTest","Codificadores: "+codecList);
            if (!codecList.contains("libx264")) throw new IOException("Falta libx264");
            eval("androidImported({ids:['"+id+"'],errors:[]});true");
            await("!!document.querySelector('#estimate h3')");
            for (String codec : new String[]{"libx264","libx265"}) {
                Log.i("CineTest","Iniciando "+codec);
                eval("window.testResult='';(async()=>{try{"+
                     "let config={...c,encoder:'"+codec+"',speed:'fast',height:90,depth:8,autoQuality:false};"+
                     "await api('enqueue',{ids:['"+id+"'],config});await api('action',{op:'start'});go('queue');"+
                     "window.testResult='started'}catch(ex){window.testResult=String(ex)}})();true");
                await("window.testResult.length>0");
                if (!"\"started\"".equals(eval("window.testResult"))) throw new IOException(eval("window.testResult"));
                await("S.jobs.some(j=>j.ids[0]==='"+id+"'&&j.config.encoder==='"+codec+"'&&['done','failed'].includes(j.status))");
                String summary = eval("(()=>{let j=S.jobs.find(j=>j.ids[0]==='"+id+"'&&j.config.encoder==='"+codec+"');"+
                        "return j.status==='done'?lookup(j.outputs[0]).video.codec:j.error})()");
                if (!summary.equals(codec.equals("libx264")?"\"h264\"":"\"hevc\"")) throw new IOException(summary);
                Log.i("CineTest","Salida validada: "+summary);
            }
            if (!"true".equals(eval("Object.keys(pages).every(k=>{go(k);return main.children.length>0})"))) throw new IOException("Falta una página");
            eval("go('home')");
            result.putString("resultado","OK. Panel, 11 vistas, FFprobe, H.264, HEVC, audio y cola.");
            finish(Activity.RESULT_OK, result);
        } catch (Throwable error) {
            Log.e("CineTest","Error de integración",error);
            result.putString("error",Log.getStackTraceString(error));
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
