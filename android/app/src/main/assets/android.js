'use strict'
// Only loaded by the APK's private WebView. No HTTP server or network requests.
let androidSequence = 0
const androidPending = new Map()

function androidApi(route, data) {
  return new Promise((resolve, reject) => {
    const id = ++androidSequence
    androidPending.set(id, {resolve,reject,route})
    CineAndroid.request(id, route, JSON.stringify(data))
  })
}

async function androidReply(id, error, result) {
  const item = androidPending.get(id)
  if (!item) return
  androidPending.delete(id)
  if (error) {
    if (!S && item.route === 'state') main.innerHTML = '<p class="warning">'+e(error)+'</p>'
    return item.reject(Error(error))
  }
  try {
    if (['clip','frame'].includes(item.route)) {
      const response = await fetch(result)
      if (!response.ok) throw Error('No se pudo obtener la vista previa.')
      result = await response.blob()
    }
    item.resolve(result)
  } catch (err) { item.reject(err) }
}

function androidResult(id) {
  return '<article><strong>'+e(lookup(id).name)+'</strong><div class="row wrap">'+
    btn('exportMedia','Guardar en dispositivo','down','primary',id)+'</div></article>'
}

function androidLayout() {
  CineAndroid.ready()
  const drop = $('.drop')
  if (drop) drop.textContent = 'Selecciona archivos o una carpeta. Se trabajará con copias privadas sin modificar el original.'
  const upload = $('[data-act="upload"]')
  if (upload) upload.remove()
  const path = $('.path')
  if (path) path.textContent = 'Biblioteca privada. En Resultados puedes guardar una copia en tu dispositivo.'
  const output = $('[name="output"]')
  if (output) {
    output.readOnly = true
    output.value = CineAndroid.destination()
    output.closest('.row').insertAdjacentHTML('afterend',
      '<p>Las salidas quedan en la biblioteca privada. Esta carpeta se usa al pulsar Guardar en dispositivo y al exportar fichas.</p>' +
      btn('clearFolder','Olvidar destino','','link'))
  }
  if (page === 'folder') {
    main.insertAdjacentHTML('afterbegin','<p>Organizas las copias de la biblioteca privada. Usa Ficha para exportar los archivos renombrados.</p>')
  }
}

function androidAction(action, value) {
  switch (action) {
    case 'import': case 'upload': case 'external': case 'browse':
      external = action === 'external'
      if (action === 'browse' && !confirm('¿Importar copias de todos los archivos compatibles de la carpeta? Comprueba que haya espacio suficiente.')) return true
      CineAndroid.pick(external?'subtitle':action==='browse'?'folder':'files')
      return true
    case 'details':
      modal('Información técnica',androidResult(value)+'<pre>'+e(JSON.stringify(lookup(value),null,2))+'</pre>')
      return true
    case 'output': CineAndroid.pick('output'); return true
    case 'clearFolder': CineAndroid.pick('clear'); return true
    case 'importCfg': CineAndroid.pick('config'); return true
    case 'exportMedia': CineAndroid.save(value,null); return true
    case 'copy':
      CineAndroid.clipboard($('#message').textContent)
      toast('Créditos copiados')
      return true
  }
  return false
}

function androidDownload(name, data, type) {
  const reader = new FileReader()
  reader.onload = () => CineAndroid.save(name, reader.result.split(',')[1])
  reader.readAsDataURL(data instanceof Blob ? data : new Blob([data], {type}))
}

function androidImported(result) {
  guard(async () => {
    if (!external) return imported(result.ids,result.errors)
    external = false
    S = await api('state')
    const m = lookup(result.ids[0])
    if (!m || m.video || !m.streams.some(s=>s.kind==='subtitle')) throw Error('Selecciona subtítulos SRT, ASS o VTT.')
    c.externalId = m.id
    render()
  })()
}

function androidSettings(text) {
  guard(async () => {
    await save(JSON.parse(text))
    loadProfile(S.cfg.profile)
    render()
  })()
}

function androidBack() {
  if (dialog.open) dialog.close()
  else if (document.body.classList.contains('mobile')) document.body.classList.remove('mobile')
  else if (S && page !== 'home') go('home')
  else return false
  return true
}

document.addEventListener('change', event => {
  if (event.target.name === 'notify' && event.target.checked) CineAndroid.notifications()
})
