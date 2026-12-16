package com.cinephiles.compressor;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;
import com.chaquo.python.PyObject;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.util.*;

final class Storage {
    private final Context app;
    private final ContentResolver resolver;
    private final SharedPreferences prefs;
    private static final long MARGIN = 16L << 20;

    Storage(Context app) {
        this.app = app;
        resolver = app.getContentResolver();
        prefs = app.getSharedPreferences("storage", Context.MODE_PRIVATE);
    }

    String folder() { return prefs.getString("output", ""); }

    void choose(Uri tree) {
        String old = folder();
        if (tree != null) {
            resolver.takePersistableUriPermission(tree, Intent.FLAG_GRANT_READ_URI_PERMISSION |
                    Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        }
        prefs.edit().putString("output", tree == null ? "" : tree.toString()).apply();
        if (!old.isEmpty() && !old.equals(folder())) {
            try { resolver.releasePersistableUriPermission(Uri.parse(old),
                    Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION); }
            catch (SecurityException ignored) { }
        }
    }

    private void scan(Uri tree, String parent, Set<String> visited, List<Uri> items, Set<String> formats) throws IOException {
        if (!visited.add(parent)) return;
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, parent);
        String[] projection = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE};
        List<String> dirs = new ArrayList<>();
        try (Cursor cursor = resolver.query(children, projection, null, null, null)) {
            if (cursor == null) throw new IOException("No se pudo leer la carpeta");
            while (cursor.moveToNext()) {
                String id = cursor.getString(0);
                String name = cursor.getString(1);
                if (Document.MIME_TYPE_DIR.equals(cursor.getString(2))) dirs.add(id);
                else if (name != null && formats.contains(extension(name)))
                    items.add(DocumentsContract.buildDocumentUriUsingTree(tree,id));
            }
        }
        for (String dir: dirs) scan(tree, dir, visited, items, formats);
    }

    private static String extension(String name) {
        return name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
    }

    private String importOne(Uri uri, PyObject module) throws IOException {
        if (!"content".equals(uri.getScheme())) throw new IOException("Origen no válido");
        String name = "medio";
        long size = -1;
        try (Cursor row = resolver.query(uri, new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE}, null,null,null)) {
            if (row != null && row.moveToFirst()) {
                if (!row.isNull(0)) name = row.getString(0);
                if (!row.isNull(1)) size = row.getLong(1);
            }
        }
        name = name.replace('/','_').replace((char)92,'_').replace((char)0,'_');
        if (name.isEmpty() || name.equals(".") || name.equals("..")) throw new IOException("Nombre no válido");
        File dir = new File(app.getFilesDir(), "Cine/Importados/" + UUID.randomUUID());
        if (!dir.mkdirs()) throw new IOException("No se pudo crear el directorio de importación");
        File file = new File(dir, name);
        boolean keep = false;
        try {
            if (size > dir.getUsableSpace() - MARGIN) throw new IOException("Espacio insuficiente para " + name);
            try (InputStream in = resolver.openInputStream(uri); OutputStream out = new FileOutputStream(file)) {
                if (in == null) throw new IOException("No se pudo abrir " + name);
                byte[] buffer = new byte[256*1024];
                long total = 0;
                for (int n; (n=in.read(buffer)) != -1;) {
                    if ((total % (8 << 20)) == 0 && dir.getUsableSpace() < MARGIN)
                        throw new IOException("Espacio insuficiente");
                    out.write(buffer, 0, n);
                    total += n;
                }
                if (size >= 0 && total != size) throw new IOException("Copia incompleta");
            }
            String id = module.callAttr("register", file.toString()).toString();
            keep = true;
            return id;
        } finally {
            if (!keep) { file.delete(); dir.delete(); }
        }
    }

    JSONObject load(Intent data, boolean tree) throws Exception {
        PyObject module = Engine.start(app);
        List<Uri> items = new ArrayList<>();
        if (tree) {
            Uri uri = data.getData();
            Set<String> formats = new HashSet<>(Arrays.asList(module.callAttr("extensions").toString().split(",")));
            scan(uri, DocumentsContract.getTreeDocumentId(uri), new HashSet<>(), items, formats);
        } else if (data.getClipData()!=null) {
            ClipData clip = data.getClipData();
            for (int i=0; i<clip.getItemCount(); i++) items.add(clip.getItemAt(i).getUri());
        } else if (data.getData()!=null) items.add(data.getData());
        JSONArray ids = new JSONArray(), errors = new JSONArray();
        for (Uri item : new LinkedHashSet<>(items)) {
            try { ids.put(importOne(item,module)); }
            catch (Exception e) { errors.put(e.getMessage()); }
        }
        if (items.isEmpty()) errors.put("No se encontraron archivos compatibles.");
        return new JSONObject().put("ids", ids).put("errors", errors);
    }

    String config(Uri uri) throws IOException {
        try (InputStream in = resolver.openInputStream(uri)) {
            if (in == null) throw new IOException("No se pudo leer el archivo");
            return Engine.read(in, 1024*1024);
        }
    }

    // Always create a new document. Never open an existing user file for writing.
    void export(String id, String directory) throws Exception {
        File file = new File(Engine.start(app).callAttr("media_path",id).toString());
        try (InputStream in = new FileInputStream(file)) {
            write(directory, file.getName(), in);
        }
    }

    void write(String directory, String name, InputStream stream) throws Exception {
        Uri tree = Uri.parse(directory);
        Uri root = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
        String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension(name));
        Uri target = DocumentsContract.createDocument(resolver, root, mime==null ? "application/octet-stream":mime, name);
        if (target == null) throw new IOException("No se pudo crear el documento. Elige otra carpeta.");
        try (OutputStream out = resolver.openOutputStream(target)) {
            if (out == null) throw new IOException("No se puede escribir");
            byte[] buf = new byte[256*1024];
            for (int n; (n=stream.read(buf))!=-1;) out.write(buf,0,n);
        } catch (Exception e) {
            try { DocumentsContract.deleteDocument(resolver,target); }
            catch (Exception ignored) { }
            throw e;
        }
    }
}
