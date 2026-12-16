package com.cinephiles.compressor;

import android.graphics.*;
import android.view.*;
import android.widget.*;
import android.app.AlertDialog;
import com.chaquo.python.PyObject;
import org.json.*;
import java.io.*;
import java.util.*;

/**
 * Native startup and recovery view. The same queue stays alive if the Android
 * WebView renderer is unavailable. All file operations use the system picker.
 */
final class QuickPanel extends ScrollView {
    private final MainActivity host;
    private final LinearLayout layout;
    private final TextView status, selection;
    private final Button basic;
    private final Spinner profiles;
    private final EditText outputName;
    private final LinearLayout outputs;
    private final ProgressBar progress;
    private JSONArray ids = new JSONArray();
    private boolean compact, ready, loading;
    private JSONObject state;
    private int renderedRevision = -1;

    QuickPanel(MainActivity activity) {
        super(activity);
        host = activity;
        setFillViewport(true);
        setBackgroundColor(0xff090c12);
        layout = new LinearLayout(host);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setPadding(dp(22),dp(48),dp(22),dp(38));
        addView(layout);
        ImageView banner = new ImageView(host);
        try (InputStream in = host.getAssets().open("reel.webp")) {
            banner.setImageBitmap(BitmapFactory.decodeStream(in));
        } catch (IOException ignored) { banner.setImageResource(R.drawable.cinephiles); }
        banner.setScaleType(ImageView.ScaleType.CENTER_CROP);
        layout.addView(banner,new LinearLayout.LayoutParams(-1,dp(128)));
        text("C I N E P H I L E S   O R I G I N A L S",11,0xffedc378);
        text("Media Compressor",28,Color.WHITE).setTypeface(Typeface.DEFAULT_BOLD);
        status = text("Preparando el motor multimedia…",15,0xffa0abbd);
        progress = new ProgressBar(host,null,android.R.attr.progressBarStyleHorizontal);
        progress.setIndeterminate(true);
        layout.addView(progress,new LinearLayout.LayoutParams(-1,dp(12)));
        basic = button("Abrir modo básico",v -> host.useCompact());
        basic.setVisibility(GONE);
        postDelayed(()->basic.setVisibility(compact?GONE:VISIBLE),8000);
        selection = new TextView(host);
        profiles = new Spinner(host);
        outputName = new EditText(host);
        outputName.setTag("outputName");
        outputName.setHint("Automático · sin extensión");
        outputName.setHintTextColor(0xffa0abbd);
        outputName.setTextColor(Color.WHITE);
        outputName.setSingleLine(true);
        outputName.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_DONE);
        outputs = new LinearLayout(host);
        outputs.setOrientation(LinearLayout.VERTICAL);
    }

    private int dp(int units) { return Math.round(getResources().getDisplayMetrics().density*units); }

    private TextView text(String value,int size,int color) {
        TextView view = new TextView(host);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setText(value);
        view.setPadding(0,dp(12),0,dp(6));
        layout.addView(view);
        return view;
    }

    private Button button(String label, OnClickListener onClick) {
        Button view = new Button(host);
        view.setText(label);
        view.setAllCaps(false);
        view.setTextColor(0xff0e121b);
        view.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xffedc378));
        view.setOnClickListener(onClick);
        layout.addView(view,new LinearLayout.LayoutParams(-1,dp(54)));
        return view;
    }

    void error(String message) {
        status.setText(message);
        progress.setIndeterminate(false);
    }

    void compact() {
        if (compact) return;
        compact = true;
        basic.setVisibility(GONE);
        text("Modo básico · Android",18,0xff52d5ee);
        text("Si la interfaz completa no abre, actualiza Android System WebView y vuelve a intentarlo.",14,0xffa0abbd);
        button("Reintentar interfaz completa", v -> host.retryFull());
        button("Seleccionar vídeos", v -> { if (!loading) host.openVideos(); });
        selection.setTextColor(Color.WHITE);
        selection.setText("Sin vídeos seleccionados");
        layout.addView(selection);
        text("Perfil de compresión",14,0xffa0abbd);
        layout.addView(profiles,new LinearLayout.LayoutParams(-1,dp(52)));
        text("Rápido usa H.264 en una pasada y conserva hasta 720p de forma predeterminada. HD prioriza el tamaño con HEVC y puede tardar más.",14,0xffa0abbd);
        TextView label = text("Nombre de salida (opcional)",15,0xff52d5ee);
        outputName.setId(View.generateViewId());
        label.setLabelFor(outputName.getId());
        layout.addView(outputName,new LinearLayout.LayoutParams(-1,dp(52)));
        button("Insertar dato en el nombre", v -> insertNameField())
            .setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xff83ddef));
        text("La extensión se añade sola. Los nombres comunes se numeran en lote. Si ya existe, se añade (1).",14,0xffa0abbd);
        button("Probar 30 segundos",v -> confirmJob(30));
        button("Procesar la cola",v -> confirmJob(0));
        button("Cancelar tarea activa", v -> {
            if (state == null) return;
            JSONArray jobs = state.optJSONArray("jobs");
            for (int i=0;i<jobs.length();i++) {
                JSONObject job = jobs.optJSONObject(i);
                if (Arrays.asList("running","paused").contains(job.optString("status"))) {
                    new AlertDialog.Builder(host).setMessage("¿Cancelar "+job.optString("name")+"?")
                        .setPositiveButton("Cancelar tarea",(d,n)->cancel(job.optString("id")))
                        .setNegativeButton("Volver",null).show();
                    break;
                }
            }
        });
        button("Elegir destino de exportación",v->host.chooseDestination());
        text("Archivos procesados",18,Color.WHITE);
        layout.addView(outputs);
        refresh();
    }

    void importing() {
        loading = true;
        ids = new JSONArray();
        selection.setTextColor(0xff52d5ee);
        selection.setText("Copiando y analizando los archivos…");
    }

    void failed(String reason) {
        loading = false;
        selection.setTextColor(0xffffaf80);
        selection.setText("Error de importación · "+reason);
    }

    void imported(JSONObject data) {
        loading = false;
        ids = data.optJSONArray("ids");
        JSONArray errors = data.optJSONArray("errors");
        String count = ids.length()==1 ? "1 archivo seleccionado" : ids.length()+" archivos seleccionados";
        selection.setTextColor(errors.length()>0 ? 0xffffaf80 : Color.WHITE);
        if (errors.length()>0) {
            count += "\nNo se pudieron importar "+errors.length()+". "+errors.optString(0);
            android.util.Log.w("Cinephiles", errors.optString(0));
        }
        selection.setText(count);
    }

    private void insertNameField() {
        String[] fields = {"{titulo}","{res}","{codec}","{idioma}","{formato}","{firma}","{n}"};
        String[] labels = {"Título original","Resolución","Códec","Idiomas de audio","Formato","Firma","Número"};
        new AlertDialog.Builder(host).setTitle("Insertar dato")
            .setItems(labels,(d,i)->{
                String prefix = outputName.getText().toString();
                outputName.append(prefix.isEmpty() || prefix.endsWith(" ") ? fields[i] : " "+fields[i]);
            }).show();
    }

    private void confirmJob(int sample) {
        if (!ready || loading || profiles.getSelectedItem()==null) {
            host.notice("Espera a que termine la preparación de los archivos.");
            return;
        }
        boolean waiting = false;
        JSONArray jobs = state.optJSONArray("jobs");
        for (int i=0;i<jobs.length();i++)
            if ("waiting".equals(jobs.optJSONObject(i).optString("status"))) waiting = true;
        if (sample>0 && (waiting || !Engine.status().isEmpty())) {
            host.notice("Termina las tareas de la cola antes de probar una muestra.");
            return;
        }
        if (ids.length()==0 && !waiting) {
            host.notice("Selecciona un vídeo primero.");
            return;
        }
        String profile = profiles.getSelectedItem().toString();
        String name = outputName.getText().toString();
        JSONArray sources = ids;
        JSONObject snapshot = state;
        loading = true;
        Engine.workers.execute(()->{
            try {
                PyObject engine = Engine.start(host);
                JSONObject cfg = snapshot.getJSONObject("cfg").getJSONObject("profiles").getJSONObject(profile);
                JSONObject options = new JSONObject(cfg.toString()).put("tool","video").put("sample",sample)
                    .put("outputName",name)
                    .put("lang",snapshot.getJSONObject("cfg").optString("lang"));
                String payload = new JSONObject().put("ids",sources).put("config",options).toString();
                StringBuilder message = new StringBuilder();
                if (sources.length()>0) {
                    JSONArray plans = new JSONArray(engine.callAttr("request","prepare",payload).toString());
                    int shown = Math.min(3,plans.length());
                    for (int i=0;i<shown;i++) {
                        JSONObject plan = plans.getJSONObject(i);
                        message.append(plan.getString("outputName")).append("\n");
                        message.append(String.format(Locale.getDefault(),
                            "%s · %s · %d × %d · ≈ %.1f MB\n",
                            plan.getString("codec").toUpperCase(Locale.ROOT),plan.optString("engine"),
                            plan.getInt("w"),plan.getInt("h"),plan.getDouble("estimate")/1e6));
                        JSONArray warnings = plan.getJSONArray("warnings");
                        for(int n=0;n<warnings.length();n++) message.append(warnings.getString(n)).append("\n");
                    }
                    if (shown<plans.length()) message.append("Y otros ").append(plans.length()-shown).append(" archivos.\n");
                }
                message.append("Se iniciará la cola. El tamaño puede variar y la compresión puede perder detalle. Los originales quedan intactos.");
                post(()->{
                    loading = false;
                    if (host.isDestroyed() || host.isFinishing()) return;
                    new AlertDialog.Builder(host).setTitle(sample>0?"Muestra · "+profile:"CINEPHILES "+profile)
                        .setMessage(message.toString())
                        .setPositiveButton("Procesar",(d,i)->process(payload,sources.length()>0,sample))
                        .setNegativeButton("Volver",null).show();
                });
            } catch (Exception e) { post(()->{ loading=false; host.notice(e.toString()); }); }
        });
    }

    private void process(String payload, boolean selected, int sample) {
        loading = true;
        Engine.workers.execute(()->{
            try {
                PyObject engine = Engine.start(host);
                if (selected) engine.callAttr("request","enqueue",payload);
                engine.callAttr("request","action","{\"op\":\"start\"}");
                post(()->{
                    loading = false;
                    if (sample==0 && selected) {
                        ids = new JSONArray();
                        outputName.setText("");
                    }
                    selection.setText(sample==0?"Cola iniciada":"Muestra en cola · selección conservada");
                    host.foreground();
                    fullScroll(FOCUS_UP);
                });
            } catch (Exception e) { post(()->{ loading=false; host.notice(e.toString()); }); }
        });
    }

    private void cancel(String id) {
        Engine.workers.execute(()->{
            try {
                Engine.start(host).callAttr("request","action",new JSONObject().put("op","cancel").put("id",id).toString());
            } catch (Exception e) { post(()->host.notice(e.toString())); }
        });
    }

    private void refresh() {
        if (host.isDestroyed()) return;
        Engine.workers.execute(()->{
            try {
                PyObject engine = Engine.start(host);
                String active = Engine.status();
                JSONObject snapshot = new JSONObject(engine.callAttr("request","state","{}").toString());
                post(()->{
                    if (host.isDestroyed()) return;
                    state = snapshot;
                    if (!ready) {
                        JSONObject cfg = state.optJSONObject("cfg");
                        ArrayList<String> names = new ArrayList<>();
                        cfg.optJSONObject("profiles").keys().forEachRemaining(names::add);
                        profiles.setAdapter(new ArrayAdapter<>(host, android.R.layout.simple_spinner_dropdown_item,names));
                        profiles.setSelection(Math.max(0,names.indexOf(cfg.optString("profile"))));
                        ready = true;
                    }
                    progress.setIndeterminate(!active.isEmpty());
                    status.setText(active.isEmpty()?"Motor local preparado":active);
                    if (renderedRevision!=state.optInt("revision")) showJobs();
                    postDelayed(this::refresh,2400);
                });
            } catch (Exception e) { post(()->error(e.toString())); }
        });
    }

    private void showJobs() {
        outputs.removeAllViews();
        renderedRevision = state.optInt("revision");
        JSONArray jobs = state.optJSONArray("jobs");
        JSONArray files = state.optJSONArray("files");
        Map<String,String> names = new HashMap<>();
        for (int i=0;i<files.length();i++) {
            JSONObject item = files.optJSONObject(i);
            names.put(item.optString("id"),item.optString("name"));
        }
        for (int i=jobs.length()-1;i>=0;i--) {
            JSONObject job = jobs.optJSONObject(i);
            if ("failed".equals(job.optString("status"))) {
                TextView message = new TextView(host);
                message.setText(job.optString("name")+" · "+job.optString("error"));
                message.setTextColor(0xffffaf80);
                outputs.addView(message);
            }
            if ("done".equals(job.optString("status"))) {
                JSONObject stats = job.optJSONObject("progress");
                if (stats!=null) {
                    TextView details = new TextView(host);
                    details.setTextColor(0xffa0abbd);
                    details.setText(String.format(Locale.getDefault(),"%s · %d s · %.2f MB",
                        job.optJSONObject("plan").optString("engine",""),stats.optInt("elapsed"),job.optLong("resultSize")/1e6));
                    outputs.addView(details);
                }
            }
            JSONArray results = job.optJSONArray("outputs");
            if (results == null) continue;
            for (int j=0;j<results.length();j++) {
                String id = results.optString(j);
                Button button = new Button(host);
                button.setAllCaps(false);
                button.setText("Guardar · "+names.get(id));
                button.setOnClickListener(v->host.exportFile(id));
                outputs.addView(button);
            }
        }
    }
}
