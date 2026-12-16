# Informe de control de calidad

Entorno de ejecución observado en la nube · Debian 13 x86-64, Intel Xeon Platinum 8573C, 5 CPU visibles con cuota de 4, límite de memoria de 32 GiB, unos 60 GiB de disco libre al inicio. Python 3.12.14, FFmpeg y FFprobe 7.1.5, SQLite, Chromium y Playwright. Sin dispositivo de GPU utilizable.

## Pruebas repetibles

Desde el directorio que contiene run.py, con los codificadores y filtros indicados en el manual.

```sh
python3 -m unittest discover -s tests -v
python3 -m tests.browser
```

El segundo comando es opcional y necesita Playwright y Chromium. Ambos crean vídeos y directorios temporales propios. El material usado no contiene películas comerciales.

**Resultado final del motor** · 15 pruebas aprobadas, 0 fallidas y 0 omitidas en 40,598 s. Se generaron fuentes de 320×180 con dos pistas AAC y subtítulos SRT, una fuente de 65 segundos a 160×90 y archivos inválidos. Se comprobó la integridad de los bytes de la fuente principal tras cada prueba.

| Pruebas | Verificación realizada |
|---|---|
| test_encoders, test_twopass | H.264, HEVC, AV1 y VP9 por CPU, copia de audio, subtítulos, presupuesto personalizado, dos pasadas y reducción porcentual |
| test_resolution_audio_and_formats | Escala a 160×90, 10 bits, selección de idioma, subtítulo predeterminado, WebM, AVI y MOV |
| test_tools | MP4 sin recodificar vídeo, corte, audio, subtítulos, PNG, JPG, segmentos, unión, texto incrustado y externo, normalización |
| test_batch, test_batch_order_and_limits | Nombres repetidos sin reemplazo, reordenación, eliminación de pendientes y dos procesos simultáneos |
| test_cancel | Pausa, reanudación, cancelación de un FFmpeg real y limpieza de temporales |
| test_invalid, test_changed_source | Fuente inválida, contenedor incompatible, cambio externo del archivo y falta de espacio mediante simulación exclusiva de la consulta de disco |
| test_persistence | Reapertura de SQLite con ajustes y una tarea marcada en ejecución para comprobar la recuperación |
| test_rename, test_conflict | Renombrado y reversión con caracteres especiales. Bloqueo de colisiones posteriores a la vista previa |
| test_report | Créditos de origen, tipo reenviado y confirmación de entrega |
| test_sample_real, test_compare | Muestras de 30 y 60 s, fotograma, clip, SSIM y PSNR |

Durante la repetición se detectó una lectura prematura del estado del planificador al vaciarse la cola. Se sincronizó la comprobación con el cierre del lote y se repitió la batería completa.

**Integración en Chromium** · aprobada. Se inició el servidor en un puerto temporal, se importó un vídeo por ruta, se comprimió, se compararon dos fotogramas y se generó un aporte con descargas TXT y PNG verificadas. Se confirmó la entrega, se cambió al tema claro y se comprobó que las 11 pantallas no desbordaban el ancho de 390 px. Se inspeccionaron capturas del panel, compresión, comparador y configuración. El test final obtuvo SSIM 0,988981 y PSNR 40,258419 dB en su clip sintético de tres segundos. Son mediciones específicas de esa ejecución.

En otra sesión de Chromium se verificaron importación por copia, selección del 25 %, ajuste manual de calidad, guardado de perfil, navegación de las ocho operaciones, renombrado y reversión. Se comprobó la sintaxis de los dos scripts de shell y el arranque real mediante iniciar.sh.

No se probaron en la nube las plataformas, filtros y equipos ausentes ni todos los cruces de códecs y opciones. Consulta el registro de limitaciones antes de usar el programa con material importante.
