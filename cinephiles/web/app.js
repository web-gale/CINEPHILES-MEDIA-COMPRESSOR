'use strict'
const $ = s => document.querySelector(s),
  $$ = s => Array.from(document.querySelectorAll(s))
const main = $('main'),
  dialog = $('dialog')
dialog.addEventListener('close', () => document.body.append($('#toast')))
const pages = {
  home: 'Panel principal',
  compress: 'Comprimir vídeo',
  queue: 'Cola de tareas',
  convert: 'Conversión y herramientas',
  audio: 'Audio y subtítulos',
  compare: 'Comparar calidad',
  folder: 'Organizador',
  gift: 'Aportes',
  chart: 'Historial y estadísticas',
  settings: 'Configuración',
  info: 'Acerca de'
}
const labels = {
  waiting: 'Pendiente',
  running: 'Procesando',
  paused: 'En pausa',
  stopping: 'Cancelando',
  failed: 'Error',
  cancelled: 'Cancelada',
  done: 'Completada'
}
const tools = {
  video: 'Convertir vídeo',
  audio: 'Extraer o convertir audio',
  sub: 'Extraer subtítulos',
  cut: 'Cortar fragmento',
  join: 'Unir vídeos',
  split: 'Dividir en segmentos',
  frame: 'Extraer fotograma PNG',
  thumb: 'Generar miniatura JPG'
}
const colors = ['cyan', 'purple', 'green', 'gold']
const e = x => String(x ?? '').replace(/[&<>"']/g, k => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
} [k]))
const bytes = n => n == null ? '—' : n >= 1e9 ? (n / 1e9).toFixed(2) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : n > 0 ? Math.ceil(n / 1000) + ' KB' : '0 MB'
const time = n => n == null ? '—' : [Math.floor(n / 3600), Math.floor(n % 3600 / 60), Math.floor(n % 60)].map(x => String(x).padStart(2, '0')).join(':')
const sum = (a, f) => a.reduce((n, x) => n + f(x), 0)
const btn = (a, l, i = '', cl = '', v = '') => `<button type="button" class="${cl}" data-act="${a}" data-v="${e(v)}">${icon(i)}${l}</button>`
const box = (title, body, action = '', cls = '') => `<section class="card ${cls}"><div class="row between"><h2>${title}</h2>${action}</div>${body}</section>`
const empty = (i, l, sub = '') => `<div class="empty">${icon(i,34)}<strong>${l}</strong><span>${sub}</span></div>`
const chip = (i, c = 'cyan') => `<span class="chip ${c}">${icon(i,22)}</span>`
const field = (n, l, v = '', opts, type = 'text', extra = '') => {
  let input = opts ? `<select name="${n}" ${extra}>${(Array.isArray(opts)?opts.map(k=>[k,k]):Object.entries(opts)).map(([key,label])=>`<option value="${e(key)}" ${String(v)===String(key)?'selected':''}>${e(label)}</option>`).join('')}</select>` :
    type === 'area' ? `<textarea rows="8" name="${n}">${e(v)}</textarea>` :
    `<input name="${n}" type="${type}" value="${e(v)}" ${extra}>`
  return `<label>${l}${input}</label>`
}
const num = (n, l, v, min = 0, extra = '') => field(n, l, v, null, 'number', `min="${min}" step="any" ${extra}`)
const check = (n, l, v) => `<label class="tick"><input type="checkbox" name="${n}" ${v?'checked':''}>${l}</label>`
const read = (el = main) => Object.fromEntries([...el.querySelectorAll('[name]')].map(x => [x.name, x.type === 'checkbox' ? x.checked : x.type === 'number' ? Number(x.value) : x.value]))
const files = () => S.files.filter(x => selected.includes(x.id)).sort((a, b) => selected.indexOf(a.id) - selected.indexOf(b.id))
const lookup = id => S.files.find(x => x.id === id)
const pending = () => S.jobs.filter(j => ['running', 'waiting', 'paused', 'stopping'].includes(j.status))
const done = () => S.jobs.filter(j => j.status === 'done')
let S, selected = [],
  page = 'home',
  c, profile, toastTimer, folderPath = '',
  picked = new Set(),
  pickerMode, reportId, renameDraft, comparison = {},
  urls = [],
  rev = 0

function toast(text, err = false) {
  const t = $('#toast')
  if (dialog.open) {
    dialog.append(t)
  } else document.body.append(t)
  t.textContent = text;
  t.className = err ? 'show error' : 'show'
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.className = '', err ? 9000 : 3600)
}

function modal(title, body) {
  document.body.append($('#toast'))
  dialog.innerHTML = `<div class="row between"><h2>${title}</h2>${btn('close','','close','bare')}</div>${body}`
  if (!dialog.open) dialog.showModal()
}
async function api(path, data = {}, upload = false) {
  if (window.CineAndroid) return androidApi(path, data)
  const headers = {
    'X-Cine': $('meta[name=token]').content
  }
  if (upload) headers['X-Name'] = encodeURIComponent(data.name)
  const r = await fetch('/api/' + path, {
    method: 'POST',
    headers,
    body: upload ? data : JSON.stringify(data)
  })
  if (r.status === 403) throw Error('La sesión ha cambiado. Recarga la página.')
  if (!r.ok) throw Error((await r.json()).error)
  return ['frame', 'clip'].includes(path) ? r.blob() : r.json()
}

function guard(fn) {
  return async (...args) => {
    try {
      await fn(...args)
    } catch (err) {
      toast(err.message, true)
    }
  }
}

function loadProfile(name) {
  profile = name
  c = {
    ...S.cfg.profiles[name],
    outputName: c?.outputName || '',
    tool: 'video',
    length: 60,
    start: 0,
    sample: 0,
    subformat: 'srt',
    lang: S.cfg.lang
  }
  resetTracks()
}

function setSelection(ids) {
  if (selected.length && selected.join() !== ids.join()) c.outputName = ''
  selected = ids
  resetTracks()
}

function resetTracks() {
  for (let k of ['audioIds', 'subIds', 'defaultSub', 'burn', 'externalId', 'track']) delete c[k]
  if (S.cfg.subs === 'none') c.subIds = []
  if (S.cfg.subs === 'default' && selected.length === 1) c.subIds = files()[0].streams.filter(x => x.kind === 'subtitle' && x.default).map(x => x.i)
}

function renderHeader() {
  document.body.classList.toggle('light', S.cfg.theme === 'light')
  $('aside').innerHTML = `<div class="brand"><img src="icon.svg" width="44" alt=""><div>CINEPHILES<small>MEDIA COMPRESSOR</small></div></div><nav>${Object.entries(pages).map(([k,l])=>({home:'ESPACIO DE TRABAJO',folder:'BIBLIOTECA',settings:'SISTEMA'}[k]?`<h4>${{home:'ESPACIO DE TRABAJO',folder:'BIBLIOTECA',settings:'SISTEMA'}[k]}</h4>`:'')+btn('go',({convert:'Herramientas',chart:'Historial y datos'}[k]||l)+(k==='queue'&&pending().length?`<b>${pending().length}</b>`:''),k,page===k?'active':'',k)).join('')}</nav><div class="owner"><b>AG</b><div>Alvaro G.<small>CINEPHILES ORIGINALS</small></div></div>`
  $('header').innerHTML = `<div class="row">${btn('menu','','menu','bare')}<h1>${pages[page]}</h1></div><div class="row system"><span id="load"></span><span class="online"><i></i> Motor local</span>${btn('theme','',S.cfg.theme==='dark'?'sun':'moon','bare')}${btn('go','','settings','bare','settings')}</div>`
  monitor()
}

function monitor() {
  $('#load').textContent = S.cpu == null ? '' : `CPU  ${S.cpu}%     RAM  ${S.ram}%`
}

function render() {
  renderHeader()
  for (let u of urls) URL.revokeObjectURL(u)
  urls = []
  main.innerHTML = ({
    home,
    compress,
    queue,
    convert: compress,
    audio: compress,
    compare,
    folder: organize,
    gift: reports,
    chart: stats,
    settings,
    info
  })[page]()
  if (window.CineAndroid) androidLayout()
  if ($('#estimate')) estimate()
  $$('button:empty').forEach(b => b.remove())
  for (let b of $$('button'))
    if (!b.textContent) b.title = ({
      theme: 'Cambiar tema',
      menu: 'Menú',
      go: pages[b.dataset.v],
      close: 'Cerrar',
      up: 'Subir',
      down: 'Bajar',
      parent: 'Carpeta superior'
    })[b.dataset.act] || b.dataset.act
}

function go(k) {
  page = k
  document.body.classList.remove('mobile')
  if (k === 'compress' || k === 'audio') {
    if (['join', 'split', 'audio', 'sub', 'frame', 'thumb'].includes(c.tool)) loadProfile(profile)
    c.tool = 'video'
  }
  render()
  window.scrollTo(0, 0)
}
async function refresh() {
  S = await api('state');
  render()
}
const cardStats = arr => `<div class="metrics">${arr.map(([i,t,n],j)=>`<div>${chip(i,colors[j])}<div><span>${t}</span><strong>${n}</strong></div></div>`).join('')}</div>`
const summary = m => [m.video ? m.video.w + '×' + m.video.h : '', m.video?.codec.toUpperCase(), bytes(m.size), time(m.duration)].filter(Boolean).join(' · ')

function home() {
  const full = done().filter(j => ['video', 'join'].includes(j.config.tool) && !j.config.sample)
  return `<div class="hero"><div class="kicker">CINEPHILES ORIGINALS</div><h1>Media Compressor</h1><p>Comprime, convierte y organiza tu biblioteca multimedia.</p><div class="row">${btn('import','Añadir archivos','plus','primary')}${btn('browse','Abrir carpeta','folder','glass')}</div></div>
 ${cardStats([['time','Tareas pendientes',pending().length],['check','Archivos procesados',done().length],['drive','Espacio ahorrado',bytes(sum(full,j=>Math.max(0,j.size-j.resultSize)))],['layers','Espacio disponible',bytes(S.free)]])}
 <h2 class="sectionTitle">Acciones rápidas</h2>
 <div class="quick">${[['compress','Comprimir vídeo','Optimiza el tamaño'],['convert','Convertir formato','Cambia el contenedor'],['audio','Audio y subtítulos','Gestiona las pistas'],['gift','Crear aporte','Prepara tus créditos']].map(([k,l,t],j)=>btn('go',chip(k,colors[j])+`<div><strong>${l}</strong><small>${t}</small></div>`+icon('right',16),'','shortcut',k)).join('')}</div>
 <div class="columns">${box('Archivos recientes',S.files.length?S.files.slice(-4).reverse().map(m=>fileRow(m)).join(''):empty('film','Sin archivos recientes','Añade un vídeo o arrástralo aquí.'),btn('select','Biblioteca','arrow','link'))}
 ${box('Cola de tareas',pending().slice(0,3).map(j=>jobRow(j,true)).join('')||empty('layers','Cola vacía','Tus próximas tareas aparecerán aquí.'),btn('go','Ver cola','arrow','link','queue'))}</div>`
}

function fileRow(m, checkbox = false) {
  return `<div class="file">${checkbox?`<input type="checkbox" value="${m.id}" ${selected.includes(m.id)?'checked':''}>`:''}${chip(m.document?'folder':m.video?'film':'audio')}<div class="grow"><strong>${e(m.name)}</strong><small>${e(summary(m))}</small></div>${btn('details','Ficha','info','link',m.id)}${checkbox?'':btn('edit','Abrir','right','link',m.id)}</div>`
}

function sources() {
  return box('Archivos de origen', `<div class="row wrap">${btn('import','Añadir archivos','plus','primary')}${btn('browse','Carpeta local','folder')}${btn('select',`Biblioteca (${S.files.length})`,'layers')}${btn('upload','Importar copia','upload','link')}</div>${selected.length?`<div class="scroll">${files().map(m=>fileRow(m,true)).join('')}</div>`:'<p class="drop">Suelta archivos aquí para importar una copia local o selecciona sus rutas.</p>'}`, `<span>${selected.length} ${selected.length===1?'seleccionado':'seleccionados'} · ${bytes(sum(files(),x=>x.size))}</span>`)
}

function library() {
  ordered = [...selected]
  modal('Biblioteca local', `<div class="row wrap">${btn('all','Todos')}${btn('none','Ninguno')}${btn('use','Usar selección','check','primary')}</div><p>Marca los archivos en el orden deseado.</p><div class="scroll">${S.files.slice().reverse().map(m=>fileRow(m,true)).join('')||empty('folder','Aún no hay archivos')}</div>`)
}
async function browse(path = '', mode = 'import') {
  pickerMode = mode
  const f = await api('list', {
    path
  })
  folderPath = f.path
  modal(mode === 'out' ? 'Elegir destino' : 'Archivos del dispositivo', `<div class="row">${btn('parent','','up','',f.parent)}<input id="path" value="${e(f.path)}">${btn('path','Ir')}</div><div class="scroll">${f.entries.filter(x=>x.folder||mode!=='out').map(x=>x.folder?btn('parent',e(x.name),'folder','entry',x.path):`<label class="tick entry"><input type="checkbox" data-path="${e(x.path)}" ${picked.has(x.path)?'checked':''}>${e(x.name)}</label>`).join('')||'<p>Carpeta vacía</p>'}</div><div class="row wrap">${mode==='out'?btn('out','Usar esta carpeta','check','primary'):btn('paths','Añadir selección','plus','primary')+btn('tree','Carpeta completa','folder')+btn('upload','Copiar archivos','upload','link')+btn('copyfolder','Copiar carpeta','','link')}</div><p>${mode==='out'?'Elige una carpeta con permiso de escritura.':'Por ruta se evita duplicar el original. Copiar usa el selector del sistema y ocupa espacio adicional.'}</p>`)
}
async function imported(ids, errors) {
  S = await api('state')
  if (ids.length) {
    setSelection([...new Set(ids)])
    if (page === 'home' || !['convert', 'audio', 'folder', 'gift', 'compress', 'compare'].includes(page)) go('compress')
    else render()
  }
  if (errors.length) modal('Archivos omitidos', `<pre>${e(errors.join('\n'))}</pre>`)
  else toast(ids.length === 1 ? 'Archivo analizado' : ids.length + ' archivos analizados')
}
async function upload(items) {
  dialog.close()
  let ids = [],
    errors = []
  for (let file of items) {
    toast('Importando una copia · ' + file.name)
    try {
      ids.push((await api('upload', file, true)).id)
    } catch (err) {
      errors.push(err.message)
    }
  }
  await imported(ids, errors)
}


const codecs = {
  h264: 'H.264',
  hevc: 'H.265 / HEVC',
  av1: 'AV1',
  vp9: 'VP9'
}

function tracks(kind) {
  return files()[0]?.streams.filter(x => x.kind === kind) || []
}
const trackLabel = s => `#${s.i} · ${s.lang||'—'} · ${s.codec} ${s.channels?' · '+s.channels+' canales · '+(s.kb?s.kb+' kb/s':'bitrate desconocido'):''} ${s.title}`

function trackPanel() {
  const single = selected.length === 1
  const ext = S.files.filter(m => !m.video && m.streams.some(x => x.kind === 'subtitle'))
  let subs = tracks('subtitle')
  if (c.externalId) subs = [...subs, {
    i: -1,
    codec: 'externo',
    lang: c.extLang || '',
    title: lookup(c.externalId)?.name
  }]
  const options = {
    '': 'Automático',
    ...Object.fromEntries(subs.map(x => [x.i, trackLabel(x)]))
  }
  const group = (k, l, arr) => `<h3>${l}</h3>${single?arr.map(s=>check(k+s.i,e(trackLabel(s)),!c[k]||c[k].includes(s.i))).join('')||'<p>Sin pistas integradas</p>':'<p>Se incluyen todas las pistas del lote salvo selección expresa. Abre un solo archivo para seleccionar por pista.</p>'}`
  return box('Audio y subtítulos', group('audioIds', 'Pistas de audio', tracks('audio')) + audioFields() + field('lang', 'Idioma prioritario · ISO 639-2', c.lang) + group('subIds', 'Subtítulos', tracks('subtitle')) +
    `<div class="grid">${field('externalId','Añadir subtítulo externo',c.externalId,{'':'Ninguno',...Object.fromEntries(ext.map(x=>[x.id,x.name]))})}${field('extLang','Idioma externo',c.extLang)}${single?field('defaultSub','Predeterminado',c.defaultSub??'',options)+(S.cap.burn?field('burn','Incrustar en la imagen',c.burn??'',{...options,'':'Ninguno'}):''):''}</div>${btn('external','Importar SRT, ASS o VTT','plus','link')}${btn('resetTracks','Restaurar selección','','link')}`)
}

function audioFields(extract = false) {
  const enc = Object.fromEntries(S.cap.audio.map(k => [k, ({
    libopus: 'Opus',
    libmp3lame: 'MP3'
  })[k] || k.toUpperCase()]))
  if (!extract) enc.copy = 'Original · sin recodificar'
  return `<div class="grid">${field('audio','Códec de audio',c.audio,enc)}${!['copy','flac'].includes(c.audio)?num('ab','Bitrate por pista · kb/s',c.ab,8):''}${c.audio==='copy'?'':check('stereo','Convertir a estéreo',c.stereo)+check('normalize','Normalizar volumen',c.normalize)}</div>`
}

function compress() {
  const tool = c.tool,
    video = ['video', 'cut', 'join', 'split'].includes(tool)
  let enc = {
    ...Object.fromEntries(Object.entries(S.cap.enc).map(([k, v]) => [k, codecs[v.codec] + ' · ' + (v.cpu ? 'CPU' : k.split('_')[1].toUpperCase())])),
    copy: 'Copiar vídeo sin recodificar'
  }
  const rapid = c.encoder === 'h264_auto'
  if (S.cap.enc.h264_auto) enc.h264_auto = 'H.264 · Rápido automático'
  const speeds = {fast:'Rápida',medium:'Media',slow:'Lenta'}
  if (rapid || ['libx264','libx265'].includes(c.encoder)) speeds.veryfast = 'Muy rápida'
  let copy = c.encoder === 'copy'
  const list = (k, t, v, items) => '<div>' + num(k, t, v, 0, `list="${k}-list"`) + `<datalist id="${k}-list">${items.map(x=>`<option value="${x}">`).join('')}</datalist>` +
    (['mb', 'percent', 'height'].includes(k) ? `<div class="presets">${items.map(x=>btn('preset',k==='height'?x?x+'p':'Original':k==='percent'?x+'%':x>=1000?x/1000+' GB':x+' MB','','small',k+'-'+x)).join('')}</div>` : '') + '</div>'
  const trackOpts = Object.fromEntries(tracks(tool === 'sub' ? 'subtitle' : 'audio').map(x => [x.i, trackLabel(x)]))
  if (!Number.isInteger(c.track)) c.track = Number(Object.keys(trackOpts)[0])
  let parameters = ''
  if (['cut', 'frame', 'thumb'].includes(tool)) parameters += num('start', 'Inicio · segundos', c.start)
  if (['cut', 'split'].includes(tool)) parameters += num('length', 'Duración · segundos', c.length, 0.01)
  if (tool === 'audio' || tool === 'sub') parameters += field('track', 'Pista de origen', c.track, trackOpts) + (tool === 'sub' ? field('subformat', 'Formato de salida', c.subformat, ['srt', 'ass', 'vtt']) : '')
  const toolbox = page === 'convert' ? box('Herramienta', `<div class="grid">${field('tool','Operación',tool,tools)}${parameters}</div>${tool==='audio'?audioFields(true):''}${tool==='join'?'<p>Orden de selección. Usa vídeos de la misma fuente con parámetros idénticos.</p>':tool==='split'?'<p>La copia divide en fotogramas clave. Recodifica para cortes más precisos.</p>':''}`) : ''
  const config = video ? box('Perfil de compresión', `<div class="row wrap">${field('profile','Perfil base',profile,Object.fromEntries(Object.keys(S.cfg.profiles).map(x=>[x,'CINEPHILES '+x])))}${btn('saveProfile','Guardar ajustes del perfil','','link')}${btn('recommend','Recomendar','compress','link')}</div><div class="grid">${field('encoder','Vídeo',c.encoder,enc)}${field('format','Contenedor',c.format,Object.fromEntries(S.cap.formats.map(x=>[x,x.toUpperCase()])))}${copy?'':field('mode','Modo',c.mode,{smart:'Inteligente',size:'Tamaño objetivo',percent:'Reducción porcentual'})}</div>
 ${copy?'<p>Se conserva el vídeo. Para una conversión sin recodificar elige también audio original y subtítulos compatibles.</p>':`<div class="grid">${c.mode==='smart'?(rapid?'<p>Una pasada. Bitrate automático según tamaño y pistas. Puede perder detalle. Prueba una muestra antes de procesar todo.</p>':num('crf','Calidad · editar fija el valor',c.crf,1,'max="51"')):c.mode==='size'?list('mb','Tamaño · MB (1000 MB = 1 GB)',c.mb,[300,500,700,900,1000,1500]):list('percent','Reducir · %',c.percent,[25,50,60,70,80])}
 ${list('height','Altura · px (0 = original)',c.height,[0,480,720,1080,1440,2160])}${field('speed',rapid?'Velocidad si se usa CPU':'Velocidad',c.speed,speeds)}</div>
 ${c.mode==='smart'&&['libx264','libx265'].includes(c.encoder)&&!c.bitrate?check('autoQuality','Ajustar calidad por archivo según los bits por píxel',c.autoQuality):''}
 <details><summary>Opciones avanzadas</summary><div class="grid">${num('fps','FPS · 0 = originales',c.fps)}${field('depth','Profundidad · bits',c.depth,S.cap.enc[c.encoder]?.depths||[8])}${c.mode==='smart'?num('bitrate',rapid?'Bitrate · kb/s (0 = automático)':'Bitrate · kb/s (0 = calidad constante)',c.bitrate):''}${check('upscale','Autorizar aumento de resolución',c.upscale)}${c.encoder==='libx264'?check('anime','Ajuste para animación',c.anime):''}</div></details>`}`) : ''
  const tracksBox = video ? trackPanel() : ''
  const naming = tool === 'video' ? `
    ${field('outputName','Nombre de salida (opcional)',c.outputName,null,'text','placeholder="Automático · sin extensión" autocomplete="off"')}
    <details><summary>Insertar dato en el nombre</summary><div class="row wrap">
      ${Object.entries({titulo:'Título original',res:'Resolución',codec:'Códec',idioma:'Idiomas de audio',formato:'Formato',firma:'Firma',n:'Número'})
        .map(([key,label])=>btn('nameField',label,'','small','{'+key+'}')).join('')}
    </div></details>
    <p>La extensión se añade sola. Si ya existe, se añade (1).${selected.length>1?' Los nombres comunes se numeran en lote.':''}</p>` : ''
  return sources() + toolbox + `<div class="columns workspace"><div class="stack">${page==='audio'?tracksBox+config:config+tracksBox}</div>${box('Resultado',`${naming}<div id="estimate"></div><small>Carpeta de salida</small><p class="path">${e(S.cfg.output)}</p><div class="stack">${btn('enqueue','Añadir a la cola','plus','accent')}${btn('start','Procesar ahora','play','primary')}${tool==='video'?`<div class="row wrap">${btn('sample','Muestra 30 s','','','30')}${btn('sample','60 s','','','60')}</div>`:''}</div>`,'','sticky')}</div>`
}
let timer

function estimate() {
  const generation = ++rev
  clearTimeout(timer)
  const el = $('#estimate')
  if (!selected.length) {
    el.innerHTML = '<p>Selecciona archivos para calcular la salida.</p>';
    return
  }
  timer = setTimeout(async () => {
    try {
      const list = await api('prepare', {
        ids: selected,
        config: c
      })
      if (generation !== rev) return
      el.innerHTML = list.map(p => `${p.outputName?`<strong class="path">${e(p.outputName)}</strong>`:''}<h3>≈ ${bytes(p.estimate)} · ${e(p.ext.toUpperCase())}</h3>${p.w?`<p>${p.w} × ${p.h} · ${e(p.codec.toUpperCase())}${c.encoder==='h264_auto'?' · '+e(p.engine):''}<br>${p.budget?p.budget+' kb/s · '+p.passes+' pasada(s)':c.encoder==='copy'?'Copia':'Calidad constante · '+p.crf}<br>${p.audio.length} audio · ${p.subs.length} subtítulos</p>`:''}${p.warnings.map(w=>`<p class="warning">${e(w)}</p>`).join('')}`).join('') + '<p>Estimación variable. Con calidad constante el tamaño depende mucho de la escena. La recodificación puede perder detalle.</p>'
    } catch (err) {
      if (generation !== rev) return
      el.innerHTML = `<p class="warning">${e(err.message)}</p>`
    }
  }, 130)
}

function jobRow(j, mini = false) {
  const p = j.progress || {},
    state = j.status
  let buttons = {
    waiting: ['up', 'down', 'remove'],
    running: [...(S.cap.pause ? ['pause'] : []), 'cancel'],
    paused: ['resume', 'cancel'],
    failed: ['retry', 'remove'],
    cancelled: ['retry', 'remove'],
    done: ['results']
  } [state] || []
  const names = {
    up: '↑',
    down: '↓',
    remove: 'Quitar',
    retry: 'Reintentar',
    pause: 'Pausar',
    resume: 'Continuar',
    cancel: 'Cancelar',
    results: 'Resultados',
    log: 'Registro'
  }
  return `<article><div class="row between"><strong>${e(j.name)}</strong><span class="${state==='failed'?'warning':state==='done'?'green':'cyan'}">${labels[state]}</span></div>
 ${j.plan.outputName?`<div class="path">→ ${e((state==='done' && lookup(j.outputs[0])?.name) || j.plan.outputName)}</div>`:''}
 <small>${e(j.config.tool==='video'?(j.config.sample?'Muestra':'Vídeo'):tools[j.config.tool])} · ${e(j.plan.ext.toUpperCase())}${j.config.encoder==='h264_auto'?' · '+e(j.plan.engine):''} · ${bytes(j.size)} → ${j.resultSize?bytes(j.resultSize):'≈ '+bytes(j.plan.estimate)}</small>
 ${p.percent!=null?`<progress max="100" value="${p.percent}"></progress><small>${p.percent}% · ${time(p.elapsed)} · ${bytes(p.bytes)} ${state==='done'?'':`· ${p.speed||'—'}× · Restan ${time(p.eta)} · Pasada ${p.step}/${j.plan.passes}`}</small>`:''}
 ${j.error?`<pre class="warning">${e(j.error)}</pre>`:''}
 ${mini?'':`<div class="row wrap">${[...buttons,'log'].map(a=>btn(a,names[a],'','small',j.id)).join('')}</div>`}</article>`
}

function queue() {
  return box(`${pending().length} tareas pendientes`, `<p>${S.enabled?'Se procesarán las tareas pendientes.':'Cola detenida. Los trabajos activos podrán terminar.'} · Límite de procesos simultáneos · ${S.cfg.workers}</p>${[...pending(),...S.jobs.filter(j=>['failed','cancelled'].includes(j.status)),...done().reverse()].map(j=>jobRow(j)).join('')||empty('queue','No hay tareas',btn('go','Comprimir vídeo','plus','link','compress'))}`, btn(S.enabled ? 'hold' : 'run', S.enabled ? 'Detener cola' : 'Iniciar cola', S.enabled ? 'pause' : 'play', 'primary'))
}

function compare() {
  const videos = S.files.filter(x => x.video && x.duration)
  const options = Object.fromEntries(videos.map(m => [m.id, m.name]))
  const j = done().filter(x => x.config.tool === 'video').slice(-1)[0]
  const a = lookup(comparison.a || j?.ids[0]) || videos[0],
    b = lookup(comparison.b || j?.outputs[0]) || videos[1]
  const side = (k, l, m) => box(l, field(k, 'Archivo', m?.id, options) + `<div id="view${k}" class="viewer">${icon('film',38)}</div>${m?`<p>${e(summary(m))} · ${m.kb} kb/s</p>${tracksOf(m).map(s=>`<small>${e(trackLabel(s))}</small>`).join('')}`:''}`)
  return sources() + (!b ? empty('compare', 'Necesitas dos vídeos', 'Prueba a generar una muestra de 30 segundos.') : `<div class="columns equal">${side('a','Original',a)}${side('b','Procesado',b)}</div>${box((b.size>a.size?'Aumento':'Reducción')+' · '+Math.abs((1-b.size/a.size)*100).toFixed(1)+'%',`<div class="row wrap">${num('t','Instante · segundos',comparison.t||0)}${btn('frame','Fotogramas','compare','accent')}${btn('clip','Vídeos · 8 s','play')}${S.cap.metrics.length?btn('metrics','Medir 5 s','chart'):''}</div><h3 id="score"></h3><p>Los clips son vistas previas recodificadas. Las métricas comparan hasta 5 s a la resolución de salida. Son indicadores y no garantizan la calidad percibida.</p>`)}`)
}
const tracksOf = m => m.streams.filter(s => s.kind === 'audio')
async function showCompare(op) {
  comparison = read()
  const {
    a,
    b,
    t
  } = comparison
  $('#score').textContent = 'Analizando…'
  if (op === 'metrics') {
    const r = await api(op, comparison)
    $('#score').textContent = Object.entries(r).map(([k, v]) => k.toUpperCase() + ' ' + v).join(' · ')
  } else {
    await Promise.all(['a', 'b'].map(async k => {
      const u = URL.createObjectURL(await api(op, {
        id: comparison[k],
        t
      }))
      urls.push(u)
      $('#view' + k).innerHTML = op === 'frame' ? `<img src="${u}" alt="Fotograma">` : `<video controls src="${u}"></video>`
    }))
    $('#score').textContent = ''
    if (op === 'clip') {
      const [v, w] = $$('video');
      w.muted = true
      v.onseeked = () => {
        w.currentTime = v.currentTime
      }
      v.onpause = () => w.pause();
      v.onplay = () => w.play()
      await v.play()
    }
  }
}


function organize() {
  return sources() + box('Renombrado por lotes', `<p>Usa {titulo}, {año}, {res}, {codec}, {idioma}, {formato}, {firma}, {n}, {serie} y {temporada}. El título vacío usa el nombre actual. Se conserva la extensión.</p>
 ${field('template','Plantilla de nombre',S.cfg.rename)}<div class="grid">${field('title','Título común')+field('year','Año')+field('lang','Idioma')+field('series','Serie')+field('season','Temporada')+field('folder','Crear carpetas','',{'':'Misma carpeta','{titulo}':'Película','{serie}':'Serie','{serie}/{temporada}':'Serie y temporada'})}</div>
 <p>Se modificarán los nombres de los archivos seleccionados en el disco. Las copias importadas se organizan por separado.</p>
 <div class="row wrap">${btn('rename','Vista previa','folder','primary')}${btn('undo','Revertir último lote','convert')}</div>`)
}
async function renames(undo) {
  renameDraft = undo ? {
    undo
  } : {
    ...read(),
    ids: selected
  }
  renameDraft.apply = await api('rename', renameDraft)
  modal('Confirmar cambios', renameDraft.apply.length ? `<div class="scroll">${renameDraft.apply.map(x=>`<p>${e(x.src)}<br>→ ${e(x.dest)}</p>`).join('')}</div>${btn('apply','Confirmar renombrado','check','primary')}` : '<p>No hay cambios.</p>')
}

function reports() {
  return sources() + `<div class="columns equal">${box('Nuevo aporte',`<div class="grid">${field('title','Título o colección')+field('author','Aportador')+field('organizer','Recopilación y organización')+field('original','Aportador original')+field('credit','Créditos de origen')+check('forward','Aporte reenviado',false)}</div>
 <p>Cuenta las obras una sola vez aunque estén divididas.</p><div class="grid">${num('movies','Películas',0)+num('episodes','Episodios',0)+num('docs','Documentos',0)}</div>${btn('create','Generar ficha','gift','primary')}`)}
 ${box('Historial de aportes',S.reports.slice().reverse().map(r=>`<article><strong>${e(r.title||r.author)}</strong><small>${e(r.author)} · ${bytes(r.size)} · ${r.date.slice(0,10)}</small><div class="row between">${r.delivered?'Entregado':'Sin confirmar'}${btn('report','Ver ficha','right','link',r.id)}</div></article>`).join('')||empty('gift','Sin aportes','Las fichas se guardan como borradores.'))}</div>`
}

function reportView(id) {
  reportId = id
  const r = S.reports.find(x => x.id === id)
  modal(r.delivered ? 'Entregado · ' + r.delivered.replace('T', ' ') : 'Borrador', `<pre id="message">${e(r.message)}</pre><div class="row wrap">${btn('copy','Copiar WhatsApp')+btn('txt','TXT')+btn('png','PNG')+(r.delivered?'':btn('deliver','Confirmar entrega','check','primary'))}</div>`)
}

function download(name, data, type) {
  if (window.CineAndroid) return androidDownload(name,data,type)
  const a = document.createElement('a')
  a.href = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], {
    type
  }))
  a.download = name;
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}

function png(text) {
  const canvas = document.createElement('canvas'),
    ctx = canvas.getContext('2d'),
    lines = []
  ctx.font = '28px sans-serif'
  for (const row of text.split('\n')) {
    let line = ''
    for (const ch of row) {
      if (ctx.measureText(line + ch).width > 940) {
        lines.push(line);
        line = ''
      }
      line += ch
    }
    lines.push(line)
  }
  for (let i = 0; i < lines.length; i += 100) {
    let group = lines.slice(i, i + 100)
    canvas.width = 1080;
    canvas.height = group.length * 44 + 210
    ctx.fillStyle = '#0c121e';
    ctx.fillRect(0, 0, 1080, canvas.height)
    ctx.fillStyle = '#efc16b';
    ctx.font = 'bold 32px sans-serif';
    ctx.fillText('CINEPHILES ORIGINALS', 66, 88)
    ctx.font = '28px sans-serif';
    ctx.fillStyle = '#f3f6fd'
    group.forEach((s, j) => ctx.fillText(s, 66, 160 + j * 44))
    canvas.toBlob(blob => download('ficha-' + (i / 100 + 1) + '.png', blob))
  }
}

function period(iso, unit) {
  const date = new Date(iso)
  if (unit === 'week') date.setDate(date.getDate() - (date.getDay() + 6) % 7)
  return [date.getFullYear(), String(date.getMonth() + 1).padStart(2, '0'), String(date.getDate()).padStart(2, '0')].join('-').slice(0, unit === 'month' ? 7 : 10)
}

function totals(arr) {
  return {
    aportes: arr.length,
    propios: arr.filter(x => !x.forward).length,
    reenviados: arr.filter(x => x.forward).length,
    bytes: sum(arr, x => x.size),
    archivos: sum(arr, x => x.count),
    peliculas: sum(arr, x => x.movies),
    episodios: sum(arr, x => x.episodes),
    documentos: sum(arr, x => x.docs)
  }
}
let unit = 'week',
  author = ''

function statistics() {
  const all = S.reports.filter(x => x.delivered && (!author || x.author === author))
  const weekly = totals(all.filter(x => period(x.delivered, 'week') === period(Date.now(), 'week')))
  const grouped = {}
  for (const x of all)(grouped[period(x.delivered, unit)] ??= []).push(x)
  return {
    weekly,
    total: totals(all),
    periodos: Object.fromEntries(Object.keys(grouped).sort().reverse().map(k => [k, totals(grouped[k])])),
    procesadoGlobal: sum(done(), x => x.size),
    aportador: author,
    unidad: unit
  }
}

function stats() {
  const {
    weekly: w,
    total: t,
    periodos,
    procesadoGlobal
  } = statistics()
  const authors = Object.fromEntries(S.reports.map(x => [x.author, x.author]))
  return cardStats([
      ['gift', 'Aportes confirmados', t.aportes],
      ['drive', 'Total aportado', bytes(t.bytes)],
      ['film', 'Películas y episodios', t.peliculas + t.episodios],
      ['layers', 'Procesado global', bytes(procesadoGlobal)]
    ]) +
    box('Metas de la semana', `<div class="grid"><label>${bytes(w.bytes)} de ${S.cfg.gb} GB<progress max="${S.cfg.gb*1e9}" value="${w.bytes}"></progress></label><label>${w.documentos} de ${S.cfg.docs} documentos<progress max="${S.cfg.docs}" value="${w.documentos}"></progress></label></div>`, btn('exportStats', 'Exportar JSON', 'down', 'link')) +
    box('Entregas', `<div class="grid">${field('authorFilter','Aportador',author,{'':'Todos',...authors})}${field('period','Agrupar por',unit,{day:'Día',week:'Semana desde lunes',month:'Mes'})}</div>${Object.entries(periodos).map(([k,x])=>`<article><strong>${k} · ${bytes(x.bytes)}</strong><p>${x.propios} propios · ${x.reenviados} reenviados · ${x.archivos} archivos · ${x.peliculas} películas · ${x.episodios} episodios · ${x.documentos} documentos</p></article>`).join('')||empty('chart','Sin entregas confirmadas')}`) +
    box('Historial de procesamiento', done().reverse().map(j => `<small>${j.finished.replace('T',' ')}</small>` + jobRow(j)).join('') || empty('film', 'Sin resultados'))
}

function settings() {
  const g = S.cfg
  return box('Preferencias', `<p>Se guardan al cambiar cada campo.</p><div class="row">${field('output','Directorio de salida',g.output)}${btn('output','Elegir','folder')}</div>
 <div class="grid">${field('theme','Tema',g.theme,{dark:'Oscuro',light:'Claro'})+field('profile','Perfil inicial',g.profile,Object.keys(g.profiles))+field('lang','Idioma de audio preferido',g.lang)+field('subs','Subtítulos',g.subs,{all:'Todas las pistas',default:'Predeterminadas · archivo individual',none:'Excluir integradas'})+field('power','Uso de CPU',g.power,{save:'Ahorro',balanced:'Equilibrado',max:'Máximo'})+field('priority','Prioridad del proceso',g.priority,{low:'Baja',normal:'Normal'})+num('workers','Tareas simultáneas · 1 a 4',g.workers,1,'max="4"')+check('notify','Notificaciones de finalización',g.notify)}</div>`) +
    box('Identidad y metas', `<div class="grid">${num('gb','GB por semana',g.gb,.01)+num('docs','Documentos por semana',g.docs,1)}</div>${field('signature','Firma',g.signature)+field('rename','Plantilla de renombrado',g.rename)+field('credits','Plantilla de créditos',g.credits,null,'area')}`) +
    `<div class="row wrap">${btn('export','Exportar ajustes','down')+btn('importCfg','Importar ajustes','up')+btn('reset','Restaurar valores')}</div>`
}

function info() {
  return `<div class="hero"><div class="kicker">CINEPHILES ORIGINALS</div><h1>Media Compressor</h1><p>Desarrollo y propiedad de Alvaro G.</p></div>` + box('Motor multimedia local', `<p>FFmpeg · FFprobe · SQLite · ${S.cap.cpu} CPU</p>${Object.entries(S.cap.enc).map(([k,x])=>`<p>${e(k)} · ${x.depths.join(' / ')} bits</p>`).join('')}<p>Métricas disponibles · ${S.cap.metrics.join(', ')||'Ninguna'}</p><p>Usa archivos autorizados. La resolución indica dimensiones, el bitrate representa bits por segundo y el tamaño depende también de la duración y las pistas. Ninguno garantiza una calidad perceptual determinada.</p><p>No solo compartimos cine. Compartimos experiencias.<br>THE CINEMA GOAT.</p>`)
}


async function save(cfg) {
  S.cfg = await api('settings', {
    cfg
  })
  toast('Preferencias guardadas')
}
let external = false,
  ordered = []
async function click(a, v) {
  if (window.CineAndroid && androidAction(a, v)) return
  switch (a) {
    case 'nameField': {
      const input = $('[name=outputName]')
      input.value += (input.value && !input.value.endsWith(' ') ? ' ' : '') + v
      c.outputName = input.value
      return estimate()
    }
    case 'preset': {
      const [key, n] = v.split('-')
      c[key] = Number(n)
      $('main [name=' + key + ']').value = n
      return estimate()
    }
    case 'menu':
      return document.body.classList.toggle(innerWidth <= 980 ? 'mobile' : 'collapsed')
    case 'theme':
      await save({
        ...S.cfg,
        theme: S.cfg.theme === 'dark' ? 'light' : 'dark'
      });
      return renderHeader()
    case 'close':
      return dialog.close()
    case 'go':
      return go(v)
    case 'import':
    case 'browse':
      picked.clear();
      return browse(folderPath)
    case 'parent':
      return browse(v, pickerMode)
    case 'path':
      return browse($('#path').value, pickerMode)
    case 'output':
      return browse(S.cfg.output, 'out').catch(() => browse('', 'out'))
    case 'out':
      dialog.close();
      await save({
        ...S.cfg,
        output: folderPath
      });
      return render()
    case 'paths':
    case 'tree': {
      const paths = a === 'tree' ? [folderPath] : [...picked]
      if (!paths.length) throw Error('Marca uno o más archivos.')
      if (a === 'tree' && !confirm('¿Analizar toda la carpeta y sus subcarpetas?')) return
      dialog.close();
      toast('Analizando archivos…')
      const r = await api('import', {
        paths
      })
      return imported(r.ids, r.errors)
    }
    case 'external':
    case 'upload':
      external = a === 'external';
      $('#input').click();
      return
    case 'copyfolder':
      $('#folder').click();
      return
    case 'details':
      return modal('Información técnica', `<pre>${e(JSON.stringify(lookup(v),null,2))}</pre>`)
    case 'edit':
      setSelection([v])
      return go('compress')
    case 'select':
      return library()
    case 'all':
    case 'none':
      $$('dialog input[type=checkbox]').forEach(x => x.checked = a === 'all');
      return
    case 'use': {
      const ids = $$('dialog input:checked').map(x => x.value)
      setSelection([...ordered.filter(x => ids.includes(x)), ...ids.filter(x => !ordered.includes(x))])
      dialog.close();
      return page === 'home' ? go('compress') : render()
    }
    case 'recommend': {
      const m = files()[0]
      if (!m?.video) throw Error('Selecciona un vídeo de referencia.')
      Object.assign(c, m.recommended)
      toast('Ajustado al primer vídeo según altura, densidad de bits y profundidad.')
      return render()
    }
    case 'resetTracks':
      resetTracks();
      return render()
    case 'saveProfile': {
      const params = Object.fromEntries(Object.keys(S.cfg.profiles[profile]).map(k => [k, c[k]]))
      return save({
        ...S.cfg,
        profiles: {
          ...S.cfg.profiles,
          [profile]: params
        }
      })
    }
    case 'sample':
    case 'enqueue':
    case 'start': {
      const config = {
        ...c,
        sample: a === 'sample' ? Number(v) : 0
      }
      if (config.tool === 'cut' && config.encoder === 'copy') throw Error('Elige un codificador para realizar cortes precisos.')
      if (['sub', 'audio'].includes(config.tool) && selected.length > 1) throw Error('Elige un archivo para seleccionar la pista.')
      const plans = await api('prepare', {
        ids: selected,
        config
      })
      const warnings = [...new Set(plans.flatMap(x => x.warnings))]
      if (warnings.length && !confirm(warnings.join('\n') + '\n¿Continuar?')) return
      await api('enqueue', {
        ids: selected,
        config
      })
      if (a !== 'enqueue') await api('action', {
        op: 'start'
      })
      S = await api('state');
      return go('queue')
    }
    case 'log': {
      const j = S.jobs.find(x => x.id === v)
      return modal('Registro técnico', `<pre>${e(j.error)}\n${e(j.log||JSON.stringify(j.config,null,2))}</pre>`)
    }
    case 'results': {
      const j = S.jobs.find(x => x.id === v)
      setSelection(j.outputs)
      comparison = {
        a: j.ids[0],
        b: selected[0],
        t: 0
      }
      return modal('Resultados verificados', j.outputs.map(id => window.CineAndroid ? androidResult(id) : `<p>${e(lookup(id).path)}</p>`).join('') + btn('useResults', 'Usar en aportes', 'gift') + (j.config.tool === 'video' ? btn('compare', 'Comparar', 'compare', 'accent') : ''))
    }
    case 'useResults':
      dialog.close();
      return go('gift')
    case 'compare':
      dialog.close();
      return go('compare')
    case 'run':
    case 'hold':
    case 'pause':
    case 'resume':
    case 'cancel':
    case 'retry':
    case 'up':
    case 'down':
    case 'remove':
      if (a === 'cancel' && !confirm('¿Cancelar esta tarea?')) return
      await api('action', {
        id: v,
        op: a === 'run' ? 'start' : a
      })
      return refresh()
    case 'metrics':
    case 'frame':
    case 'clip':
      try {
        return await showCompare(a)
      } catch (err) {
        if ($('#score')) $('#score').textContent = '';
        throw err
      }
    case 'rename':
    case 'undo':
      return renames(a === 'undo')
    case 'apply':
      await api('rename', renameDraft);
      dialog.close();
      toast('Cambios aplicados');
      return refresh()
    case 'create': {
      const r = await api('report', {
        ...read(),
        ids: selected
      })
      await refresh();
      return reportView(r.id)
    }
    case 'report':
      return reportView(v)
    case 'copy':
      await navigator.clipboard.writeText($('#message').textContent);
      return toast('Créditos copiados')
    case 'png':
      return png($('#message').textContent)
    case 'txt':
      return download('aporte.txt', $('#message').textContent, 'text/plain')
    case 'deliver':
      if (!confirm('¿Confirmas que entregaste este aporte? Se incluirá en las estadísticas.')) return
      await api('deliver', {
        id: reportId
      });
      dialog.close();
      return refresh()
    case 'exportStats':
      return download('informe.json', JSON.stringify(statistics(), null, 2), 'application/json')
    case 'export':
      return download('cinephiles.json', JSON.stringify(S.cfg, null, 2), 'application/json')
    case 'importCfg':
      return $('#config').click()
    case 'reset':
      if (confirm('¿Restaurar ajustes y perfiles?')) {
        await save(null);
        loadProfile(S.cfg.profile);
        render()
      }
      return
  }
}
document.addEventListener('click', guard(async ev => {
  const b = ev.target.closest('button')
  if (!b) return
  b.disabled = true
  try {
    await click(b.dataset.act, b.dataset.v)
  } finally {
    b.disabled = false
  }
}))
$('#shade').onclick = () => document.body.classList.remove('mobile')
document.addEventListener('input', ev => {
  const x = ev.target
  if (x.name === 'outputName') {
    c.outputName = x.value
    return estimate()
  }
  if ($('#estimate') && x.type === 'number' && x.name) {
    c[x.name] = Number(x.value)
    if (x.name === 'crf') {
      c.autoQuality = false
      if ($('[name=autoQuality]')) $('[name=autoQuality]').checked = false
    }
    estimate()
  }
})
document.addEventListener('change', guard(async ev => {
  const x = ev.target,
    k = x.name
  if (x.type === 'file') {
    const list = [...x.files];
    x.value = ''
    if (!list.length) return
    if (x.id === 'config') {
      await save(JSON.parse(await list[0].text()));
      loadProfile(S.cfg.profile);
      render()
    } else if (external && x.id === 'input') {
      const m = await api('upload', list[0], true)
      if (!m.streams.some(s => s.kind === 'subtitle') || m.video) throw Error('Selecciona un archivo de subtítulos.')
      c.externalId = m.id;
      await refresh()
    } else await upload(list)
    return
  }
  if (x.dataset.path) {
    if (x.checked) picked.add(x.dataset.path);
    else picked.delete(x.dataset.path)
    return
  }
  if (x.closest('dialog')) {
    if (x.closest('.file')) {
      ordered = ordered.filter(id => id !== x.value)
      if (x.checked) ordered.push(x.value)
    }
    return
  }
  if (x.closest('.file')) {
    setSelection(selected.filter(i => i !== x.value))
    render();
    return
  }
  const value = x.type === 'checkbox' ? x.checked : x.type === 'number' ? Number(x.value) : x.value
  if (page === 'settings') {
    if (k === 'notify' && value && 'Notification' in window) await Notification.requestPermission()
    await save({
      ...S.cfg,
      [k]: value
    })
    if (['profile', 'lang', 'subs'].includes(k)) loadProfile(S.cfg.profile)
    return renderHeader()
  }
  if (page === 'chart') {
    unit = read().period;
    author = read().authorFilter;
    return render()
  }
  if (page === 'compare') {
    comparison = read();
    return render()
  }
  if (!$('#estimate') || !k) return
  const match = k.match(/^(audioIds|subIds)\d+$/)
  if (match) {
    c[match[1]] = $$('main input[name^=' + match[1] + ']:checked').map(x => Number(x.name.slice(match[1].length)))
  } else if (k === 'profile') {
    const tool = c.tool;
    loadProfile(value);
    c.tool = tool
  } else {
    c[k] = ['depth', 'track', 'burn', 'defaultSub'].includes(k) ? value === '' ? null : Number(value) : value
    if (k === 'encoder' && S.cap.enc[value]) {
      c.depth = S.cap.enc[value].depths[0]
      if (value === 'h264_auto') c.speed = 'veryfast'
      else if (c.speed === 'veryfast' && !['libx264','libx265'].includes(value)) c.speed = 'fast'
    }
    if (k === 'tool') {
      delete c.track
      if (value === 'audio' && c.audio === 'copy') c.audio = 'aac'
      if (['join', 'split'].includes(value)) {
        c.encoder = 'copy';
        c.audio = 'copy';
        c.mode = 'smart';
        c.burn = null
      }
      if (value === 'cut' && c.encoder === 'copy') c.encoder = S.cfg.profiles.HD.encoder
    }
  }
  if (['tool', 'mode', 'profile', 'audio', 'encoder', 'externalId', 'bitrate'].includes(k)) render();
  else estimate()
}))
document.addEventListener('dragover', ev => ev.preventDefault())
document.addEventListener('drop', guard(async ev => {
  ev.preventDefault()
  if (ev.dataTransfer.files.length && confirm('¿Importar copias locales? Necesitarán espacio adicional.')) await upload([...ev.dataTransfer.files])
}))
guard(async () => {
  if (window.CineAndroid) main.innerHTML = '<div class="hero"><div class="kicker">CINEPHILES ORIGINALS</div><h1>Media Compressor</h1><p>Preparando el motor multimedia del dispositivo…</p></div>'
  S = await api('state');
  loadProfile(S.cfg.profile)
  render()
  let polling = false
  setInterval(guard(async () => {
    if (polling) return
    polling = true
    try {
      const old = S.jobs
      const prev = S
      const next = await api('state', {
        revision: S.revision
      })
      if (prev !== S) return
      if (next.changes) {
        S.cpu = next.cpu;
        S.ram = next.ram;
        S.free = next.free
        monitor()
        const active = Object.keys(next.changes)
        if (active.length) {
          for (let j of old)
            if (active.includes(j.id)) j.progress = next.changes[j.id]
          if (['home', 'queue'].includes(page) && !dialog.open) render()
        }
        return
      }
      const finished = next.jobs.filter(j => ['done', 'failed'].includes(j.status) && old.some(x => x.id === j.id && x.status !== j.status))
      const changed = JSON.stringify(old) !== JSON.stringify(next.jobs)
      S = next;
      monitor()
      if (changed) renderHeader()
      if (changed && ['home', 'queue', 'chart'].includes(page) && !dialog.open) render()
      for (const j of finished) {
        const msg = labels[j.status] + ' · ' + j.name
        toast(msg, j.status === 'failed')
        if (S.cfg.notify && window.Notification?.permission === 'granted') new Notification(msg)
      }
    } finally {
      polling = false
    }
  }), 1400)
})()
