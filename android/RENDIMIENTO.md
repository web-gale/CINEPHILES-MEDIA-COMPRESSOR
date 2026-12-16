# Android 1.0.2 · Perfil Rápido

La actualización conserva la firma de la 1.0.1 y utiliza el código de versión 3. La descarga universal pesa 89 355 569 bytes. SHA-256 del APK firmado `4ee834053a12a53e593dce07a55f74f8bff42a052efd551b044b0b2ddc8b1b9b`.

## Qué cambia

El nuevo perfil **Rápido** prioriza tiempo de procesamiento con H.264 en una pasada, 8 bits, AAC estéreo a 128 kb/s por pista y un máximo inicial de 720p. El tamaño es aproximado. **HD** mantiene HEVC con calidad constante. La configuración inicial de Android pasa a Rápido si existe x264 y el perfil inicial anterior era HD sin modificar. Se respetan los perfiles personalizados y los trabajos en cola. Para usar el perfil nuevo hay que crear una tarea nueva.

En Android 10 o posterior, la aplicación pregunta al sistema por codificadores H.264 de hardware. Para aceptar uno, FFmpeg debe codificar una muestra y FFprobe debe leer seis fotogramas a 640 × 360. La prueba se hace de nuevo al abrir el proceso. Se admite esa resolución y otras alineadas a múltiplos de 16, dentro de los límites de dimensiones, FPS y tasa del perfil. La aplicación usa x264 por CPU cuando no encuentra un dispositivo válido o la configuración queda fuera de esos límites. Si falla la codificación de hardware o la validación de su salida, se vuelve a iniciar por CPU con un directorio temporal diferente. El registro conserva la razón del cambio.

En modo básico, **Probar 30 segundos** procesa una muestra de cada vídeo seleccionado. Empieza con un solo vídeo y la cola vacía. El diálogo muestra los parámetros y la estimación para los tres primeros archivos. El indicador de progreso muestra el motor, la velocidad y el tiempo restante cuando FFmpeg proporciona datos.

## Comparación en Linux x86‑64 por CPU

Se comparó el perfil HD de la versión 1.0.1 con Rápido de la 1.0.2. Se usó la misma muestra sintética de 30 segundos, H.264 640 × 360 a 24 FPS con AAC estéreo, 653 kb/s en total y 2 450 325 bytes. El entorno disponía de una cuota equivalente a cuatro CPU. Se alternaron tres ejecuciones por perfil. La medición comienza al iniciar la cola y termina al salir la tarea activa, incluyendo verificación y publicación local. No incluye la importación ni el arranque.

| Medida | HD · HEVC | Rápido · H.264 |
|---|---:|---:|
| Tiempo en segundos | 7,72 / 7,71 / 7,21 | 1,34 / 1,36 / 1,29 |
| Mediana | 7,71 s | 1,34 s |
| Salida | 2 702 593 bytes | 1 687 538 bytes |
| SSIM global respecto a la entrada | 0,9675 | 0,9607 |

El tiempo mediano se redujo aproximadamente un 83 % en esta prueba. Se mantuvo la resolución y la salida de Rápido ocupó un 31 % menos que la entrada. El SSIM fue algo menor y por sí solo no mide la calidad percibida. En otra muestra sintética de 12 segundos a 1080p reducida a 720p, Rápido produjo 3,85 MB y HD 2,41 MB. El ahorro y la velocidad varían con el contenido y el equipo. Los tiempos de Linux no permiten predecir los minutos que tardará un teléfono.

### Muestra reproducible

Ejecuta en un directorio vacío. El comando no reemplaza una muestra existente.

```sh
ffmpeg -n -f lavfi -i 'testsrc2=s=640x360:r=24:d=30' \
  -f lavfi -i 'sine=frequency=490:duration=30' \
  -c:v libx264 -b:v 510k -maxrate 510k -bufsize 1020k \
  -x264-params nal-hrd=cbr -threads 2 -preset veryfast \
  -c:a aac -ac 2 -b:a 128k input.mp4
```

## Verificación y límites

- Las 19 pruebas de Python incluyen el presupuesto para 360p, la migración de configuraciones, la validación del comando MediaCodec y un reintento por CPU después de provocar un error de codificador. Se probaron también el adaptador móvil de Python, la selección de Rápido con la interfaz móvil en Chromium, la exportación mediante el puente de prueba y la navegación de escritorio.
- La firma v2/v3, las bibliotecas ARM64 y x86‑64 y la alineación se verificaron con `verify_apk.py`. El certificado coincide con el de la versión anterior.
- El modo básico no depende de WebView. Sigue pendiente validar el renderizado completo en Android, la aceleración MediaCodec en hardware físico y el comportamiento térmico en una película completa. Consulta también [el historial de pruebas](PRUEBAS.md).
- La instalación de la actualización sobre 1.0.1 se verificó en un emulador de Android 12 x86‑64. La prueba instrumental `-e basic true -e quick true` abrió la actividad en modo básico, registró una muestra sintética de un segundo y terminó con `RESULT_OK`. FFprobe confirmó H.264. Se verificó una pasada y la ruta de CPU x264. Las mediciones del cuadro anterior se hicieron por separado, en Linux.
