# CINEPHILES MEDIA COMPRESSOR

**CINEPHILES ORIGINALS — BY ALVARO G.**
Desarrollador y propietario · Alvaro G.

Herramienta local en español para comprimir, convertir, comparar, organizar y registrar aportes multimedia. Los procesos y los archivos permanecen en el dispositivo. Tras instalar las dependencias, funciona sin Internet. Utiliza solo material que tengas autorización para procesar y compartir.

[Manual de usuario](docs/MANUAL.md) · [Informe de pruebas](docs/PRUEBAS.md) · [Limitaciones](docs/LIMITACIONES.md)

## Android independiente

**[Descargar el APK desde GitHub Releases](https://github.com/web-gale/CINEPHILES-MEDIA-COMPRESSOR/releases/latest)** · Android 8.0 o posterior · ARM64 y x86‑64

Desde la versión 1.0.3 puedes elegir el **Nombre de salida** antes de comprimir en ambos modos. En la interfaz completa se encuentra en **Resultado** y en el modo básico debajo del perfil. Consulta los [ejemplos de nombres y lotes](docs/MANUAL.md#nombre-de-salida).

En Android, prueba **Rápido** y una muestra de 30 segundos. Consulta [rendimiento y limitaciones de la versión 1.0.2](android/RENDIMIENTO.md).

En la sección **Assets**, elige el archivo con extensión `.apk`. Para usar el modo básico sin WebView, mantén pulsado el icono de la aplicación y elige **Modo básico** en lanzadores compatibles. Consulta el [informe de pruebas de Android](android/PRUEBAS.md) para conocer el alcance de la validación y las limitaciones de la interfaz completa.

Instala el **APK firmado** y ábrelo desde el lanzador. Funciona sin Termux, sin iniciar un servidor y sin navegador externo. Consulta la [guía Android](android/README.md) para ver los requisitos, los permisos y cómo exportar tus archivos. La versión que se ejecuta en la terminal sigue disponible como opción independiente.

## Alternativa con Termux

Esta sección solo se aplica si prefieres ejecutar la versión de escritorio en una terminal de Android. Puedes omitirla si instalas el APK.

1. Instala una versión actual de Termux desde su canal oficial de GitHub o F-Droid.
2. Descomprime el ZIP en Descargas. En Termux ejecuta `termux-setup-storage` y concede acceso si quieres trabajar en el almacenamiento compartido.
3. Entra en la carpeta donde está `run.py`. Si descomprimiste el ZIP suministrado, ejecuta lo siguiente.

```sh
cd ~/storage/downloads/CINEPHILES-MEDIA-COMPRESSOR
sh instalar-android.sh
```

El script instala mediante `pkg` solo Python o FFmpeg si faltan. Para siguientes inicios ejecuta `sh iniciar.sh` dentro del directorio. Mantén Termux activo hasta que acabe el trabajo. Si Android restringe procesos en segundo plano, mantenlo en primer plano durante la codificación. Para empezar usa una tarea, modo de ahorro y una muestra corta.

## Escritorio

Necesitas Python 3.10 o superior con SQLite y los ejecutables `ffmpeg` y `ffprobe` en PATH. Usa una versión actual con libx264, libx265, AAC y libass. FFmpeg 7.1.5 fue la versión de prueba.

- **Linux**. En Debian o Ubuntu, si faltan, instala `sudo apt install python3 ffmpeg`. Dentro de la carpeta ejecuta `sh iniciar.sh`.
- **Windows**. Con Python y FFmpeg instalados, extrae el ZIP y abre `Iniciar.cmd`. Puedes colocar los ejecutables de FFmpeg y FFprobe en `bin` dentro del proyecto. El lanzador también busca un Python en `runtime\python.exe` capaz de importar el paquete local. Si faltan herramientas, se pueden instalar desde los respectivos distribuidores o mediante `winget install Python.Python.3.12` y `winget install Gyan.FFmpeg`. Vuelve a abrir la terminal después de instalar. El paquete de código no incluye esos binarios.
- **macOS**. Con Python 3 y FFmpeg disponibles, ejecuta `sh iniciar.sh`. Sin prueba en macOS.

El arranque comprueba los codificadores con vídeos en memoria. El navegador se abre cuando termina la detección. Si no se abre, escribe `http://127.0.0.1:8791` en el navegador **del mismo dispositivo**. No expongas el servicio a la red ni lo ejecutes como administrador. Usa Ctrl+C en la terminal para cerrar. Cerrar la pestaña no detiene la cola.

```sh
python3 run.py --no-browser --port 8791 --data ~/.cinephiles
```

El argumento `--data` elige dónde guardar SQLite e importaciones. También puedes definir `CINEPHILES_DATA`. No abras dos procesos sobre la misma base. Los resultados van a `~/.cinephiles/Salidas` por defecto o a la carpeta Movies/Cinephiles en Termux si se reconoce el almacenamiento compartido. Comprueba y ajusta la ruta en **Configuración**.

## Arquitectura y dependencias

El servicio de Python solo escucha en la interfaz de bucle local. Comprueba Host, origen y una clave aleatoria por sesión en la API. El navegador muestra HTML, CSS y JavaScript locales, sin CDN ni cuentas. Usar el navegador evita distribuir Qt y permite reutilizar la misma interfaz en el teléfono y el escritorio. La interfaz y las tareas FFmpeg se ejecutan independientemente.

| Módulo | Responsabilidad |
|---|---|
| cinephiles/media.py | FFprobe, detección de codificadores, compatibilidad, calidad y presupuesto de bits |
| cinephiles/engine.py | Construcción de argumentos, validación, publicación sin reemplazo y comparación |
| cinephiles/queue.py | Lotes, límites, procesos, señales y progreso |
| cinephiles/store.py | SQLite, ajustes, aportes y reversión de nombres |
| cinephiles/server.py | API local, selector por ruta e importación de copias |
| cinephiles/web | Interfaz, icono SVG original, fondo de cine y exportaciones locales |
| tests | Pruebas de motor e integración con navegador |

No hay paquetes pip obligatorios. Para ver CPU y RAM puedes instalar `psutil` en un entorno virtual. Para las pruebas visuales automatizadas se requiere Playwright y Chromium. Consulta `requirements.txt` y el informe.

El código, documentación y recursos ocupan menos de 1 MB. Python, el navegador y FFmpeg se contabilizan aparte. Reserva al menos el tamaño de cada salida, los registros de pasadas y margen. Donde el sistema no permita enlaces duros, la publicación puede requerir el doble del tamaño de la salida. Al arrastrar archivos también se guarda una copia completa por importación.
