// Auditoria Magazan - Renderer (frontend)
const app = document.getElementById('app');

// --- SVG icons (substituem emojis) ---
const SVG_TRASH_INLINE = '<svg class="svg-ico-sub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/></svg>';
const SVG_CHECK_INLINE = '<svg class="svg-ico-sub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
const SVG_CLOSE_INLINE = '<svg class="svg-ico-sub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
const SVG_SEARCH_INLINE = '<svg class="svg-ico-sub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>';
const SVG_BOX_INLINE = '<svg class="svg-ico-sub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>';
const SVG_EDIT_INLINE = '<svg class="svg-ico-sub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>';

let state = {
  config: { banco_txt: '', loja: 'LOJA 36 - PARAGOMINAS' },
  banco: [],
  bipados: [],
  relatorio: [],
  filtroRel: 'todos',
  buscaRel: '',
  buscaBip: ''
};

let bancoIndex = { ean: new Map(), codigo: new Map(), codigoLimpo: new Map() };
const MAX_RENDER_ROWS = 1500;
const CHUNK_SIZE = 3000;
const MAX_PDF_ROWS = 100000;

let _eanRemocaoBipPendente = null;
let _limparPendente = false;
let _limparTimer = null;
const MAX_HISTORY = 5;
let _undoStack = [];
let _redoStack = [];
let _timerBuscaRel = null;
let _timerBuscaBanco = null;
let _eanBipadoParaSeguir = null;
let _bipSelecionados = new Set();
let _bipExclusaoLotePendente = false;

function pausaUI() {
  return new Promise(resolve => setTimeout(resolve, 0));
}

function definirCacheBusca(obj, valor) {
  try {
    Object.defineProperty(obj, '_busca', {
      value: valor,
      writable: true,
      configurable: true,
      enumerable: false
    });
  } catch (e) {
    obj._busca = valor;
  }
}

function buscaProduto(p) {
  if (!p._busca) definirCacheBusca(p, _normalizar([p.ean, p.codigo, p.descricao].join(' ')));
  return p._busca;
}

function buscaRelatorio(r) {
  if (!r._busca) definirCacheBusca(r, _normalizar([r.codigo, r.ean, r.descricao, r.obs, r.status].join(' ')));
  return r._busca;
}

function _normalizar(s) {
  return String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
}
function _highlight(str, termo) {
  const esc = escapeHtml(str);
  if (!termo || !termo.trim()) return esc;
  const re = new RegExp('(' + termo.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
  return esc.replace(re, '<mark class="search-hit">$1</mark>');
}

// ---------- Utilidades ----------
function parseQtd(v) {
  v = String(v || '').trim();
  if (!v) return 0;
  if (v.includes(',') && v.includes('.')) v = v.replace(/\./g, '').replace(',', '.');
  else if (v.includes(',')) v = v.replace(',', '.');
  const n = parseFloat(v);
  return isNaN(n) ? 0 : Math.round(n);
}

function splitLinhaBanco(ln) {
  for (const sep of ['|', '\t', ';']) {
    if (!ln.includes(sep)) continue;
    const campos = ln.split(sep).map(p => p.trim());
    while (campos.length && campos[0] === '') campos.shift();
    while (campos.length && campos[campos.length - 1] === '') campos.pop();
    if (campos.length >= 3) return campos;
  }
  const m = ln.trim().match(/^(\d{6,14})\s+([A-Za-z0-9][A-Za-z0-9./-]{0,24})\s+(.+?)\s+(-?\d+(?:[.,]\d+)?)$/);
  if (m) return [m[1], m[2], m[3], m[4]];
  return null;
}

function parseLinhaBanco(ln) {
  if (!ln.trim()) return null;
  const campos = splitLinhaBanco(ln);
  if (!campos || campos.length < 3) return null;
  const naoVazios = campos
    .map((valor, idx) => ({ valor: String(valor || '').trim(), idx }))
    .filter(c => c.valor !== '');
  if (naoVazios.length < 3) return null;

  const qtdInfo = naoVazios[naoVazios.length - 1];
  const qtd = parseQtd(qtdInfo.valor);

  let eanInfo = naoVazios.find(c => /^\d{6,14}$/.test(c.valor));
  if (!eanInfo) eanInfo = naoVazios[0];

  let codigoInfo = naoVazios.find(c =>
    c.idx > eanInfo.idx &&
    c.idx < qtdInfo.idx &&
    c.valor !== eanInfo.valor &&
    /^[A-Za-z0-9][A-Za-z0-9./-]{0,24}$/.test(c.valor)
  );
  if (!codigoInfo && naoVazios[0].idx < eanInfo.idx) codigoInfo = naoVazios[0];

  const descInicio = codigoInfo ? codigoInfo.idx + 1 : eanInfo.idx + 1;
  let descricao = campos
    .filter((valor, idx) => idx >= descInicio && idx < qtdInfo.idx && String(valor || '').trim() !== '')
    .join(' ')
    .trim();
  if (!descricao && codigoInfo) {
    descricao = campos
      .filter((valor, idx) => idx > eanInfo.idx && idx < qtdInfo.idx && idx !== codigoInfo.idx && String(valor || '').trim() !== '')
      .join(' ')
      .trim();
  }

  let codigo = codigoInfo ? codigoInfo.valor : '';
  if (!codigo) {
    const campoComCodigoDescricao = campos
      .filter((valor, idx) => idx > eanInfo.idx && idx < qtdInfo.idx && String(valor || '').trim() !== '')
      .map(valor => String(valor || '').trim())
      .join(' ')
      .trim();
    const m = campoComCodigoDescricao.match(/^([A-Za-z0-9][A-Za-z0-9./-]{0,24})\s+(.+)$/);
    if (m) {
      codigo = m[1];
      descricao = m[2].trim();
    }
  }

  const ean = eanInfo.valor;
  if (!ean || !descricao) return null;
  const produto = { ean, codigo, descricao, qtd };
  definirCacheBusca(produto, _normalizar([ean, codigo, descricao].join(' ')));
  return produto;
}

function parseBanco(txt) {
  const out = [];
  const linhas = txt.split(/\r?\n/);
  for (const ln of linhas) {
    const produto = parseLinhaBanco(ln);
    if (produto) out.push(produto);
  }
  return out;
}

async function parseBancoAsync(txt, onProgress) {
  const out = [];
  const linhas = txt.split(/\r?\n/);
  for (let i = 0; i < linhas.length; i++) {
    const produto = parseLinhaBanco(linhas[i]);
    if (produto) out.push(produto);
    if (i > 0 && i % CHUNK_SIZE === 0) {
      if (onProgress) onProgress(out.length, linhas.length);
      await pausaUI();
    }
  }
  if (onProgress) onProgress(out.length, linhas.length);
  return out;
}

// Remove tudo que não é letra/número (ex.: "3467797-6" -> "34677976")
function _limparCodigo(v) {
  return String(v || '').toLowerCase().replace(/[^a-z0-9]/g, '');
}

function rebuildBancoIndex() {
  const ean = new Map();
  const codigo = new Map();
  const codigoLimpo = new Map();
  for (const p of state.banco) {
    definirCacheBusca(p, _normalizar([p.ean, p.codigo, p.descricao].join(' ')));
    const eanKey = String(p.ean || '').trim();
    const codigoKey = String(p.codigo || '').trim();
    if (eanKey && !ean.has(eanKey)) ean.set(eanKey, p);
    if (codigoKey && !codigo.has(codigoKey)) codigo.set(codigoKey, p);
    const limpo = _limparCodigo(codigoKey);
    if (limpo && !codigoLimpo.has(limpo)) codigoLimpo.set(limpo, p);
  }
  bancoIndex = { ean, codigo, codigoLimpo };
}

function encontrarProdutoBanco(valor) {
  const key = String(valor || '').trim();
  // 1º: correspondência exata (EAN ou código como está no banco)
  const exato = bancoIndex.ean.get(key) || bancoIndex.codigo.get(key);
  if (exato) return exato;
  // 2º: código sem o "-" / separadores (ex.: 34677976 acha 3467797-6)
  const limpo = _limparCodigo(key);
  if (!limpo) return null;
  return bancoIndex.ean.get(limpo) || bancoIndex.codigoLimpo.get(limpo) || null;
}

function agruparBipados() {
  const map = new Map();
  for (let i = 0; i < state.bipados.length; i++) {
    const b = state.bipados[i];
    const k = b.ean;
    if (!map.has(k)) map.set(k, { qtd: 0, descricao: b.descricao || '', codigo: b.codigo || '', lastIndex: i });
    const it = map.get(k);
    it.qtd += (b.qtd || 1);
    it.lastIndex = i;
    if (!it.descricao && b.descricao) it.descricao = b.descricao;
    if (!it.codigo && b.codigo) it.codigo = b.codigo;
  }
  return map;
}

function toast(msg) {
  const antigo = document.getElementById('app-toast');
  if (antigo && antigo.parentNode) antigo.parentNode.removeChild(antigo);

  const el = document.createElement('div');
  el.id = 'app-toast';
  el.className = 'app-toast';
  el.textContent = String(msg || '');
  document.body.appendChild(el);

  setTimeout(() => el.classList.add('show'), 0);
  setTimeout(() => {
    el.classList.remove('show');
    setTimeout(() => {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 250);
  }, 4500);
}

function focarCampoBipagem(selecionar) {
  const el = document.getElementById('inp-bip');
  if (!el) return false;
  el.focus();
  if (selecionar) el.select();
  return true;
}

function focarCampoBipagemDepois() {
  setTimeout(() => focarCampoBipagem(), 0);
  setTimeout(() => focarCampoBipagem(), 80);
}

function limparBuscaBipVisual() {
  const inpBusca = document.getElementById('inp-search-bip');
  if (inpBusca) {
    inpBusca.value = state.buscaBip || '';
    if (inpBusca.parentElement) inpBusca.parentElement.classList.toggle('has-value', !!inpBusca.value);
  }
}

function produtoBipadoVisivelNaBusca(item) {
  const busca = _normalizar(state.buscaBip);
  if (!busca) return true;
  return _normalizar([item.ean, item.codigo, item.descricao].join(' ')).includes(busca);
}

function seguirProdutoBipadoDepois(ean) {
  _eanBipadoParaSeguir = String(ean || '').trim();
  if (!_eanBipadoParaSeguir) return;
  setTimeout(() => seguirProdutoBipado(_eanBipadoParaSeguir), 0);
  setTimeout(() => seguirProdutoBipado(_eanBipadoParaSeguir), 80);
}

function seguirProdutoBipado(ean) {
  const tb = document.getElementById('tbody-bip');
  if (!tb || !ean) return false;
  const alvo = Array.from(tb.querySelectorAll('tr[data-ean-bip]'))
    .find(tr => tr.dataset.eanBip === ean);
  if (!alvo) return false;

  alvo.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'smooth' });
  alvo.classList.remove('bip-seguindo');
  // Reinicia a animação quando o mesmo produto é bipado várias vezes.
  void alvo.offsetWidth;
  alvo.classList.add('bip-seguindo');
  setTimeout(() => alvo.classList.remove('bip-seguindo'), 1600);
  return true;
}

function limparSelecoesBipInvalidas() {
  if (!_bipSelecionados.size) return;
  const existentes = new Set(state.bipados.map(b => String((b && b.ean) || '')));
  for (const key of Array.from(_bipSelecionados)) {
    if (!existentes.has(key)) _bipSelecionados.delete(key);
  }
}

function resetExclusaoLoteBip() {
  _bipExclusaoLotePendente = false;
  updateBipSelecaoUI();
}

function updateBipSelecaoUI() {
  const qtd = _bipSelecionados.size;
  const btn = document.getElementById('btn-excluir-bip-selecionados');
  if (btn) {
    btn.disabled = qtd === 0;
    btn.textContent = _bipExclusaoLotePendente
      ? `CONFIRMAR APAGAR (${qtd})`
      : `APAGAR SELECIONADOS${qtd ? ' (' + qtd + ')' : ''}`;
    btn.innerHTML = (_bipExclusaoLotePendente ? SVG_CHECK_INLINE : SVG_TRASH_INLINE) + ' ' + btn.textContent;
  }
  const chkAll = document.getElementById('chk-bip-all');
  if (chkAll) {
    const checks = Array.from(document.querySelectorAll('.chk-bip-item'));
    const marcados = checks.filter(c => c.checked).length;
    chkAll.checked = checks.length > 0 && marcados === checks.length;
    chkAll.indeterminate = marcados > 0 && marcados < checks.length;
  }
}

function excluirBipadosSelecionados() {
  const selecionados = new Set(_bipSelecionados);
  if (!selecionados.size) {
    toast('Nenhum item selecionado.');
    return;
  }
  if (!_bipExclusaoLotePendente) {
    _bipExclusaoLotePendente = true;
    updateBipSelecaoUI();
    toast(`Clique novamente em APAGAR SELECIONADOS para confirmar.
${selecionados.size} item(ns) serão removidos da coleta.`);
    return;
  }

  const removidos = [];
  const restantes = [];
  for (let i = 0; i < state.bipados.length; i++) {
    const b = state.bipados[i];
    if (selecionados.has(String((b && b.ean) || ''))) removidos.push({ bipado: b, index: i });
    else restantes.push(b);
  }
  if (!removidos.length) {
    _bipSelecionados.clear();
    resetExclusaoLoteBip();
    preencherTabelaBip();
    toast('Nenhum item selecionado encontrado na coleta.');
    return;
  }

  state.bipados = restantes;
  _bipSelecionados.clear();
  _bipExclusaoLotePendente = false;
  _eanRemocaoBipPendente = null;
  window.api.saveBipados(state.bipados);
  setUndoAction('bipagens excluídas em lote', async () => {
    removidos
      .slice()
      .sort((a, b) => a.index - b.index)
      .forEach(item => {
        const pos = Math.min(item.index, state.bipados.length);
        state.bipados.splice(pos, 0, item.bipado);
      });
    await window.api.saveBipados(state.bipados);
  }, async () => {
    const chaves = new Set(removidos.map(item => String((item.bipado && item.bipado.ean) || '')));
    state.bipados = state.bipados.filter(b => !chaves.has(String((b && b.ean) || '')));
    await window.api.saveBipados(state.bipados);
  });
  preencherTabelaBip();
  focarCampoBipagemDepois();
  toast(`${removidos.length} bipagem(ns) removida(s).`);
}

function setUndoAction(label, undo, redo) {
  _undoStack.push({ label, undo, redo });
  if (_undoStack.length > MAX_HISTORY) _undoStack.shift();
  // Uma nova ação invalida o histórico de refazer.
  _redoStack = [];
  updateUndoButton();
}

function clearUndoAction() {
  _undoStack = [];
  _redoStack = [];
  updateUndoButton();
}

function updateUndoButton() {
  const btnUndo = document.getElementById('btn-desfazer');
  if (btnUndo) {
    const top = _undoStack.length ? _undoStack[_undoStack.length - 1] : null;
    btnUndo.disabled = !top;
    btnUndo.title = top
      ? `Desfazer: ${top.label} (${_undoStack.length}/${MAX_HISTORY})`
      : 'Nenhuma ação para desfazer';
  }
  const btnRedo = document.getElementById('btn-refazer');
  if (btnRedo) {
    const topR = _redoStack.length ? _redoStack[_redoStack.length - 1] : null;
    btnRedo.disabled = !topR;
    btnRedo.title = topR
      ? `Refazer: ${topR.label} (${_redoStack.length}/${MAX_HISTORY})`
      : 'Nenhuma ação para refazer';
  }
}

function refreshVisibleScreen() {
  if (document.getElementById('tbody-bip')) preencherTabelaBip();
  if (document.getElementById('tbody-rel')) {
    renderResumoRelatorio();
    preencherTabelaRel();
  }
  if (document.getElementById('tbody-banco')) {
    preencherTabelaBanco();
    atualizarBancoInfo();
  }
  if (document.getElementById('card-banco')) renderHome();
}

async function desfazerUltimaAcao() {
  if (!_undoStack.length) {
    toast('Nenhuma ação para desfazer.');
    return;
  }
  const action = _undoStack.pop();
  await action.undo();
  if (action.redo) {
    _redoStack.push(action);
    if (_redoStack.length > MAX_HISTORY) _redoStack.shift();
  }
  updateUndoButton();
  refreshVisibleScreen();
  toast('Ação desfeita: ' + action.label);
}

async function refazerUltimaAcao() {
  if (!_redoStack.length) {
    toast('Nenhuma ação para refazer.');
    return;
  }
  const action = _redoStack.pop();
  if (action.redo) await action.redo();
  _undoStack.push(action);
  if (_undoStack.length > MAX_HISTORY) _undoStack.shift();
  updateUndoButton();
  refreshVisibleScreen();
  toast('Ação refeita: ' + action.label);
}

// ---------- Inicialização ----------
async function init() {
  state.config    = await window.api.loadConfig();
  state.bipados   = await window.api.loadBipados();
  state.relatorio = await window.api.loadRelatorio();

  document.getElementById('loja-nome').textContent = state.config.loja || 'LOJA 36 - PARAGOMINAS';

  if (state.config.banco_txt) {
    const txt = await window.api.readFile(state.config.banco_txt);
    if (txt) state.banco = await parseBancoAsync(txt);
  }
  rebuildBancoIndex();

  bindMenu();
  goto('home');
}

function bindMenu() {
  document.querySelectorAll('[data-tela]').forEach(el => {
    el.addEventListener('click', () => goto(el.dataset.tela));
  });
  document.getElementById('btn-conferir').addEventListener('click', gerarConferencia);
  document.getElementById('btn-limpar').addEventListener('click', limpar);
  document.getElementById('btn-desfazer').addEventListener('click', desfazerUltimaAcao);
  const btnRefazer = document.getElementById('btn-refazer');
  if (btnRefazer) btnRefazer.addEventListener('click', refazerUltimaAcao);
  updateUndoButton();
}

function resetBotaoLimpar() {
  _limparPendente = false;
  if (_limparTimer) {
    clearTimeout(_limparTimer);
    _limparTimer = null;
  }
  const btn = document.getElementById('btn-limpar');
  if (!btn) return;
  btn.classList.remove('confirmar-limpar');
  const lbl = btn.querySelector('.btn-lbl');
  if (lbl && lbl.dataset.original) lbl.innerHTML = lbl.dataset.original;
}

// ---------- Roteamento ----------
function goto(tela) {
  // Remove atalhos globais registrados por telas anteriores (evita bug do foco)
  try { document.removeEventListener('keydown', _atalhoBuscaRel); } catch(e) {}
  try { document.removeEventListener('keydown', _atalhoBuscaBanco); } catch(e) {}
  try { document.removeEventListener('keydown', _atalhoBuscaBip); } catch(e) {}

  app.innerHTML = '';
  const tpl = document.getElementById('tpl-' + tela);
  if (!tpl) { renderHome(); return; }
  app.appendChild(tpl.content.cloneNode(true));

  // sub-bar navigation
  app.querySelectorAll('[data-tela]').forEach(el => {
    el.addEventListener('click', () => goto(el.dataset.tela));
  });

  if (tela === 'home')      renderHome();
  if (tela === 'coletar')   renderColetar();
  if (tela === 'relatorio') renderRelatorio();
  if (tela === 'banco')     renderBanco();
  if (tela === 'config')    renderConfig();
  updateUndoButton();
}

function renderHome() {
  const totalBip = state.bipados.reduce((s, b) => s + (b.qtd || 1), 0);
  const cb = document.getElementById('card-banco');
  const cp = document.getElementById('card-bip');
  const cr = document.getElementById('card-rel');
  if (cb) cb.textContent = state.banco.length.toLocaleString('pt-BR');
  if (cp) cp.textContent = totalBip.toLocaleString('pt-BR');
  if (cr) cr.textContent = state.relatorio.length.toLocaleString('pt-BR');
}

// ---------- COLETAR ----------
function renderColetar() {
  const inp = document.getElementById('inp-bip');
  const qtd = document.getElementById('inp-qtd');
  const st  = document.getElementById('bip-status');
  const inpBusca = document.getElementById('inp-search-bip');
  const btnClear = document.getElementById('btn-clear-bip');

  // Foco robusto: tenta várias vezes, deixando o DOM assentar
  const foca = () => focarCampoBipagem();
  setTimeout(foca, 0);
  setTimeout(foca, 50);
  setTimeout(foca, 200);

  // Se o usuário clicar em qualquer lugar da página de coletar, joga o foco no campo
  const pgColetar = app.querySelector('.pg-coletar');
  if (pgColetar) {
    pgColetar.addEventListener('click', e => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'BUTTON') return;
      foca();
    });
  }

  // Separa o texto do campo em vários códigos (espaço, quebra de linha, tab, vírgula ou ponto e vírgula)
  const separarCodigos = txt => String(txt || '').split(/[\s,;]+/).map(c => c.trim()).filter(Boolean);

  // Lança um ou vários códigos de uma vez (um único DESFAZER desfaz o lote inteiro)
  const registrarCodigos = codigos => {
    if (!codigos.length) return;
    const q = parseInt(qtd.value) || 1;
    const novos = [];
    let achados = 0, naoAchados = 0, ultimoProd = null;
    for (const cod of codigos) {
      const prod = encontrarProdutoBanco(cod);
      if (prod) {
        novos.push({ ean: prod.ean, codigo: prod.codigo, descricao: prod.descricao, qtd: q });
        achados++; ultimoProd = prod;
      } else {
        novos.push({ ean: cod, codigo: '', descricao: '', qtd: q });
        naoAchados++;
      }
    }
    state.bipados.push(...novos);

    if (codigos.length === 1) {
      if (ultimoProd) {
        st.textContent = 'OK: ' + ultimoProd.descricao.substring(0, 40);
        st.className = 'ok';
      } else {
        st.textContent = 'Produto NÃO encontrado no banco!';
        st.className = 'err';
      }
    } else {
      st.textContent = codigos.length + ' códigos lançados: ' + achados + ' OK' +
        (naoAchados ? ', ' + naoAchados + ' NÃO encontrado(s) no banco!' : '');
      st.className = naoAchados ? 'err' : 'ok';
    }

    window.api.saveBipados(state.bipados);
    setUndoAction(novos.length > 1 ? 'bipagens adicionadas' : 'bipagem adicionada', async () => {
      for (const n of novos) {
        const idx = state.bipados.lastIndexOf(n);
        if (idx >= 0) state.bipados.splice(idx, 1);
      }
      await window.api.saveBipados(state.bipados);
    }, async () => {
      state.bipados.push(...novos);
      await window.api.saveBipados(state.bipados);
    });
    if (!novos.every(produtoBipadoVisivelNaBusca)) {
      state.buscaBip = '';
      limparBuscaBipVisual();
    }
    inp.value = ''; qtd.value = '1'; focarCampoBipagem();
    preencherTabelaBip();
    seguirProdutoBipadoDepois(novos[novos.length - 1].ean);
    focarCampoBipagemDepois();
  };

  // Enter: aceita 1 código (bipador) ou vários digitados/colados no campo
  inp.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      registrarCodigos(separarCodigos(inp.value));
    }
  });

  // Colar: se vier mais de um código (ex.: coluna copiada do Excel), lança todos na hora
  inp.addEventListener('paste', e => {
    const texto = (e.clipboardData || window.clipboardData).getData('text');
    const codigos = separarCodigos(texto);
    if (codigos.length > 1) {
      e.preventDefault();
      registrarCodigos(codigos);
    }
  });

  if (inpBusca) {
    const wrap = inpBusca.parentElement;
    const aplicarBusca = () => {
      state.buscaBip = inpBusca.value;
      if (wrap) wrap.classList.toggle('has-value', !!inpBusca.value);
      preencherTabelaBip();
    };
    inpBusca.value = state.buscaBip || '';
    if (wrap) wrap.classList.toggle('has-value', !!inpBusca.value);
    inpBusca.addEventListener('input', aplicarBusca);
    inpBusca.addEventListener('keydown', e => {
      if (e.key === 'Escape') { inpBusca.value = ''; aplicarBusca(); }
    });
    if (btnClear) btnClear.addEventListener('click', e => {
      e.preventDefault();
      inpBusca.value = '';
      aplicarBusca();
      inpBusca.focus();
    });
    document.addEventListener('keydown', _atalhoBuscaBip);
  }

  document.getElementById('btn-ultimo').addEventListener('click', () => {
    const tb = document.getElementById('tbody-bip');
    if (tb.firstElementChild) tb.firstElementChild.scrollIntoView();
    focarCampoBipagemDepois();
  });

  const btnExcluirSelecionados = document.getElementById('btn-excluir-bip-selecionados');
  if (btnExcluirSelecionados) btnExcluirSelecionados.addEventListener('click', excluirBipadosSelecionados);
  const chkAll = document.getElementById('chk-bip-all');
  if (chkAll) {
    chkAll.addEventListener('change', () => {
      document.querySelectorAll('.chk-bip-item').forEach(chk => {
        chk.checked = chkAll.checked;
        if (chk.checked) _bipSelecionados.add(chk.dataset.key);
        else _bipSelecionados.delete(chk.dataset.key);
      });
      _bipExclusaoLotePendente = false;
      updateBipSelecaoUI();
    });
  }

  preencherTabelaBip();
}

function _atalhoBuscaBip(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
    const inp = document.getElementById('inp-search-bip');
    if (inp) { e.preventDefault(); inp.focus(); inp.select(); }
  }
}

function preencherTabelaBip() {
  const tb = document.getElementById('tbody-bip');
  if (!tb) return;
  tb.innerHTML = '';
  limparSelecoesBipInvalidas();
  const mapa = agruparBipados();
  if (_eanRemocaoBipPendente && !mapa.has(_eanRemocaoBipPendente)) {
    _eanRemocaoBipPendente = null;
  }
  const busca = _normalizar(state.buscaBip);
  const lista = Array.from(mapa.entries()).filter(([ean, dados]) => {
    if (!busca) return true;
    const bag = _normalizar([ean, dados.codigo, dados.descricao].join(' '));
    return bag.includes(busca);
  }).sort((a, b) => (b[1].lastIndex || 0) - (a[1].lastIndex || 0));
  const cnt = document.getElementById('bip-contador');
  if (cnt) {
    const total = mapa.size;
    cnt.textContent = busca ? `${lista.length} de ${total} itens` : `${total} itens`;
  }
  if (!lista.length) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="5" class="search-empty">
      <span class="icon">${SVG_SEARCH_INLINE}</span>
      ${mapa.size === 0
        ? 'Nenhuma bipagem lançada.'
        : 'Nenhum bipado encontrado para <b>"' + escapeHtml(state.buscaBip) + '"</b>.'}
    </td>`;
    tb.appendChild(tr);
    updateBipSelecaoUI();
    return;
  }
  for (const [ean, dados] of lista) {
    const tr = document.createElement('tr');
    tr.dataset.eanBip = String(ean);
    const desc = dados.descricao || '*** PRODUTO NÃO ENCONTRADO NO BANCO ***';
    const cls  = dados.descricao ? 'desc' : 'desc naoencontrado';
    const tdSelect = document.createElement('td');
    tdSelect.className = 'col-select';
    const chk = document.createElement('input');
    chk.type = 'checkbox';
    chk.className = 'chk-bip-item';
    chk.dataset.key = String(ean);
    chk.checked = _bipSelecionados.has(String(ean));
    chk.addEventListener('change', () => {
      if (chk.checked) _bipSelecionados.add(String(ean));
      else _bipSelecionados.delete(String(ean));
      _bipExclusaoLotePendente = false;
      updateBipSelecaoUI();
    });
    tdSelect.appendChild(chk);
    const tdEan = document.createElement('td');
    tdEan.textContent = ean;
    const tdDesc = document.createElement('td');
    tdDesc.className = cls;
    tdDesc.textContent = desc;
    const tdQtd = document.createElement('td');
    const inpQtd = document.createElement('input');
    inpQtd.type = 'number';
    inpQtd.className = 'inp-qtd-bip';
    inpQtd.min = '1';
    inpQtd.step = '1';
    inpQtd.value = dados.qtd;
    inpQtd.title = 'Editar quantidade bipada';
    inpQtd.addEventListener('focus', () => inpQtd.select());
    inpQtd.addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        alterarQtdBipada(ean, inpQtd.value);
      }
      if (e.key === 'Escape') {
        inpQtd.value = dados.qtd;
        focarCampoBipagemDepois();
      }
    });
    inpQtd.addEventListener('change', () => alterarQtdBipada(ean, inpQtd.value));
    tdQtd.appendChild(inpQtd);
    const tdAcoes = document.createElement('td');

    if (_eanRemocaoBipPendente === ean) {
      const btnConfirmar = document.createElement('button');
      btnConfirmar.className = 'btn-remover';
      btnConfirmar.title = 'Confirmar remoção';
      btnConfirmar.innerHTML = SVG_CHECK_INLINE;
      btnConfirmar.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const removidos = state.bipados.filter(b => b.ean === ean);
        state.bipados = state.bipados.filter(b => b.ean !== ean);
        _bipSelecionados.delete(String(ean));
        _eanRemocaoBipPendente = null;
        window.api.saveBipados(state.bipados);
        setUndoAction('bipagens removidas', async () => {
          state.bipados.push(...removidos);
          await window.api.saveBipados(state.bipados);
        }, async () => {
          state.bipados = state.bipados.filter(b => b.ean !== ean);
          await window.api.saveBipados(state.bipados);
        });
        preencherTabelaBip();
        focarCampoBipagemDepois();
      });

      const btnCancelar = document.createElement('button');
      btnCancelar.className = 'btn-remover';
      btnCancelar.title = 'Cancelar remoção';
      btnCancelar.innerHTML = SVG_CLOSE_INLINE;
      btnCancelar.style.marginLeft = '6px';
      btnCancelar.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        _eanRemocaoBipPendente = null;
        preencherTabelaBip();
        focarCampoBipagemDepois();
      });

      tdAcoes.appendChild(btnConfirmar);
      tdAcoes.appendChild(btnCancelar);
    } else {
      const btnRemover = document.createElement('button');
      btnRemover.className = 'btn-remover';
      btnRemover.title = 'Remover';
      btnRemover.innerHTML = SVG_CLOSE_INLINE;
      btnRemover.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        _eanRemocaoBipPendente = ean;
        preencherTabelaBip();
        focarCampoBipagemDepois();
      });
      tdAcoes.appendChild(btnRemover);
    }

    tr.appendChild(tdSelect);
    tr.appendChild(tdEan);
    tr.appendChild(tdDesc);
    tr.appendChild(tdQtd);
    tr.appendChild(tdAcoes);
    tb.appendChild(tr);
  }
  updateBipSelecaoUI();
}

async function alterarQtdBipada(ean, valor) {
  const novaQtd = parseInt(valor, 10);
  const mapa = agruparBipados();
  const atual = mapa.get(ean);
  if (!atual) {
    preencherTabelaBip();
    return;
  }
  if (!Number.isFinite(novaQtd) || novaQtd < 1) {
    toast('Informe uma quantidade maior que zero.');
    preencherTabelaBip();
    focarCampoBipagemDepois();
    return;
  }
  if (novaQtd === atual.qtd) {
    focarCampoBipagemDepois();
    return;
  }

  const antes = state.bipados.slice();
  const base = state.bipados.find(b => b.ean === ean) || {
    ean,
    codigo: atual.codigo || '',
    descricao: atual.descricao || ''
  };
  state.bipados = state.bipados.filter(b => b.ean !== ean);
  state.bipados.push({
    ean,
    codigo: base.codigo || '',
    descricao: base.descricao || '',
    qtd: novaQtd
  });
  await window.api.saveBipados(state.bipados);
  const depois = state.bipados.slice();
  setUndoAction('quantidade bipada alterada', async () => {
    state.bipados = antes.slice();
    await window.api.saveBipados(state.bipados);
  }, async () => {
    state.bipados = depois.slice();
    await window.api.saveBipados(state.bipados);
  });
  toast(`Quantidade atualizada: ${ean}\n${atual.qtd} → ${novaQtd}`);
  preencherTabelaBip();
  focarCampoBipagemDepois();
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

// ---------- CONFERÊNCIA ----------
async function gerarConferencia() {
  if (!state.banco.length) {
    toast('Nenhum banco carregado. Vá em CONFIGURAÇÕES e selecione o arquivo TXT.');
    return;
  }
  const relatorioAnterior = state.relatorio.slice();
  const bipMap = new Map();
  for (const b of state.bipados) bipMap.set(b.ean, (bipMap.get(b.ean) || 0) + (b.qtd || 1));

  const rel = [];
  const eansBanco = new Set();
  const contagem = { ok: 0, falta: 0, sobra: 0, 'não bipado': 0 };
  for (let i = 0; i < state.banco.length; i++) {
    const p = state.banco[i];
    eansBanco.add(p.ean);
    const qDig = bipMap.get(p.ean) || 0;
    const qRms = p.qtd;
    const div = qDig - qRms;
    let status;
    if (div === 0 && qDig > 0) status = 'ok';
    else if (qDig === 0 && qRms > 0) status = 'não bipado';
    else if (div < 0) status = 'falta';
    else status = 'sobra';
    if (qDig > 0 || qRms > 0) {
      const item = {
        codigo: p.codigo, ean: p.ean, descricao: p.descricao,
        qtd_dig: qDig, qtd_rms: qRms, divergencia: div, status, obs: ''
      };
      definirCacheBusca(item, _normalizar([item.codigo, item.ean, item.descricao, item.obs, item.status].join(' ')));
      rel.push(item);
      contagem[status] = (contagem[status] || 0) + 1;
    }
    if (i > 0 && i % CHUNK_SIZE === 0) await pausaUI();
  }
  for (const [ean, q] of bipMap.entries()) {
    if (!eansBanco.has(ean)) {
      const b = state.bipados.find(x => x.ean === ean && x.descricao);
      const item = {
        codigo: '', ean,
        descricao: (b && b.descricao) || '*** FORA DO BANCO ***',
        qtd_dig: q, qtd_rms: 0, divergencia: q,
        status: 'sobra', obs: 'fora do banco'
      };
      definirCacheBusca(item, _normalizar([item.codigo, item.ean, item.descricao, item.obs, item.status].join(' ')));
      rel.push(item);
      contagem.sobra++;
    }
  }
  state.relatorio = rel;
  await window.api.saveRelatorio(rel);
  const relatorioGerado = rel.slice();
  setUndoAction('conferência gerada', async () => {
    state.relatorio = relatorioAnterior;
    await window.api.saveRelatorio(state.relatorio);
  }, async () => {
    state.relatorio = relatorioGerado.slice();
    await window.api.saveRelatorio(state.relatorio);
  });
  toast(`Conferência gerada!\n` +
        `Total: ${rel.length}\n` +
        `OK: ${contagem.ok}\n` +
        `FALTAS: ${contagem.falta}\n` +
        `SOBRAS: ${contagem.sobra}\n` +
        `Não bipados: ${contagem['não bipado']}`);
  goto('relatorio');
}

// ---------- RELATÓRIO ----------
function renderRelatorio() {
  const d = new Date();
  const dias = ['domingo','segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado'];
  const meses = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
  document.getElementById('data-atual').textContent =
    `${dias[d.getDay()]}, ${d.getDate()} de ${meses[d.getMonth()]} de ${d.getFullYear()}`;

  document.querySelectorAll('[data-filtro]').forEach(el => {
    el.addEventListener('click', () => {
      aplicarFiltroRelatorio(el.dataset.filtro);
    });
  });
  document.getElementById('btn-imprimir').addEventListener('click', imprimirRelatorio);
  document.getElementById('btn-salvar-rel').addEventListener('click', salvarRelatorio);

  // Barra de pesquisa
  const inpSearch = document.getElementById('inp-search-rel');
  const btnClear  = document.getElementById('btn-clear-search');
  if (inpSearch) {
    const wrap = inpSearch.parentElement;
    const aplicar = () => {
      state.buscaRel = inpSearch.value;
      wrap.classList.toggle('has-value', !!inpSearch.value);
      if (_timerBuscaRel) clearTimeout(_timerBuscaRel);
      _timerBuscaRel = setTimeout(preencherTabelaRel, 120);
    };
    inpSearch.value = state.buscaRel || '';
    wrap.classList.toggle('has-value', !!inpSearch.value);
    inpSearch.addEventListener('input', aplicar);
    inpSearch.addEventListener('keydown', e => {
      if (e.key === 'Escape') { inpSearch.value = ''; aplicar(); }
    });
    if (btnClear) btnClear.addEventListener('click', () => { inpSearch.value = ''; aplicar(); inpSearch.focus(); });
    document.addEventListener('keydown', _atalhoBuscaRel);
    setTimeout(() => inpSearch.focus(), 50);
  }

  renderResumoRelatorio();
  atualizarFiltroAtivo();
  preencherTabelaRel();
}

function _atalhoBuscaRel(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
    const inp = document.getElementById('inp-search-rel');
    if (inp) { e.preventDefault(); inp.focus(); inp.select(); }
  }
}

function atualizarFiltroAtivo() {
  document.querySelectorAll('[data-filtro]').forEach(el => {
    el.classList.toggle('active', el.dataset.filtro === state.filtroRel);
  });
  document.querySelectorAll('.summary-card[data-filtro]').forEach(el => {
    el.classList.toggle('active', el.dataset.filtro === state.filtroRel);
  });
}

function aplicarFiltroRelatorio(filtro) {
  state.filtroRel = filtro;
  atualizarFiltroAtivo();
  renderResumoRelatorio();
  preencherTabelaRel();
}

function estatisticasRelatorio() {
  const total = state.relatorio.length;
  let ok = 0, falta = 0, sobra = 0, nao = 0;
  for (const r of state.relatorio) {
    if (r.status === 'ok') ok++;
    else if (r.status === 'falta') falta++;
    else if (r.status === 'sobra') sobra++;
    else if (r.status === 'não bipado') nao++;
  }
  const acuracia = total ? Math.round((ok / total) * 100) : 0;
  return { total, ok, falta, sobra, nao, acuracia };
}

function renderResumoRelatorio() {
  const wrap = document.getElementById('rel-summary');
  if (!wrap) return;
  const s = estatisticasRelatorio();
  const cards = [
    { filtro: 'todos', label: 'Total', value: s.total, cls: 'summary-total' },
    { filtro: 'ok', label: 'OK', value: s.ok, cls: 'summary-ok' },
    { filtro: 'falta', label: 'Faltas', value: s.falta, cls: 'summary-falta' },
    { filtro: 'sobra', label: 'Sobras', value: s.sobra, cls: 'summary-sobra' },
    { filtro: 'não bipado', label: 'Não bipados', value: s.nao, cls: 'summary-nao' }
  ];
  wrap.innerHTML = cards.map(c => `
    <button class="summary-card ${c.cls} ${state.filtroRel === c.filtro ? 'active' : ''}" data-filtro="${c.filtro}">
      <span class="summary-value">${c.value.toLocaleString('pt-BR')}</span>
      <span class="summary-label">${c.label}</span>
    </button>
  `).join('') + `
    <div class="summary-card summary-acuracia">
      <span class="summary-value">${s.acuracia}%</span>
      <span class="summary-label">Acurácia</span>
    </div>
  `;
  wrap.querySelectorAll('.summary-card[data-filtro]').forEach(el => {
    el.addEventListener('click', () => aplicarFiltroRelatorio(el.dataset.filtro));
  });
}

function itensFiltrados() {
  const filtro = state.filtroRel;
  const busca = _normalizar(state.buscaRel);
  return state.relatorio.filter(r => {
    if (filtro !== 'todos' && r.status !== filtro) return false;
    if (!busca) return true;
    return buscaRelatorio(r).includes(busca);
  });
}

function preencherTabelaRel() {
  const tb = document.getElementById('tbody-rel');
  if (!tb) return;
  tb.innerHTML = '';
  const lista = itensFiltrados();
  const cnt = document.getElementById('rel-contador');
  if (cnt) {
    const total = state.relatorio.length;
    const partes = [];
    if (state.filtroRel !== 'todos') partes.push(state.filtroRel.toUpperCase());
    if (state.buscaRel && state.buscaRel.trim()) partes.push('busca: "' + state.buscaRel.trim() + '"');
    const tag = partes.length ? ' — ' + partes.join(' • ') : '';
    cnt.textContent = (state.filtroRel === 'todos' && !(state.buscaRel && state.buscaRel.trim()))
      ? `— ${total} itens`
      : `— ${lista.length} de ${total}${tag}`;
  }
  if (!lista.length) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="8" class="search-empty">
      <span class="icon">${SVG_SEARCH_INLINE}</span>
      Nenhum item encontrado${state.buscaRel ? ' para <b>"' + escapeHtml(state.buscaRel) + '"</b>' : ''}.
    </td>`;
    tb.appendChild(tr);
    return;
  }
  const clsMap = { 'ok': 'status-ok', 'falta': 'status-falta',
                   'sobra': 'status-sobra', 'não bipado': 'status-nao' };
  const badgeMap = { 'ok': 'badge-ok', 'falta': 'badge-falta',
                     'sobra': 'badge-sobra', 'não bipado': 'badge-nao' };
  const termo = state.buscaRel;
  const trunc = lista.length > MAX_RENDER_ROWS;
  const visiveis = trunc ? lista.slice(0, MAX_RENDER_ROWS) : lista;
  const frag = document.createDocumentFragment();
  for (const r of visiveis) {
    const tr = document.createElement('tr');
    tr.className = clsMap[r.status] || '';
    tr.innerHTML = `
      <td>${_highlight(r.codigo, termo)}</td>
      <td>${_highlight(r.ean, termo)}</td>
      <td class="desc">${_highlight(r.descricao, termo)}</td>
      <td>${r.qtd_dig}</td>
      <td>${r.qtd_rms}</td>
      <td>${r.divergencia}</td>
      <td><span class="badge ${badgeMap[r.status] || ''}">${r.status}</span></td>
      <td>${_highlight(r.obs, termo)}</td>`;
    frag.appendChild(tr);
  }
  if (trunc) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="8" class="search-empty" style="padding:14px;">
      Exibindo ${MAX_RENDER_ROWS.toLocaleString('pt-BR')} de ${lista.length.toLocaleString('pt-BR')} resultados. Refine a pesquisa ou use os filtros para ver menos itens.
    </td>`;
    frag.appendChild(tr);
  }
  tb.appendChild(frag);
}

function montarHtmlRelatorio(lista) {
  const filtro = state.filtroRel;
  const tituloFiltro = {
    'sobra': 'ITENS EM SOBRA',
    'falta': 'ITENS EM FALTA',
    'ok':    'ITENS OK',
    'não bipado': 'ITENS NÃO BIPADOS',
    'todos': 'RELATÓRIO COMPLETO'
  }[filtro] || 'RELATÓRIO';

  const corMap = { 'sobra': '#E38B00', 'falta': '#E30613',
                   'ok': '#2E9E3D', 'não bipado': '#666', 'todos': '#0B2A64' };
  const corTitulo = corMap[filtro];

  const d = new Date();
  const dataFmt = d.toLocaleDateString('pt-BR') + ' ' + d.toLocaleTimeString('pt-BR');
  const stats = estatisticasRelatorio();

  const linhasPartes = [];
  for (const r of lista) {
    const corDescricao = corMap[r.status] || corMap.todos;
    const slugStatus = String(r.status || '').replace(/\s+/g, '-');
    linhasPartes.push(`
    <tr>
      <td>${escapeHtml(r.codigo)}</td>
      <td>${escapeHtml(r.ean)}</td>
      <td class="d-${escapeHtml(slugStatus)}" style="text-align:left;color:${corDescricao};font-weight:700">${escapeHtml(r.descricao)}</td>
      <td>${r.qtd_dig}</td>
      <td>${r.qtd_rms}</td>
      <td>${r.divergencia}</td>
      <td class="s-${r.status.replace(' ','-')}">${r.status}</td>
      <td>${escapeHtml(r.obs)}</td>
    </tr>`);
  }
  const linhas = linhasPartes.join('');

  const html = `<!DOCTYPE html><html><head><meta charset="utf-8">
<title>${tituloFiltro} - Auditoria Magazan</title>
<style>
  @page { size: A4 landscape; margin: 12mm; }
  body { font-family: "Segoe UI", Arial, sans-serif; color:#111; margin:0; }
  header { border-bottom:3px solid ${corTitulo}; padding-bottom:8px; margin-bottom:10px;
           display:flex; justify-content:space-between; align-items:end; }
  .logo { font-family:"Arial Black",sans-serif; font-size:26px; letter-spacing:2px; }
  .logo .z { color:#E30613; }
  .logo .a { color:#0B2A64; }
  .info { text-align:right; font-size:11px; color:#555; }
  h1 { font-size:20px; color:${corTitulo}; margin:6px 0 12px; letter-spacing:1px; }
  .resumo {
    display:flex; gap:10px; margin-bottom:10px; font-size:11px;
    padding:6px 10px; background:#f4f6fb; border-radius:6px;
  }
  .resumo b { color:${corTitulo}; }
  table { width:100%; border-collapse:collapse; font-size:9.5px; table-layout:fixed; }
  thead { display: table-header-group; }
  tfoot { display: table-footer-group; }
  th { background:${corTitulo}; color:#fff; padding:4px 2px;
       font-size:9px; text-align:center; letter-spacing:.2px; text-transform:uppercase; }
  td { padding:2px 2px; border-bottom:1px solid #ddd; text-align:center; word-wrap:break-word; }
  tr:nth-child(even) { background:#f8f9fc; }
  .s-ok      { color:#2E9E3D; font-weight:700; }
  .s-falta   { color:#E30613; font-weight:700; }
  .s-sobra   { color:#E38B00; font-weight:700; }
  .s-não-bipado { color:#666; font-style:italic; }
  footer { margin-top:16px; font-size:9px; color:#888; text-align:center;
           border-top:1px solid #ddd; padding-top:6px; }
  @media print { header { break-inside:avoid; } tr { break-inside:avoid; page-break-inside:avoid; } }
</style></head><body>
<header>
  <div class="logo"><span class="a">MAGA</span><span class="z">Z</span><span class="a">AN</span>
    <div style="font-size:10px; letter-spacing:3px; color:#0B2A64;">${escapeHtml(state.config.loja || '')}</div>
  </div>
  <div class="info">
    <div><b>${dataFmt}</b></div>
    <div>${lista.length} itens</div>
  </div>
</header>
<h1>${tituloFiltro}</h1>
<div class="resumo">
  <span>Total no relatório: <b>${stats.total}</b></span>
  <span>| OK: <b>${stats.ok}</b></span>
  <span>| Faltas: <b>${stats.falta}</b></span>
  <span>| Sobras: <b>${stats.sobra}</b></span>
  <span>| Não bipados: <b>${stats.nao}</b></span>
</div>
<table>
  <thead><tr>
    <th>Código</th><th>EAN</th><th style="width:35%">Descrição</th>
    <th>Qtd. Digt</th><th>Qtd. RMS</th><th>Diverg.</th>
    <th>Status</th><th>OBS</th>
  </tr></thead>
  <tbody>${linhas}</tbody>
</table>
<footer>Auditoria Magazan — impresso em ${dataFmt}</footer>
</body></html>`;

  return html;
}

// Impressão filtrada — abre janela dedicada só com os itens do filtro atual
function imprimirRelatorio() {
  const lista = itensFiltrados();
  if (!lista.length) { toast('Nenhum item para imprimir com o filtro atual.'); return; }
  if (lista.length > MAX_PDF_ROWS) {
    toast(`Relatório com ${lista.length.toLocaleString('pt-BR')} itens excede o limite atual de ${MAX_PDF_ROWS.toLocaleString('pt-BR')} itens para impressão/PDF.`);
    return;
  }
  window.api.printHtml(montarHtmlRelatorio(lista));
}

async function salvarRelatorio() {
  const lista = itensFiltrados();
  if (!lista.length) { toast('Nenhum item para salvar com o filtro atual.'); return; }
  const ts = new Date().toISOString().replace(/[:T]/g,'-').substring(0,16);
  const suf = state.filtroRel === 'todos' ? 'completo' : state.filtroRel.replace(' ','_');
  const sugestao = `auditoria_${suf}_${ts}.pdf`;
  const caminho = await window.api.saveTxt(sugestao);
  if (!caminho) return;
  if (caminho.toLowerCase().endsWith('.pdf')) {
    if (lista.length > MAX_PDF_ROWS) {
      toast(`PDF com ${lista.length.toLocaleString('pt-BR')} itens excede o limite atual de ${MAX_PDF_ROWS.toLocaleString('pt-BR')} itens.`);
      return;
    }
    const okPdf = await window.api.savePdf(montarHtmlRelatorio(lista), caminho);
    toast(okPdf
      ? `PDF salvo (${lista.length} itens):\n${caminho}`
      : 'Erro ao salvar o PDF.');
    return;
  }
  const sep = caminho.toLowerCase().endsWith('.csv') ? ';' : '|';
  const linhas = [['Codigo','EAN','Descricao','QtdDig','QtdRMS','Divergencia','Status','OBS'].join(sep)];
  for (const r of lista) {
    linhas.push([r.codigo, r.ean, r.descricao, r.qtd_dig, r.qtd_rms, r.divergencia, r.status, r.obs].join(sep));
  }
  await window.api.writeFile(caminho, linhas.join('\n'));
  toast(`Relatório salvo (${lista.length} itens):\n${caminho}`);
}

// ---------- BANCO ----------
let _bancoBusca = '';
let _bancoDirty = false;
let _bancoRemocaoPendente = null;
let _bancoSelecionados = new Set();
let _bancoExclusaoLotePendente = false;

function bancoKey(p) {
  return String((p && p.ean) || '');
}

function limparSelecoesBancoInvalidas() {
  if (!_bancoSelecionados.size) return;
  const existentes = new Set(state.banco.map(p => bancoKey(p)));
  for (const key of Array.from(_bancoSelecionados)) {
    if (!existentes.has(key)) _bancoSelecionados.delete(key);
  }
}

function resetExclusaoLoteBanco() {
  _bancoExclusaoLotePendente = false;
  updateBancoSelecaoUI();
}

function updateBancoSelecaoUI() {
  const qtd = _bancoSelecionados.size;
  const btn = document.getElementById('btn-excluir-selecionados');
  if (btn) {
    btn.disabled = qtd === 0;
    btn.textContent = _bancoExclusaoLotePendente
      ? `CONFIRMAR APAGAR (${qtd})`
      : `APAGAR SELECIONADOS${qtd ? ' (' + qtd + ')' : ''}`;
    btn.innerHTML = (_bancoExclusaoLotePendente ? SVG_CHECK_INLINE : SVG_TRASH_INLINE) + ' ' + btn.textContent;
  }
  const chkAll = document.getElementById('chk-banco-all');
  if (chkAll) {
    const checks = Array.from(document.querySelectorAll('.chk-banco-item'));
    const marcados = checks.filter(c => c.checked).length;
    chkAll.checked = checks.length > 0 && marcados === checks.length;
    chkAll.indeterminate = marcados > 0 && marcados < checks.length;
  }
}

function _atalhoBuscaBanco(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
    const inp = document.getElementById('inp-search-banco');
    if (inp) { e.preventDefault(); inp.focus(); inp.select(); }
  }
}

function focarBuscaBancoDepois() {
  setTimeout(() => {
    const inp = document.getElementById('inp-search-banco');
    if (inp) inp.focus();
  }, 0);
}

function renderBanco() {
  atualizarBancoInfo();

  const inpSearch = document.getElementById('inp-search-banco');
  if (inpSearch) {
    inpSearch.value = _bancoBusca;
    inpSearch.addEventListener('input', () => {
      _bancoBusca = inpSearch.value;
      if (_timerBuscaBanco) clearTimeout(_timerBuscaBanco);
      _timerBuscaBanco = setTimeout(preencherTabelaBanco, 120);
    });
    inpSearch.addEventListener('keydown', e => {
      if (e.key === 'Escape') { inpSearch.value = ''; _bancoBusca = ''; preencherTabelaBanco(); }
    });
    document.addEventListener('keydown', _atalhoBuscaBanco);
  }

  document.getElementById('btn-add-produto').addEventListener('click', () => abrirModalProduto(null));
  document.getElementById('btn-salvar-banco').addEventListener('click', salvarBancoNoArquivo);
  document.getElementById('btn-excluir-selecionados').addEventListener('click', excluirProdutosSelecionados);
  const chkAll = document.getElementById('chk-banco-all');
  if (chkAll) {
    chkAll.addEventListener('change', () => {
      document.querySelectorAll('.chk-banco-item').forEach(chk => {
        chk.checked = chkAll.checked;
        if (chk.checked) _bancoSelecionados.add(chk.dataset.key);
        else _bancoSelecionados.delete(chk.dataset.key);
      });
      _bancoExclusaoLotePendente = false;
      updateBancoSelecaoUI();
    });
  }

  preencherTabelaBanco();
}

function atualizarBancoInfo() {
  const info = document.getElementById('banco-info');
  if (!info) return;
  const alterado = _bancoDirty ? ' • ⚠ ALTERAÇÕES NÃO SALVAS' : '';
  info.textContent =
    `Banco: ${state.config.banco_txt || '(nenhum arquivo)'}  •  ${state.banco.length} produtos${alterado}`;
}

function preencherTabelaBanco() {
  const tb = document.getElementById('tbody-banco');
  if (!tb) return;
  tb.innerHTML = '';
  limparSelecoesBancoInvalidas();
  if (_bancoRemocaoPendente && !state.banco.includes(_bancoRemocaoPendente)) {
    _bancoRemocaoPendente = null;
  }
  const busca = _normalizar(_bancoBusca);
  const lista = !busca ? state.banco : state.banco.filter(p => {
    return buscaProduto(p).includes(busca);
  });

  if (!lista.length) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="6" class="search-empty">
      <span class="icon">${SVG_BOX_INLINE}</span>
      ${state.banco.length === 0
        ? 'Nenhum produto no banco. Clique em "ADICIONAR PRODUTO" para começar.'
        : 'Nenhum produto encontrado para <b>"' + escapeHtml(_bancoBusca) + '"</b>.'}
    </td>`;
    tb.appendChild(tr);
    atualizarBancoInfo();
    return;
  }

  const MAX = MAX_RENDER_ROWS;
  const trunc = lista.length > MAX;
  const termo = _bancoBusca;
  const frag = document.createDocumentFragment();
  for (const p of (trunc ? lista.slice(0, MAX) : lista)) {
    const key = bancoKey(p);
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td class="col-select"><input type="checkbox" class="chk-banco-item" data-key="${escapeHtml(key)}" ${_bancoSelecionados.has(key) ? 'checked' : ''}></td>
      <td>${_highlight(p.ean, termo)}</td>
      <td>${_highlight(p.codigo, termo)}</td>
      <td class="desc">${_highlight(p.descricao, termo)}</td>
      <td>${p.qtd}</td>
      <td class="acoes-banco"></td>`;
    const chk = tr.querySelector('.chk-banco-item');
    chk.addEventListener('change', () => {
      if (chk.checked) _bancoSelecionados.add(key);
      else _bancoSelecionados.delete(key);
      _bancoExclusaoLotePendente = false;
      updateBancoSelecaoUI();
    });
    const acoes = tr.querySelector('.acoes-banco');

    if (_bancoRemocaoPendente === p) {
      const btnConfirmar = document.createElement('button');
      btnConfirmar.className = 'btn-mini btn-mini-confirm';
      btnConfirmar.title = 'Confirmar exclusão';
      btnConfirmar.innerHTML = SVG_CHECK_INLINE;
      btnConfirmar.addEventListener('click', e => {
        e.preventDefault();
        e.stopPropagation();
        const idx = state.banco.indexOf(p);
        if (idx >= 0) state.banco.splice(idx, 1);
        _bancoSelecionados.delete(bancoKey(p));
        _bancoRemocaoPendente = null;
        _bancoDirty = true;
        rebuildBancoIndex();
        setUndoAction('produto excluído', async () => {
          const pos = Math.min(idx >= 0 ? idx : state.banco.length, state.banco.length);
          state.banco.splice(pos, 0, p);
          _bancoDirty = true;
          rebuildBancoIndex();
        }, async () => {
          const cur = state.banco.indexOf(p);
          if (cur >= 0) state.banco.splice(cur, 1);
          _bancoDirty = true;
          rebuildBancoIndex();
        });
        preencherTabelaBanco();
        focarBuscaBancoDepois();
      });

      const btnCancelar = document.createElement('button');
      btnCancelar.className = 'btn-mini btn-mini-del';
      btnCancelar.title = 'Cancelar exclusão';
      btnCancelar.innerHTML = SVG_CLOSE_INLINE;
      btnCancelar.addEventListener('click', e => {
        e.preventDefault();
        e.stopPropagation();
        _bancoRemocaoPendente = null;
        preencherTabelaBanco();
        focarBuscaBancoDepois();
      });

      acoes.appendChild(btnConfirmar);
      acoes.appendChild(btnCancelar);
    } else {
      const btnEditar = document.createElement('button');
      btnEditar.className = 'btn-mini btn-mini-edit';
      btnEditar.title = 'Editar';
      btnEditar.innerHTML = SVG_EDIT_INLINE;
      btnEditar.addEventListener('click', () => abrirModalProduto(p));

      const btnExcluir = document.createElement('button');
      btnExcluir.className = 'btn-mini btn-mini-del';
      btnExcluir.title = 'Excluir';
      btnExcluir.innerHTML = SVG_TRASH_INLINE;
      btnExcluir.addEventListener('click', e => {
        e.preventDefault();
        e.stopPropagation();
        excluirProduto(p);
      });

      acoes.appendChild(btnEditar);
      acoes.appendChild(btnExcluir);
    }
    frag.appendChild(tr);
  }
  if (trunc) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="6" class="search-empty" style="padding:14px;">
      Exibindo ${MAX.toLocaleString('pt-BR')} de ${lista.length.toLocaleString('pt-BR')} resultados. Refine a pesquisa para ver mais.
    </td>`;
    frag.appendChild(tr);
  }
  tb.appendChild(frag);
  atualizarBancoInfo();
  updateBancoSelecaoUI();
}

function abrirModalProduto(prod) {
  const tpl = document.getElementById('tpl-modal-produto');
  const node = tpl.content.cloneNode(true);
  document.body.appendChild(node);
  const overlay = document.getElementById('modal-produto');

  const editando = !!prod;
  document.getElementById('modal-titulo').textContent = editando ? 'Editar produto' : 'Adicionar produto';
  document.getElementById('modal-ean').value       = editando ? prod.ean : '';
  document.getElementById('modal-codigo').value    = editando ? prod.codigo : '';
  document.getElementById('modal-descricao').value = editando ? prod.descricao : '';
  document.getElementById('modal-qtd').value       = editando ? prod.qtd : 0;
  document.getElementById('modal-hint').textContent = '';

  setTimeout(() => document.getElementById('modal-ean').focus(), 60);

  const fechar = () => { if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay); };

  document.getElementById('modal-close').addEventListener('click', fechar);
  document.getElementById('modal-cancelar').addEventListener('click', fechar);
  overlay.addEventListener('click', e => { if (e.target === overlay) fechar(); });

  document.getElementById('modal-salvar').addEventListener('click', () => {
    const anterior = editando ? { ean: prod.ean, codigo: prod.codigo, descricao: prod.descricao, qtd: prod.qtd } : null;
    const ean = document.getElementById('modal-ean').value.trim();
    const codigo = document.getElementById('modal-codigo').value.trim();
    const descricao = document.getElementById('modal-descricao').value.trim();
    const qtd = parseInt(document.getElementById('modal-qtd').value) || 0;
    const hint = document.getElementById('modal-hint');

    if (!ean) { hint.textContent = 'EAN é obrigatório.'; hint.className = 'modal-hint err'; return; }
    if (!descricao) { hint.textContent = 'Descrição é obrigatória.'; hint.className = 'modal-hint err'; return; }

    // Se está adicionando, verifica duplicidade de EAN
    if (!editando && bancoIndex.ean.has(ean)) {
      hint.textContent = 'Já existe produto com este EAN.'; hint.className = 'modal-hint err'; return;
    }
    // Se está editando e mudou o EAN, verifica duplicidade
    if (editando && ean !== prod.ean && bancoIndex.ean.has(ean)) {
      hint.textContent = 'Já existe outro produto com este EAN.'; hint.className = 'modal-hint err'; return;
    }

    if (editando) {
      const estavaSelecionado = _bancoSelecionados.has(anterior.ean);
      prod.ean = ean;
      prod.codigo = codigo;
      prod.descricao = descricao;
      prod.qtd = qtd;
      if (estavaSelecionado) {
        _bancoSelecionados.delete(anterior.ean);
        _bancoSelecionados.add(ean);
      }
      rebuildBancoIndex();
      const novoSnapshot = { ean, codigo, descricao, qtd };
      setUndoAction('produto editado', async () => {
        const selecionadoAgora = _bancoSelecionados.has(prod.ean);
        prod.ean = anterior.ean;
        prod.codigo = anterior.codigo;
        prod.descricao = anterior.descricao;
        prod.qtd = anterior.qtd;
        if (selecionadoAgora) {
          _bancoSelecionados.delete(ean);
          _bancoSelecionados.add(anterior.ean);
        }
        _bancoDirty = true;
        rebuildBancoIndex();
      }, async () => {
        const selecionadoAgora = _bancoSelecionados.has(prod.ean);
        prod.ean = novoSnapshot.ean;
        prod.codigo = novoSnapshot.codigo;
        prod.descricao = novoSnapshot.descricao;
        prod.qtd = novoSnapshot.qtd;
        if (selecionadoAgora) {
          _bancoSelecionados.delete(anterior.ean);
          _bancoSelecionados.add(novoSnapshot.ean);
        }
        _bancoDirty = true;
        rebuildBancoIndex();
      });
    } else {
      const novo = { ean, codigo, descricao, qtd };
      state.banco.push(novo);
      rebuildBancoIndex();
      setUndoAction('produto adicionado', async () => {
        const idx = state.banco.indexOf(novo);
        if (idx >= 0) state.banco.splice(idx, 1);
        _bancoDirty = true;
        rebuildBancoIndex();
      }, async () => {
        if (state.banco.indexOf(novo) < 0) state.banco.push(novo);
        _bancoDirty = true;
        rebuildBancoIndex();
      });
    }
    _bancoDirty = true;
    fechar();
    preencherTabelaBanco();
  });
}

function excluirProduto(prod) {
  _bancoRemocaoPendente = prod;
  preencherTabelaBanco();
  focarBuscaBancoDepois();
}

function excluirProdutosSelecionados() {
  const selecionados = new Set(_bancoSelecionados);
  if (!selecionados.size) {
    toast('Nenhum produto selecionado.');
    return;
  }
  if (!_bancoExclusaoLotePendente) {
    _bancoExclusaoLotePendente = true;
    updateBancoSelecaoUI();
    toast(`Clique novamente em APAGAR SELECIONADOS para confirmar.\n${selecionados.size} produto(s) serão removidos do banco.`);
    return;
  }

  const removidos = [];
  const restantes = [];
  for (let i = 0; i < state.banco.length; i++) {
    const p = state.banco[i];
    if (selecionados.has(bancoKey(p))) removidos.push({ produto: p, index: i });
    else restantes.push(p);
  }
  if (!removidos.length) {
    _bancoSelecionados.clear();
    resetExclusaoLoteBanco();
    preencherTabelaBanco();
    toast('Nenhum produto selecionado encontrado no banco.');
    return;
  }

  state.banco = restantes;
  _bancoSelecionados.clear();
  _bancoExclusaoLotePendente = false;
  _bancoRemocaoPendente = null;
  _bancoDirty = true;
  rebuildBancoIndex();
  setUndoAction('produtos excluídos em lote', async () => {
    removidos
      .slice()
      .sort((a, b) => a.index - b.index)
      .forEach(item => {
        const pos = Math.min(item.index, state.banco.length);
        state.banco.splice(pos, 0, item.produto);
      });
    _bancoDirty = true;
    rebuildBancoIndex();
  }, async () => {
    const alvos = new Set(removidos.map(item => item.produto));
    state.banco = state.banco.filter(p => !alvos.has(p));
    _bancoDirty = true;
    rebuildBancoIndex();
  });
  preencherTabelaBanco();
  focarBuscaBancoDepois();
  toast(`${removidos.length} produto(s) removido(s). Clique em SALVAR ALTERAÇÕES para gravar no arquivo.`);
}

function _sugestaoNomeBancoSalvar() {
  const origem = String(state.config.banco_txt || '').replace(/\\/g, '/');
  const nomeArq = origem.split('/').pop() || 'banco_produtos.txt';
  const ponto = nomeArq.lastIndexOf('.');
  const base = ponto > 0 ? nomeArq.slice(0, ponto) : nomeArq;
  const ext  = ponto > 0 ? nomeArq.slice(ponto)   : '.txt';
  const d = new Date();
  const pad = n => String(n).padStart(2, '0');
  const stamp = `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}`;
  return `${base}_editado_${stamp}${ext}`;
}

async function salvarBancoNoArquivo() {
  if (!_bancoDirty) { toast('Nenhuma alteração para salvar.'); return; }
  // Sempre abrir "Salvar como" para não sobrescrever o TXT original.
  const sugestao = _sugestaoNomeBancoSalvar();
  const caminho = await window.api.saveTxt(sugestao);
  if (!caminho) return;
  const linhas = state.banco.map(p =>
    [p.ean, p.codigo, p.descricao, p.qtd].join('|')
  );
  const ok = await window.api.writeFile(caminho, linhas.join('\n'));
  if (ok) {
    _bancoDirty = false;
    atualizarBancoInfo();
    toast(`Banco salvo em novo arquivo!\n${state.banco.length} produtos gravados em:\n${caminho}\n\n(O arquivo original em CONFIGURAÇÕES não foi alterado.)`);
  } else {
    toast('Erro ao gravar o arquivo do banco.');
  }
}

// ---------- CONFIG ----------
function renderConfig() {
  document.getElementById('cfg-banco').value = state.config.banco_txt || '';
  document.getElementById('cfg-loja').value  = state.config.loja || '';

  document.getElementById('btn-selecionar-banco').addEventListener('click', async () => {
    const p = await window.api.openTxt();
    if (p) document.getElementById('cfg-banco').value = p;
  });
  document.getElementById('btn-salvar-cfg').addEventListener('click', async () => {
    state.config.banco_txt = document.getElementById('cfg-banco').value;
    state.config.loja      = document.getElementById('cfg-loja').value;
    await window.api.saveConfig(state.config);
    document.getElementById('loja-nome').textContent = state.config.loja;
    if (state.config.banco_txt) {
      const txt = await window.api.readFile(state.config.banco_txt);
      const status = document.getElementById('cfg-status');
      if (status) status.textContent = 'Carregando banco grande, aguarde...';
      state.banco = txt ? await parseBancoAsync(txt, (lidos) => {
        if (status) status.textContent = `Carregando banco... ${lidos.toLocaleString('pt-BR')} produtos lidos`;
      }) : [];
      rebuildBancoIndex();
    }
    document.getElementById('cfg-status').textContent =
      `Configurações salvas. ${state.banco.length} produtos carregados.`;
  });
}

// ---------- LIMPAR ----------
async function limpar() {
  if (!_limparPendente) {
    _limparPendente = true;
    const btn = document.getElementById('btn-limpar');
    if (btn) {
      btn.classList.add('confirmar-limpar');
      const lbl = btn.querySelector('.btn-lbl');
      if (lbl) {
        if (!lbl.dataset.original) lbl.dataset.original = lbl.innerHTML;
        lbl.innerHTML = 'CONFIRMAR<br>LIMPAR';
      }
    }
    toast('Clique novamente em LIMPAR para confirmar.\nBipagens e relatório serão apagados; o banco de produtos será mantido.');
    if (_limparTimer) clearTimeout(_limparTimer);
    _limparTimer = setTimeout(resetBotaoLimpar, 7000);
    return;
  }
  resetBotaoLimpar();
  const bipadosAntes = state.bipados.slice();
  const relatorioAntes = state.relatorio.slice();
  state.bipados = [];
  state.relatorio = [];
  await window.api.saveBipados([]);
  await window.api.saveRelatorio([]);
  setUndoAction('limpeza de bipagens e relatório', async () => {
    state.bipados = bipadosAntes.slice();
    state.relatorio = relatorioAntes.slice();
    await window.api.saveBipados(state.bipados);
    await window.api.saveRelatorio(state.relatorio);
  }, async () => {
    state.bipados = [];
    state.relatorio = [];
    await window.api.saveBipados([]);
    await window.api.saveRelatorio([]);
  });
  toast('Dados de bipagem e relatório apagados.');
  goto('home');
}

init();
