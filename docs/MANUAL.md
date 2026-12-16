# Manual de usuario

**¿Instalaste el APK?** Consulta primero la [guía para Android](../android/README.md). En esa edición se eligen los archivos con el selector de Android y los resultados se guardan desde la cola. Las indicaciones sobre rutas manuales se aplican al escritorio y a Termux.

## Primera compresión

1. En **Configuración**, comprueba el destino y los permisos. Selecciona una tarea simultánea si el equipo tiene recursos limitados.
2. Pulsa **Añadir archivos**. Escribe la ruta de una carpeta, pulsa **Ir** y marca archivos, o selecciona **Carpeta completa** para recorrer sus subcarpetas. En Termux puedes escribir `~/storage/shared/Movies`. Si no conoces la ruta, **Copiar archivos** abre el selector del dispositivo. La copia y el arrastre guardan los datos en `Importados` dentro del directorio de la aplicación.
3. Revisa **Ficha** para ver códecs, dimensiones, duración y pistas. La biblioteca referencia los originales seleccionados por ruta. Mantén estos archivos accesibles.
4. Elige el perfil y revisa los parámetros, el tamaño estimado y las advertencias. **Recomendar** toma el primer archivo como referencia. El perfil HD también adapta la calidad de H.264/HEVC por archivo. Editar la calidad desactiva ese ajuste. Puedes guardar los cambios en el perfil elegido.
5. Comprueba las pistas de audio y subtítulos. Prueba **Muestra 30 s** o **60 s**. **Procesar ahora** inicia toda la cola, incluidas tareas anteriores. Usa **Añadir a la cola** para dejar trabajos preparados.
6. En **Cola de tareas**, abre **Resultados** para ver la ruta, comparar o usar las salidas en aportes. Comprueba visualmente y escucha el resultado antes de archivarlo.

## Nombre de salida

En **Comprimir vídeo → Resultado**, escribe el nombre de la copia antes de añadir la tarea. En el modo básico de Android encontrarás el campo debajo del perfil. Déjalo vacío para conservar el nombre automático. El archivo original mantiene su nombre y ubicación.

- Escribe solo el nombre, sin carpetas. Si eliges MKV y escribes `Mi película.mp4`, verás `Mi película.mkv`. El contenedor seleccionado determina la extensión. Las muestras llevan el sufijo ` - muestra`.
- Pulsa **Insertar dato en el nombre** para añadir el título del archivo de origen (`{titulo}`), la altura de salida (`{res}`), el códec (`{codec}`), los idiomas de audio conocidos (`{idioma}`), el formato (`{formato}`), tu firma (`{firma}`) o un número (`{n}`). Puedes combinar estos datos con texto libre. Si el audio carece de idioma identificado, ese dato queda vacío.
- Por ejemplo, `Mi película [{res}] [{codec}]` da `Mi película [360p] [H.264].mkv` para una salida MKV de 360p en H.264. La interfaz completa actualiza la vista previa al escribir. En modo básico pulsa **Procesar la cola** y comprueba los primeros tres nombres del lote antes de confirmar. Pulsa **Volver** para corregirlos.
- En un lote, `Serie` genera `Serie - 01.mkv`, `Serie - 02.mkv` y así sucesivamente. Usa `Episodio {n}` para colocar el número o `{titulo}` para conservar el título de cada archivo. Para nombres independientes, prepara cada vídeo por separado.
- Cada tarea guarda el nombre previsto al entrar en la cola. Si está ocupado al guardar, se añade ` (1)`, ` (2)` o el siguiente número libre. En Android, el proveedor de documentos también puede ajustar el nombre al exportar. Revisa la copia en la carpeta elegida.

## Calidad y perfiles

| Perfil de fábrica | Vídeo | Altura máxima | Calidad base | Audio AAC estéreo |
|---|---|---:|---:|---:|
| Rápido | H.264 automático | 720 | Bitrate adaptativo, una pasada | 128 kb/s |
| Ultra Lite | HEVC | 480 | 30 | 96 kb/s |
| HD | HEVC | 720 | 25 adaptable | 128 kb/s |
| Premium | HEVC | 1080 | 21 | 192 kb/s |
| WhatsApp | H.264 MP4 | 720 | 24 | 128 kb/s |
| Anime | H.264 con ajuste animation | 720 | 20 | 160 kb/s |
| 4K | HEVC | 2160 | 20 | 224 kb/s |
| Original Quality | HEVC | original | 17 | 256 kb/s |
| Personalizado | H.264 | original | 23 | 128 kb/s |

El perfil Rápido prioriza el tiempo con H.264. En modo inteligente reparte un presupuesto inicial del 70 % del peso original entre vídeo, pistas y contenedor, limitado por la resolución y la tasa de fotogramas. En la interfaz completa, **Muy rápida** también está disponible en x264 y x265.

Se usa MKV excepto donde se indica MP4. La lista de motores depende de FFmpeg. Si falta un codificador de fábrica, revisa la alternativa mostrada antes de iniciar. La compatibilidad con WhatsApp depende del dispositivo y de los límites vigentes.

- **Inteligente**. Ajusta la calidad en función de la densidad de bits del archivo. Es una heurística. El valor CRF menor suele retener más detalle a cambio de archivos mayores dentro del mismo codificador. Un bitrate manual positivo sustituye al CRF. La proyección de tamaño con CRF es aproximada y puede desviarse mucho.
- **Tamaño objetivo**. La aplicación usa MB decimales y 1000 MB por GB. Reserva el 2,5 % para el contenedor, reparte los bits por duración y descuenta audio y subtítulos. Si faltan tasas se usan estimaciones. Los objetivos inviables se rechazan. Un límite bajo puede degradar escenas rápidas o con grano.
- **Reducción porcentual**. Un 60 % solicita que quede el 40 % del tamaño de entrada. Se aplica el mismo presupuesto. Para objetivos de tasa, los codificadores de CPU individuales usan dos pasadas. H.264 automático del perfil Rápido usa una pasada y puede desviarse más del objetivo. Una muestra usa la tasa calculada para la obra.
- **Opciones avanzadas**. Altura y FPS a cero respetan el original. El escalado mantiene la proporción, ajusta dimensiones pares y evita ampliar salvo autorización. La resolución mide dimensiones, el bitrate mide bits por segundo y la calidad perceptual depende también del contenido. Original Quality recodifica con pérdida.
- **Audio**. Todas las pistas se incluyen inicialmente. Para evitar recodificar elige audio original. Para otras salidas selecciona códec, tasa, estéreo o normalización. El idioma preferente, por ejemplo `spa`, prioriza la pista sin eliminar idiomas. Selecciona un archivo para editar pistas individualmente.
- **Subtítulos**. Elige pistas integradas, importa una externa y define si una debe quedar predeterminada o incrustada. La pista incrustada se dibuja en la imagen. No puede apagarse ni quedar como pista predeterminada. Los estilos de texto pueden cambiar al convertir. Usa MKV para facilitar la conservación.

## Lotes y herramientas

Para un lote común selecciona varios vídeos. Si necesitas perfiles distintos, añade cada tarea con sus parámetros antes de iniciar la cola. El orden de los archivos de una unión es el orden de selección en **Biblioteca**. Las flechas reordenan pendientes. **Detener cola** evita nuevos inicios. En sistemas compatibles puedes pausar un FFmpeg en ejecución. El registro muestra argumentos y errores, incluidas rutas locales. Reintenta tras corregir el problema o quita la tarea y créala con otros parámetros.

En **Herramientas**, elige una operación. Para cambiar de contenedor sin recodificar vídeo ni audio, selecciona copia de vídeo y audio original. Comprueba que los subtítulos sean compatibles. Para unir, usa fuentes homogéneas con la misma estructura y parámetros. En la división por copia, la duración real sigue los fotogramas clave. Para más precisión recodifica. Los tiempos se indican en segundos. La extracción de audio produce una pista por trabajo y la de subtítulos admite texto. La ficha técnica también está disponible en archivos recientes.

En **Comparar calidad** elige dos vídeos sincronizados y un instante común. Las imágenes JPEG y clips de ocho segundos son vistas previas. Para medir se procesan directamente hasta cinco segundos de ambas fuentes, con resolución y FPS de la salida y formato YUV 4:2:0 de 8 bits. SSIM, PSNR y VMAF solo se ofrecen si FFmpeg anuncia el filtro. Son indicadores parciales. Una diferencia temporal entre vídeos invalida la interpretación.

## Organización y aportes

En **Organizador** utiliza una plantilla como `{titulo} ({año}) [{res}] [{codec}] [{idioma}] -{firma}`. Se pueden incluir `{n}`, `{formato}`, `{serie}` y `{temporada}`. La extensión se conserva. Se utiliza el nombre actual sin extensión salvo que indiques título. Los datos desconocidos se dejan vacíos. La vista previa muestra rutas completas. **Confirmar renombrado** cambia los nombres en disco. **Revertir último lote** necesita los mismos archivos sin cambios y los destinos libres. Evita editar en otro programa durante la operación.

En **Aportes**, selecciona los archivos, anota aportador, organización, título y cantidades reales. Una película partida en cuatro sigue contando como una obra y cuatro archivos. Declara por separado cuántos documentos deseas contabilizar. Para reenviados se exigen autor y créditos de procedencia. Los borradores pueden copiarse o exportarse en TXT y PNG. El programa no envía mensajes. Pulsa **Confirmar entrega** únicamente después de entregar el aporte.

En **Historial y estadísticas**, filtra por persona y por día, semana o mes. La semana empieza el lunes y se usa la hora local. El tamaño procesado global suma entradas de trabajos completados, incluso muestras o repeticiones. Los aportes se calculan con la fecha de confirmación. El ahorro del panel suma solo reducciones positivas de vídeo completo y uniones.

En **Configuración** puedes cambiar firma, metas y plantillas. La de créditos reconoce `{tipo}`, `{titulo}`, `{aportador}`, `{fecha}`, `{cantidad}`, `{peso}`, `{formato}`, `{peliculas}`, `{episodios}`, `{documentos}`, `{lista}`, `{organiza}`, `{origen}` y `{firma}`. Exporta los ajustes JSON antes de restaurar los valores de fábrica. Los ajustes no incluyen medios, historial ni cola.
