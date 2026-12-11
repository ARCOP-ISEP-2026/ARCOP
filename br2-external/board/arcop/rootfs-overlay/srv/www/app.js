// Interface web do servidor de ficheiros ARCOP
'use strict';

const $ = (id) => document.getElementById(id);

function formatarBytes(b) {
  const u = ['B', 'KB', 'MB', 'GB', 'TB'];
  let i = 0;
  while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
  return b.toFixed(i ? 1 : 0) + ' ' + u[i];
}

function formatarTempo(s) {
  const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
  return (d ? d + ' d ' : '') + h + ' h ' + m + ' min';
}

// Codifica cada segmento do caminho para usar num URL
function urlFicheiro(caminho) {
  return '/ficheiros/' + caminho.split('/').map(encodeURIComponent).join('/');
}

async function atualizarEstado() {
  try {
    const e = await (await fetch('/cgi-bin/estado.sh')).json();
    $('anfitriao').textContent = e.hostname;
    $('uptime').textContent = formatarTempo(e.uptime_s);
    $('carga').textContent = 'Carga: ' + e.carga;

    const memUsada = e.memoria.total_kb - e.memoria.disponivel_kb;
    $('memoria').textContent = formatarBytes(memUsada * 1024) + ' / ' + formatarBytes(e.memoria.total_kb * 1024);
    $('barra-mem').style.width = (100 * memUsada / e.memoria.total_kb) + '%';

    $('disco').textContent = formatarBytes(e.disco.usado_kb * 1024) + ' / ' + formatarBytes(e.disco.total_kb * 1024);
    $('barra-disco').style.width = (100 * e.disco.usado_kb / (e.disco.total_kb || 1)) + '%';

    $('servicos').innerHTML = '';
    for (const [nome, ativo] of Object.entries(e.servicos)) {
      const li = document.createElement('li');
      li.className = ativo ? 'on' : 'off';
      li.textContent = nome + (ativo ? ' (ativo)' : ' (parado)');
      $('servicos').appendChild(li);
    }
    $('mdstat').textContent = e.mdstat;
  } catch (err) {
    $('anfitriao').textContent = 'sem ligacao ao servidor';
  }
}

const NOMES = { imagem: 'Imagens', video: 'Vídeos', audio: 'Áudio', documento: 'Documentos', outro: 'Outros' };

function mostrarResumo(r) {
  const div = $('resumo');
  div.innerHTML = '';
  for (const [cat, v] of Object.entries(r.categorias || {})) {
    const c = document.createElement('div');
    c.className = 'cartao';
    c.innerHTML = '<h3></h3><p></p><small></small>';
    c.querySelector('h3').textContent = NOMES[cat] || cat;
    c.querySelector('p').textContent = v.n + ' ficheiro(s)';
    c.querySelector('small').textContent = formatarBytes(v.bytes);
    div.appendChild(c);
  }
}

async function carregarResumo() {
  try {
    mostrarResumo(await (await fetch('/indice/resumo.json', { cache: 'no-store' })).json());
  } catch (err) { /* indice ainda nao criado */ }
}

function abrirVisualizador(f) {
  const url = urlFicheiro(f.caminho);
  const cont = $('conteudo');
  cont.innerHTML = '';
  let el;
  if (f.categoria === 'imagem') { el = document.createElement('img'); }
  else if (f.categoria === 'video') { el = document.createElement('video'); el.controls = true; el.autoplay = true; }
  else if (f.categoria === 'audio') { el = document.createElement('audio'); el.controls = true; el.autoplay = true; }
  else { window.open(url, '_blank'); return; }
  el.src = url;
  cont.appendChild(el);
  $('visualizador').hidden = false;
}

async function pesquisar(ev) {
  if (ev) ev.preventDefault();
  const params = new URLSearchParams({ q: $('q').value, cat: $('cat').value });
  const lista = await (await fetch('/cgi-bin/pesquisa.sh?' + params)).json();
  const tbody = $('resultados');
  tbody.innerHTML = '';
  if (!lista.length) {
    tbody.innerHTML = '<tr><td colspan="5">Sem resultados.</td></tr>';
    return;
  }
  for (const f of lista) {
    const tr = document.createElement('tr');
    tr.innerHTML = '<td><a></a></td><td></td><td class="num"></td><td></td><td></td>';
    const a = tr.querySelector('a');
    a.href = urlFicheiro(f.caminho);
    a.textContent = f.caminho;
    tr.children[1].textContent = NOMES[f.categoria] || f.categoria;
    tr.children[2].textContent = formatarBytes(f.tamanho);
    tr.children[3].textContent = f.data;
    if (['imagem', 'video', 'audio'].includes(f.categoria)) {
      const b = document.createElement('button');
      b.textContent = f.categoria === 'imagem' ? 'Ver' : '▶ Reproduzir';
      b.onclick = () => abrirVisualizador(f);
      tr.children[4].appendChild(b);
    }
    tbody.appendChild(tr);
  }
}

async function reindexar() {
  $('reindexar').disabled = true;
  $('reindexar').textContent = 'A indexar...';
  try {
    mostrarResumo(await (await fetch('/cgi-bin/reindexar.sh', { method: 'POST' })).json());
    await pesquisar();
  } finally {
    $('reindexar').disabled = false;
    $('reindexar').textContent = 'Atualizar índice';
  }
}

function fecharVisualizador() {
  $('visualizador').hidden = true;
  $('conteudo').innerHTML = '';   // para a reproducao
}

$('form-pesquisa').addEventListener('submit', pesquisar);
$('reindexar').addEventListener('click', reindexar);
$('fechar').addEventListener('click', fecharVisualizador);
$('visualizador').addEventListener('click', (e) => { if (e.target.id === 'visualizador') fecharVisualizador(); });

atualizarEstado();
carregarResumo();
pesquisar();
setInterval(atualizarEstado, 5000);
