/* All assets are local: no CDN, analytics or external font requests. */
const $ = (id) => document.getElementById(id);
let term, fit, socket, poll, resizeObserver, refreshing = false;
let uploadReady = false, uploading = false, uploadRequest, uploadDrive, folderRequest, uploadFolder = '';
const bytes = (n) => `${(n / 1024 ** 3).toFixed(1)} GiB`;
const status = (text) => {
  const connection = $('connection');
  connection.textContent = text;
  connection.classList.toggle('connected', text === 'Connected');
};
function uploadControls() {
  const disabled = !uploadReady || uploading || !!folderRequest;
  for (const id of ['upload-choose', 'upload-folder', 'upload-folder-name', 'upload-create']) $(id).disabled = disabled;
  $('upload-up').disabled = disabled || !uploadFolder;
}
function folderURL(path, folder) {
  return path + '?' + new URLSearchParams({folder});
}
async function openUploadFolder(folder, newName) {
  if (!uploadDrive || folderRequest) return;
  const request = folderRequest = {};
  uploadControls();
  try {
    if (newName) {
      await api(folderURL('/api/upload/folders', folder), {name: newName});
      if (folderRequest !== request) return;
      $('upload-folder-name').value = '';
      folder = [folder, newName].filter(Boolean).join('/');
    }
    const {folders} = await api(folderURL('/api/upload', folder));
    if (folderRequest !== request) return;
    const select = $('upload-folder');
    select.replaceChildren(new Option('Open a folder…', ''), ...folders.map(name => new Option(name, name)));
    uploadFolder = folder;
    $('upload-path').textContent = folder ? 'Media library / ' + folder.split('/').join(' / ') : 'Media library';
    uploadReady = true;
    $('upload-status').textContent = 'Drop files here or choose files to upload.';
  } catch (error) {
    if (folderRequest === request) {
      $('upload-folder').value = '';
      $('upload-status').textContent = error.message;
    }
  } finally {
    if (folderRequest === request) folderRequest = undefined;
    uploadControls();
  }
}
function updateUploadDrive(media) {
  const drive = media?.available ? media.expected_uuid : undefined;
  if (drive !== uploadDrive || !drive) {
    folderRequest = undefined;
    uploadReady = false;
    uploadDrive = drive;
    uploadFolder = '';
    $('upload-path').textContent = 'Media library';
    $('upload-folder').replaceChildren(new Option('Open a folder…', ''));
    uploadControls();
  }
  if (!drive) $('upload-status').textContent = media?.reason || 'Media drive unavailable';
  else if (!uploadReady) openUploadFolder('');
}
function sendFile(file, folder, progress, message) {
  return new Promise((resolve, reject) => {
    const xhr = uploadRequest = new XMLHttpRequest();
    xhr.open('POST', '/api/upload?' + new URLSearchParams({name: file.name, folder}));
    xhr.setRequestHeader('Content-Type', 'application/octet-stream');
    xhr.upload.onprogress = event => {
      progress.value = event.total ? event.loaded / event.total : 0;
      message.textContent = progress.value === 1 ? 'Saving…' : `${Math.round(progress.value * 100)}%`;
    };
    xhr.onload = () => xhr.status === 201 ? resolve() : reject(new Error(xhr.responseText || 'Upload failed'));
    xhr.onerror = () => reject(new Error('Connection lost. Choose this file to try again.'));
    xhr.onabort = () => reject(new Error('Upload canceled'));
    xhr.send(file);
  });
}
async function uploadFiles(files) {
  if (!uploadReady || folderRequest || uploading || !files.length) return;
  uploading = true;
  uploadControls();
  const folder = uploadFolder;
  const drive = uploadDrive;
  const queue = $('upload-queue');
  queue.replaceChildren();
  const jobs = Array.from(files, file => {
    const row = document.createElement('li');
    const title = document.createElement('span');
    title.textContent = file.name;
    const progress = document.createElement('progress');
    progress.max = 1; progress.value = 0;
    progress.setAttribute('aria-label', file.name);
    const message = document.createElement('small');
    message.textContent = 'Queued';
    row.append(title, progress, message); queue.append(row);
    return {file, progress, message};
  });
  try {
    for (const {file, progress, message} of jobs) {
      if (!uploadReady || uploadDrive !== drive) {
        message.textContent = 'Media drive unavailable';
        continue;
      }
      message.textContent = 'Uploading…';
      try {
        await sendFile(file, folder, progress, message);
        progress.value = 1;
        message.textContent = 'Uploaded';
      } catch (error) { message.textContent = error.message; }
    }
  } finally {
    uploading = false; uploadRequest = undefined;
    uploadControls();
    refresh();
  }
}
async function api(path, data) {
  const response = await fetch(path, data === undefined ? {} : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data),
  });
  if (!response.ok) { const error = new Error(await response.text()); error.status = response.status; throw error; }
  return response.json();
}
function card(label, value, note) {
  const box = document.createElement('div'); box.className = 'card';
  for (const [tag, text] of [['span', label], ['strong', value], ['small', note]]) {
    const element = document.createElement(tag); element.textContent = text; box.append(element);
  }
  return box;
}
async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    const s = await api('/api/info');
    const hours = Math.floor(s.uptime_seconds / 3600);
    $('summary').replaceChildren(
      card('Host', s.hostname, `${s.architecture} · ${s.kernel}`),
      card('OS profile', s.appliance?.version || 'Unmanaged image',
        s.appliance?.status === 'package-declared' ? `${s.appliance.kernel_matches ? 'Kernel matches profile' : 'Kernel differs from profile'} · atomic updates unavailable` : 'Package release identity unavailable'),
      card('Uptime', `${hours}h ${Math.floor(s.uptime_seconds % 3600 / 60)}m`, `Load ${s.load.map(n => n.toFixed(2)).join(' / ')}`),
      card('Memory', bytes(s.memory.total - s.memory.available), `${bytes(s.memory.total)} total`),
      card('Root storage', bytes(s.disk.available), s.disk.low_space ? 'Low space · media processing must stop' : `${bytes(s.disk.total)} total · available`),
      card('Temperature', s.temperatures.length ? `${Math.max(...s.temperatures.map(t => t.celsius)).toFixed(1)} °C` : 'Unavailable',
        s.temperatures.map(t => `${t.name}: ${t.celsius.toFixed(1)} °C`).join(' · ') || 'Sensor readings are not available'),
      card('Console sessions', String(s.console?.authenticated_sessions ?? 0), `${s.console?.open_terminals ?? 0} open terminals`),
    );
    $('network').textContent = s.interfaces.map(n => [
      `${n.name} · ${n.state}${n.speed_mbps ? ` · ${n.speed_mbps} Mbps ${n.duplex || ''}` : ''}`,
      n.addresses.join('  ') || 'No address', n.mac ? `MAC ${n.mac}` : '',
    ].filter(Boolean).join('\n')).join('\n\n') || 'Network data unavailable';
    $('services').textContent = Object.entries(s.services).map(([name, state]) => {
      const detail = s.service_details?.[name];
      const note = name === 'jellyfin' && s.jellyfin_diagnostic_mask ? ' · masked by diagnostic boot' :
        detail?.LoadState?.startsWith('masked') ? ' · masked' : detail?.Result && detail.Result !== 'success' ? ` · ${detail.Result}` : '';
      return `${name.padEnd(23)} ${state}${note}`;
    }).join('\n');
    const net = s.network || {};
    $('clients').textContent = [
      'Established inbound TCP connections',
      ...(net.connections?.map(c => `${c.service} · ${c.remote_address}:${c.remote_port} → ${c.local_address}:${c.local_port}`) || []),
      ...(!net.connections?.length ? ['No observable inbound connections in this snapshot.'] : []),
      '', 'Default IPv4 routes',
      ...(net.default_routes?.map(r => `${r.interface} → ${r.gateway || 'on-link'}${r.metric == null ? '' : ` · metric ${r.metric}`}`) || []),
    ].join('\n');
    const media = s.media;
    $('media-storage').textContent = media ? [
      media.available ? 'Ready · \\\\'+s.hostname+'\\Media' : `Unavailable · ${media.reason}`,
      `Mount: ${media.mountpoint} · Share directory: ${media.share_path}`,
      `Source: ${media.source || 'not mounted'} · Filesystem: ${media.filesystem || 'unknown'}`,
      `UUID: ${media.uuid || 'unknown'} · Registered: ${media.expected_uuid || 'not configured'}`,
      ...media.drives.map(d => `${d.path} · ${d.model || 'unknown model'} · ${d.transport || 'unknown bus'} · ${bytes(d.size)}`),
      ...(media.available ? [`${bytes(media.available_bytes)} available of ${bytes(media.total_bytes)}`] : ['Network writes are blocked; Debian root storage is never the fallback.']),
    ].join('\n') : 'Media storage information is unavailable';
    updateUploadDrive(media);
    $('shell-user').textContent = `· ${s.username}`;
  } catch (error) {
    if (error.status === 401) signedOut('Session expired · sign in again');
    else status(`System info unavailable: ${error.message}`);
  }
  finally { refreshing = false; }
}
function send(data) { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(data)); }
async function connect() {
  if (socket) { socket.onclose = null; socket.close(); socket = null; }
  if (!term) {
    // Explicit local WASM URL avoids embedded-data URL restrictions and CDN use.
    const ghostty = await GhosttyWeb.Ghostty.load('/ghostty-vt.wasm');
    const colors = getComputedStyle(document.documentElement);
    term = new GhosttyWeb.Terminal({ghostty, fontSize: 14, cursorBlink: true,
      scrollback: 2000, theme: {
        background: colors.getPropertyValue('--terminal-background').trim(),
        foreground: colors.getPropertyValue('--text').trim(),
        cursor: colors.getPropertyValue('--accent').trim(),
        cursorAccent: colors.getPropertyValue('--accent-ink').trim(),
      }});
    fit = new GhosttyWeb.FitAddon(); term.loadAddon(fit); term.open($('terminal'));
    term.onData(data => {
      const characters = Array.from(data);
      for (let n = 0; n < characters.length; n += 2048) send({type: 'input', data: characters.slice(n, n + 2048).join('')});
    });
    term.onResize(({cols, rows}) => send({type: 'resize', cols, rows}));
    resizeObserver = new ResizeObserver(() => fit?.fit());
    resizeObserver.observe($('terminal'));
  } else { term.reset(); }
  status('Connecting terminal…');
  socket = new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws`);
  socket.binaryType = 'arraybuffer';
  const decoder = new TextDecoder();
  socket.onopen = () => { status('Connected'); fit.fit(); send({type: 'resize', cols: term.cols, rows: term.rows}); term.focus(); };
  socket.onmessage = event => term.write(decoder.decode(event.data, {stream: true}));
  socket.onclose = () => status('Terminal disconnected · use Reconnect');
  socket.onerror = () => status('Terminal connection failed');
}
async function dashboard() {
  $('login').hidden = true; $('dashboard').hidden = false;
  await refresh();
  startPolling();
  try { await connect(); } catch (error) { status(`Terminal unavailable: ${error.message}`); }
}
function startPolling() {
  clearInterval(poll);
  if (!document.hidden && !$('dashboard').hidden) poll = setInterval(refresh, 5000);
}
function signedOut(message) {
  clearInterval(poll);
  if (socket) { socket.onclose = null; socket.onmessage = null; socket.close(); socket = null; }
  resizeObserver?.disconnect(); term?.dispose(); term = undefined; fit = undefined;
  $('terminal').replaceChildren(); $('summary').replaceChildren();
  $('network').textContent = ''; $('services').textContent = '';
  $('media-storage').textContent = '';
  updateUploadDrive();
  uploadRequest?.abort();
  $('upload-queue').replaceChildren();
  $('clients').textContent = '';
  $('dashboard').hidden = true; $('login').hidden = false; status(message);
}
document.addEventListener('visibilitychange', () => {
  startPolling();
  if (!document.hidden && !$('dashboard').hidden) refresh();
});
$('login').addEventListener('submit', async event => {
  event.preventDefault(); $('error').textContent = '';
  const button = event.target.querySelector('button'); button.disabled = true;
  try {
    const fields = new FormData(event.target);
    await api('/api/login', Object.fromEntries(fields));
    event.target.password.value = ''; await dashboard();
  } catch (error) { $('error').textContent = error.message; }
  finally { button.disabled = false; }
});
$('reconnect').onclick = () => connect().catch(error => status(error.message));
$('upload-choose').onclick = () => $('upload-files').click();
$('upload-folder').onchange = event => {
  if (event.target.value) openUploadFolder([uploadFolder, event.target.value].filter(Boolean).join('/'));
};
$('upload-up').onclick = () => openUploadFolder(uploadFolder.split('/').slice(0, -1).join('/'));
$('upload-new-folder').onsubmit = event => {
  event.preventDefault();
  const name = $('upload-folder-name').value.trim();
  if (name && uploadReady && !uploading) openUploadFolder(uploadFolder, name);
};
$('upload-files').onchange = event => {
  uploadFiles(event.target.files);
  event.target.value = '';
};
$('media-upload').ondragover = event => {
  event.preventDefault();
  $('media-upload').classList.toggle('dragging', uploadReady && !uploading);
};
$('media-upload').ondragleave = () => $('media-upload').classList.remove('dragging');
$('media-upload').ondrop = event => {
  event.preventDefault();
  $('media-upload').classList.remove('dragging');
  uploadFiles(event.dataTransfer.files);
};
$('logout').onclick = async () => {
  try { await api('/api/logout', {}); } finally {
    signedOut('Signed out');
  }
};
api('/api/info').then(dashboard).catch(() => {});
