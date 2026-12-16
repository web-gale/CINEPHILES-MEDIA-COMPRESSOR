# CINEPHILES MEDIA COMPRESSOR · Verificación de Android 1.0.1

Para la nueva versión consulta [pruebas y rendimiento de la 1.0.2](RENDIMIENTO.md).

**CINEPHILES ORIGINALS — BY ALVARO G.**

## Paquete de instalación

- Identificador `com.cinephiles.compressor`, versión 2, mínimo API 26, destino API 35.
- APK universal de 89 347 377 bytes. SHA-256 `e45a45dec0c25dca9cb870f8be03ee67c175396b37d3bd9870c4ef065496b543`.
- El verificador de Android confirmó las firmas v2 y v3, y `zipalign` aprobó la alineación. El análisis ELF verificó las dependencias del motor y los símbolos WebP en ambas arquitecturas. Las bibliotecas ARM64 tienen alineación de al menos 16 KB.
- El manifiesto carece de permiso de Internet. La actividad usa recursos del paquete y un enlace interno con el motor. Se conserva el diseño compartido de las 11 vistas. La recuperación usa controles nativos y ofrece un subconjunto de operaciones.
- Se instaló el APK firmado en un emulador AOSP x86‑64 con Android 12 como actualización de la 1.0.0.

## Motor multimedia

En la primera compilación de Android 12 se ejecutaron los binarios instalados con `smoke-native.sh`, independientemente de la actividad. FFprobe confirmó las dos salidas de la muestra sintética de un segundo.

| Vídeo | Contenedor | Resolución | Audio | Duración | Bytes |
|---|---|---|---|---|---|
| H.264 | MKV | 160 × 90 | AAC estéreo | 1,044 s | 36 227 |
| HEVC | MKV | 160 × 90 | AAC estéreo | 1,044 s | 40 378 |

Estas cifras solo sirven para verificar la codificación y la lectura de los archivos. No permiten predecir el ahorro en una película.

## Comprobaciones en Linux

- Pasaron las 15 pruebas de regresión del motor compartido y el recorrido de la versión de escritorio con Chromium. Se detallan en [el informe del motor](../docs/PRUEBAS.md).
- `python3 -m tests.mobile` comprobó el adaptador Python de Android con una ruta con tilde y emoji, rechazo de rutas externas, dos tareas H.264 y HEVC, protección de la entrada, resolución de nombres repetidos y confinamiento de la carpeta de salida.
- `python3 -m tests.bridge` ejecutó en Chromium la interfaz móvil de 390 píxeles de ancho con la política de seguridad de la actividad. Usó el motor compartido y una implementación de prueba del enlace Java. Pasaron la apertura del panel, importación desde el motor, proceso de la cola, solicitud de exportación y navegación sin desbordamientos horizontales en las 11 vistas. La prueba no interactúa con el selector de Android.

## Prueba de integración de la versión 1.0.0 en Android

Se usaron emuladores AOSP x86‑64 por software, sin aceleración KVM. La velocidad observada no es representativa de un teléfono.

| Prueba | Resultado |
|---|---|
| Android 12, API 31 | Instalación y arranque correctos. Se verificó visualmente la portada y la apertura del modo básico. |
| Cola del APK en Android 12 | La prueba de instrumentación `Smoke` con `-e basic true` terminó con código Android `RESULT_OK` (−1). El motor integrado registró la muestra sintética, consultó sus pistas con FFprobe y completó dos trabajos con salidas H.264 y HEVC verificadas. La muestra se introdujo desde los recursos de prueba. |
| Android 15, API 35 | Instalación correcta. Tras el fallo del renderizador, la actividad de la versión 1.0.0 abrió el modo básico de forma automática. Se verificó visualmente la recuperación. |
| Interfaz completa en Android | No se pudo validar en los emuladores. El proceso de renderizado de Android System WebView 91 y 124 terminó con SIGTRAP. Una aplicación independiente de control con una página HTML mínima y una suma en JavaScript también produjo el fallo de WebView en Android 15. |
| Prueba de interfaz en Android 15 | Al activarse la recuperación, el APK auxiliar de pruebas intentó acceder a la vista ya destruida y abortó. Se corrigió el diagnóstico en el código de pruebas y se recompiló el auxiliar. No se contabiliza como prueba superada. El auxiliar no se incluye en el APK de usuario. |

El resultado del modo básico de Android 12 fue `OK. Motor, FFprobe, cola, H.264 y HEVC en modo básico.` Los 86 archivos nativos de x86‑64 de la versión final son idénticos byte por byte a los de la prueba independiente de los binarios.

## Actualización 1.0.1

En una segunda prueba de la 1.0.0, la selección manual de una muestra dejó cero archivos seleccionados y el estado de la cola ocultó el error. La 1.0.1 conserva los errores de importación junto al selector y aumenta a 240 s el límite de FFprobe en Android. Ahora intenta verificar las profundidades y los codificadores de CPU en una sola ejecución. Ante un fallo vuelve a probarlos individualmente. Se repitieron las 15 pruebas del motor y las dos pruebas de los adaptadores en Linux, todas correctas.

La instalación sobre la 1.0.0 terminó con éxito. Se verificó el acceso directo a la actividad con el parámetro de modo básico en el emulador de Android 12. La presentación del acceso directo depende del lanzador. El arranque de ese modo omite WebView.

### Prueba manual de principio a fin en Android 12 con la 1.0.1

1. El selector de documentos del sistema abrió Descargas. La aplicación mostró el estado de copia y análisis, y luego «1 archivo seleccionado». Conservó los dos resultados de la versión anterior. En este emulador se activó la comprobación individual de los codificadores.
2. Desde **Procesar la cola**, se confirmó el perfil HD. El vídeo de 160 × 90 mantuvo su resolución. La lista de resultados mostró el nuevo archivo MKV.
3. Se eligió Movies como destino con el selector del sistema. Tras pulsar Guardar, se recuperó la copia exportada del emulador y se comprobó con FFprobe y una decodificación completa con FFmpeg sin errores. La salida fue HEVC, AAC estéreo, 160 × 90, 1,044 s y 29 580 bytes. La entrada ocupaba 20 808 bytes. En esta muestra tan corta la salida creció un 42,16 %. La calidad constante no implica una reducción de tamaño garantizada.
4. Se volvió a pulsar Guardar y se generó otro archivo con el sufijo (1). Ambos MKV tenían el mismo SHA-256. Se comparó la entrada en Descargas con la muestra original y sus hashes coincidieron.

| Archivo | SHA-256 |
|---|---|
| Entrada original y entrada tras exportar | `6d80cfedead4b19bf15eefc82cad5848eb37afcd577b7fa8cbd917e287aa8b2c` |
| Cada una de las dos exportaciones | `5f4d1c68bddec310c671a39ae4c47aae2c99248fecf73bc2f7f5e623846158a0` |

## Límites de la verificación

Falta comprobar el funcionamiento completo en un teléfono ARM64, en hardware con páginas de 16 KB y en sesiones prolongadas con películas reales. Tampoco se verificaron en el teléfono la gestión de permisos tras reiniciar, las restricciones de batería y temperatura ni la entrega de notificaciones. La edición de Android no activa aceleración MediaCodec. La selección de codificadores depende del diagnóstico local.
