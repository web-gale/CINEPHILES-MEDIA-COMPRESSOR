# CINEPHILES MEDIA COMPRESSOR para Android

**CINEPHILES ORIGINALS — BY ALVARO G.**

Aplicación Android instalable con interfaz en español. Incluye el motor de Python 3.12 mediante Chaquopy, SQLite, FFmpeg y FFprobe. La actividad usa Android System WebView para dibujar los recursos locales, junto con selectores, portapapeles, notificaciones y almacenamiento de Android. No se inicia el servidor de escritorio ni se requiere navegador externo, Termux, cuenta o conexión. El manifiesto no pide permiso de Internet.

## Instalación

1. Usa un teléfono Android de 64 bits ARM64, o un equipo Android x86‑64, con Android 8.0 o posterior y Android System WebView actualizado. El componente viene con Android y se actualiza desde la tienda del dispositivo. No hay variante de 32 bits.
2. Abre el APK desde Archivos. Si Android lo solicita, concede el permiso para instalar desde esa fuente de confianza. Puedes volver a desactivarlo después. No desactives Play Protect.
3. Abre CINEPHILES MEDIA COMPRESSOR. El primer arranque prepara el entorno privado y prueba codificadores reales. No instales Python, FFmpeg ni ningún paquete adicional.
4. Configura la carpeta donde quieres exportar las copias y permite notificaciones si lo deseas. El proceso usa un servicio en primer plano durante la conversión.

El APK universal ocupa 89,36 MB (85,22 MiB). Para instalarlo y preparar el motor, reserva unos 400 MB libres además del espacio de los vídeos. Es una recomendación de margen. El consumo real varía con la versión del sistema. Como ejemplo, si importas una película de 2 GB y generas una salida de 700 MB, el teléfono puede necesitar otros 3,4 GB libres durante la exportación, entre la copia de entrada y las dos copias del resultado.

## Primer uso y protección de originales

- **Añadir archivos** abre el selector de documentos del sistema. **Abrir carpeta** importa recursivamente las extensiones reconocidas de la carpeta autorizada. Elige archivos locales. Los proveedores de almacenamiento externos de Android pueden necesitar su propia conexión para material alojado en la nube.
- La app importa **copias privadas** para mantener el acceso al reiniciar, admitir búsquedas de FFmpeg y evitar cambios en el origen. La biblioteca, los resultados, los renombrados, la base SQLite y los informes permanecen dentro de los datos de la app hasta exportarlos. Ten espacio libre para las entradas, las salidas y una copia exportada.
- Selecciona **Rápido** y genera primero una muestra de 30 s. Para iniciar toda la cola, pulsa **Procesar ahora**. Los tiempos y el consumo térmico dependen del teléfono. Para priorizar velocidad prueba una sola tarea con el modo Equilibrado. El modo Ahorro limita el número de hilos y puede tardar más. El comportamiento en segundo plano también depende de las restricciones del fabricante.
- Abre **Cola de tareas → Resultados → Guardar en dispositivo**. Si aún no elegiste carpeta, crea o selecciona una subcarpeta escribible con el selector de Android. Cada exportación crea un documento nuevo. También puedes guardar desde **Ficha**. Se recuerda el destino. Cambia o retira esa preferencia en Configuración.
- Antes de desinstalar o borrar datos, **exporta y comprueba** los resultados, fichas y ajustes que quieras conservar. La exportación de ajustes no incluye los medios ni la base de datos. Desinstalar elimina las copias privadas.
- El botón Atrás cierra la ventana activa, vuelve al panel o envía la app al fondo. Al reiniciar tras una interrupción, revisa las tareas pendientes antes de reanudar.
- Los perfiles, opciones de calidad, herramientas, métricas, plantillas y estadísticas se explican en [el manual compartido](../docs/MANUAL.md). Las indicaciones de importación y rutas de escritorio se sustituyen en Android por las de esta página.

## Nombre de salida desde la versión 1.0.3

- **Interfaz completa**. En **Comprimir vídeo → Resultado**, escribe el nombre y revisa la vista previa antes de iniciar la tarea.
- **Modo básico**. Escribe el nombre debajo de **Perfil de compresión**. Pulsa **Procesar la cola** y revisa el nombre en la confirmación. Usa **Volver** para modificarlo.
- La extensión es automática. Puedes dejar el campo vacío, añadir datos del vídeo o numerar varios episodios. Consulta los [ejemplos de nombres y lotes](../docs/MANUAL.md#nombre-de-salida).

## Perfil Rápido desde la versión 1.0.2

- Instala la actualización sobre la versión anterior, sin borrar los datos. Los trabajos ya guardados conservan su configuración. Para acelerar una tarea antigua, cancélala si está activa y crea otra a partir del vídeo de la biblioteca con **Rápido**. En el modo básico vuelve a seleccionar el original. Reintentar la tarea anterior conserva sus parámetros.
- En modo básico, selecciona el vídeo y pulsa **Probar 30 segundos** con la cola vacía. La selección se conserva. Revisa la imagen y el sonido de la muestra exportada antes de usar **Procesar la cola**. En la interfaz completa existe el botón **Muestra 30 s**. En ambos casos la muestra usa la tasa estimada para el archivo completo.
- Rápido usa H.264 de 8 bits en una pasada. Con el perfil sin modificar conserva la resolución hasta 720p. No amplía vídeos pequeños. El bitrate automático intenta dejar alrededor del 70 % del tamaño original, con un límite por píxel y un mínimo de 64 kb/s de vídeo. El tamaño puede desviarse. Las escenas difíciles y los originales con poco bitrate pueden perder detalle. HD conserva la alternativa HEVC de calidad constante.
- En Android 10 y posteriores se consulta MediaCodecList. Cada sesión exige que un codificador identificado como hardware produzca una muestra H.264 de 640 × 360 que FFprobe pueda leer. Las dimensiones y tasas no admitidas usan CPU. Si la codificación por hardware falla o el resultado no pasa la validación, se intenta la conversión por CPU, en otro directorio temporal. Se mantienen el archivo original y el historial.
- El panel indica **MediaCodec** o **CPU · x264** para esta ruta. La velocidad 1× equivale a tiempo real. A 2×, procesar una hora de vídeo requiere unos 30 minutos si se mantiene esa velocidad. El calentamiento y las demás tareas pueden cambiarla. La estimación de tiempo restante depende de los datos de FFmpeg.
- El primer inicio tras actualizar puede tardar más. La app conserva la detección de los codificadores de software entre aperturas y la invalida si cambia la instalación o la versión del sistema. El hardware se comprueba de nuevo en cada ejecución.

## Recuperación

Desde la versión 1.0.1 puedes abrir el modo básico directamente desde un lanzador que admita accesos directos. Mantén pulsado el icono de la aplicación y elige **Modo básico** antes de iniciar la app. Así se omite el arranque de WebView. Para volver usa **Reintentar interfaz completa**. Durante la importación, espera a que el indicador muestre al menos un archivo seleccionado. Si ocurre algún problema, los detalles quedan bajo el botón de selección.

Durante el arranque aparece una portada nativa. Si la preparación tarda más de ocho segundos, ofrece **Abrir modo básico**. Esta vista también se activa si el sistema pierde el proceso de la interfaz integrada. Usa controles nativos para importar copias, elegir un perfil de vídeo, procesar la cola, cancelar la tarea activa y guardar los resultados. El motor debe terminar de inicializarse para poder procesar. El modo básico no contiene las herramientas avanzadas ni los apartados de aportes. Para recuperarlos, actualiza Android System WebView y pulsa **Reintentar interfaz completa**. Cerrar y volver a abrir la aplicación conserva la cola.

## Compilar desde el código fuente

Se usaron Linux x86‑64, JDK 17, Gradle 8.10.2, Android SDK Platform 35, Build Tools 35.0.0, Python 3.12, NDK r27c y GNU readelf. El SDK debe estar configurado en ANDROID_HOME y sus Build Tools en PATH. La preparación de dependencias sí requiere Internet. Desde este directorio:

```sh
python3 prepare.py
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/27.2.12479018"
bash webp16.sh
gradle :app:assembleRelease
```

La preparación verifica SHA-256 de dos AAR, selecciona las dependencias ELF transitivas para ambos ABI y mantiene intactos los ejecutables. El segundo script compila desde la versión 1.6.0 de libwebp las bibliotecas ARM64 de WebP, WebPMux y SharpYUV con alineación de 16 KB. El código compartido se sincroniza desde el directorio superior. Para una sola arquitectura se puede añadir `-Pabis=arm64-v8a`. No cambies el nombre del paquete ni el certificado si necesitas instalar una actualización sobre una copia existente. Android exige un número de versión mayor para las actualizaciones distribuidas.

Para firmar una compilación propia, usa un almacén privado con alias cinephiles y la misma contraseña de clave y almacén. Guarda la contraseña en un archivo protegido y ajeno al repositorio. Para crear una clave de desarrollo puedes utilizar el comando interactivo de Java.

```sh
keytool -genkeypair -keystore "$HOME/cinephiles.jks" -alias cinephiles -keyalg RSA -keysize 3072 -validity 10000
export KEYSTORE="$HOME/cinephiles.jks"
export PASS_FILE="$HOME/.cinephiles-signing-pass"
sh sign.sh
python3 verify_apk.py
```

El archivo resultante es `app/build/CINEPHILES.apk`. El script verifica firma y alineamiento. El código fuente distribuido no incluye claves privadas. Una firma distinta no permite actualizar la instalación entregada. Guarda una copia de los datos exportados antes de cambiar de firma.

## Prueba instrumental

Usa solo un emulador de prueba desechable. El APK auxiliar se firma con la misma clave, instala una muestra sintética de un segundo en la biblioteca y ejecuta la actividad y el motor a través del puente de Android. No forma parte de la aplicación distribuida.

```sh
gradle :app:assembleReleaseAndroidTest
sh sign.sh app/build/outputs/apk/androidTest/release/app-release-androidTest.apk app/build/test.apk
adb install -r app/build/CINEPHILES.apk
adb install -r app/build/test.apk
adb shell am instrument -w com.cinephiles.compressor.test/com.cinephiles.compressor.Smoke
```

Para probar la cola junto con el modo básico, añade la opción `-e basic true` después de `-w` en el último comando. Para probar Rápido y el nombre de salida sin WebView, usa `-e basic true -e quick true`. La prueba introduce la muestra desde los recursos del paquete de pruebas, sin interactuar con el selector de archivos del usuario.

Desde la raíz del repositorio, `python3 -m tests.mobile` ejercita el adaptador de Python con FFmpeg y FFprobe del equipo. `python3 -m tests.bridge` usa Chromium y Playwright para recorrer las vistas móviles con una implementación de prueba del enlace Java. Consulta [el informe de verificación](PRUEBAS.md) para distinguir el alcance de cada prueba.

Para comprobar los binarios multimedia del APK instalado de forma independiente de la interfaz, usa `sh smoke-native.sh` en un emulador desechable. Se usa el directorio temporal de pruebas del emulador. Si hay varios dispositivos, define ANDROID_SERIAL de antemano.

## Dependencias y alcance

- Android Gradle Plugin 8.8.2, Chaquopy 17.0.0 y Python 3.12. Fuentes en [Chaquopy](https://github.com/chaquo/chaquopy) y [CPython](https://github.com/python/cpython).
- Ejecutables de FFmpeg 7.1 y bibliotecas nativas obtenidos de [youtubedl-android 0.18.1](https://github.com/JunkFood02/youtubedl-android/tree/0.18.1), artefactos `io.github.junkfood02.youtubedl-android:ffmpeg` y `library` en Maven Central. Solo se empaquetan las bibliotecas necesarias y los ejecutables de procesamiento. La aplicación no incluye el descargador. Las rutas de compilación de algunas bibliotecas mencionan Termux, sin dependencia de esa aplicación instalada.
- La compilación de FFmpeg incluye componentes GPL como x264 y x265. Consulta [FFmpeg](https://ffmpeg.org/legal.html), las recetas del distribuidor y [las licencias de Termux Packages](https://github.com/termux/termux-packages). Antes de redistribuir públicamente, reúne y ofrece el código fuente correspondiente de todos los componentes con sus licencias y revisa las obligaciones de distribución y patentes aplicables.
- La alineación de las bibliotecas nativas ARM64 se comprueba durante la verificación estructural. No hay pruebas en hardware de 16 KB. Los perfiles de escritorio para GPU dedicada no aparecen si Android no ofrece esos codificadores. El perfil Rápido incorpora MediaCodec para H.264 en dispositivos Android compatibles.

## Estado de validación

La versión 1.0.0 se instaló en emuladores de Android 12 y 15. El modo básico completó la prueba de compresión en Android 12. Se verificó la actualización de 1.0.2 a 1.0.3 en Android 12 con el mismo certificado. El renderizador de WebView de ambos emuladores falló, lo que impidió validar las once vistas dentro de Android. Las vistas se probaron con Chromium en Linux. La prueba en teléfono ARM64 sigue pendiente. Consulta [las mediciones de la 1.0.2](RENDIMIENTO.md) y [los resultados de la 1.0.3](PRUEBAS.md) antes de usar el programa para un lote grande.
