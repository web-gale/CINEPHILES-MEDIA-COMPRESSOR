package com.cinephiles.compressor;

import android.app.*;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.*;

public final class ProcessingService extends Service {
    private static final String CHANNEL = "multimedia";
    private final Handler timer = new Handler(Looper.getMainLooper());
    private int latest;

    private Notification notification(String text, boolean working) {
        PendingIntent open = PendingIntent.getActivity(this, 0,
                new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, CHANNEL).setContentTitle("CINEPHILES MEDIA COMPRESSOR")
                .setContentText(text).setSmallIcon(R.drawable.status).setContentIntent(open)
                .setOnlyAlertOnce(true).setOngoing(working).setAutoCancel(!working).build();
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        latest = id;
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Procesamiento local", NotificationManager.IMPORTANCE_LOW));
        Notification first = notification("Preparando la cola…", true);
        if (Build.VERSION.SDK_INT >= 29) {
            int type = Build.VERSION.SDK_INT >= 35 ? ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROCESSING
                    : ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC;
            startForeground(1, first, type);
        } else startForeground(1, first);
        timer.removeCallbacksAndMessages(null);
        timer.postDelayed(() -> tick(id), 1200);
        return START_NOT_STICKY;
    }

    private void tick(int id) {
        Engine.workers.execute(() -> {
            String text = Engine.status();
            boolean notify = false;
            try {
                if (text.isEmpty()) notify = Engine.start(this).callAttr("notify").toBoolean();
            } catch (Exception ignored) { }
            final boolean show = notify;
            timer.post(() -> {
                if (latest != id) return;
                NotificationManager manager = getSystemService(NotificationManager.class);
                if (text.isEmpty()) {
                    stopForeground(STOP_FOREGROUND_REMOVE);
                    if (show) manager.notify(2, notification("Cola detenida o finalizada. Revisa los resultados.", false));
                    stopSelfResult(id);
                } else {
                    manager.notify(1, notification(text, true));
                    timer.postDelayed(() -> tick(id), 2500);
                }
            });
        });
    }

    @Override public void onTimeout(int startId, int type) {
        Engine.workers.execute(() -> {
            try { Engine.start(this).callAttr("interrupt"); }
            catch (Exception ignored) { }
        });
        stopSelf();
    }
    @Override public void onDestroy() {
        latest = -1;
        timer.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent) { return null; }
}
