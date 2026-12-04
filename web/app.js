(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const el = {
    warning: $('warning'), error: $('error'),
    stepPick: $('step-pick'), stepWork: $('step-work'), stepDone: $('step-done'),
    tabs: Array.from(document.querySelectorAll('.tab')),
    optsCompress: $('opts-compress'), optsJpg: $('opts-jpg'),
    jpgQuality: $('jpg-quality'), jpgQualityOut: $('jpg-quality-out'),
    jpgQualityHint: $('jpg-quality-hint'),
    jpgDpi: $('jpg-dpi'), jpgDpiOut: $('jpg-dpi-out'), jpgDpiHint: $('jpg-dpi-hint'),
    drop: $('drop'), file: $('file'), picked: $('picked'),
    fileName: $('file-name'), fileSize: $('file-size'),
    clear: $('clear'), go: $('go'), cancel: $('cancel'),
    workLabel: $('work-label'), barFill: $('bar-fill'), workPct: $('work-pct'),
    doneTitle: $('done-title'), statBefore: $('stat-before'), statAfter: $('stat-after'),
    labelBefore: $('label-before'), labelAfter: $('label-after'),
    saving: $('saving'), download: $('download'), again: $('again'),
  };

  let mode = 'compress'; // 'compress' | 'jpg'
  let file = null;       // File selecionado
  let xhr = null;        // upload em andamento
  let result = null;     // { url, name, before, after }
  let maxBytes = Infinity;

  const fmt = (bytes) => {
    if (bytes < 1024) return bytes + ' B';
    const units = ['KB', 'MB', 'GB'];
    let v = bytes / 1024, i = 0;
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
    return v.toFixed(v >= 100 ? 0 : 1) + ' ' + units[i];
  };

  const show = (step) => {
    el.stepPick.hidden = step !== 'pick';
    el.stepWork.hidden = step !== 'work';
    el.stepDone.hidden = step !== 'done';
  };

  const showError = (msg) => {
    el.error.textContent = msg;
    el.error.hidden = !msg;
  };

  // -------------------------------------------------------------- health check
  fetch('/api/health')
    .then((r) => r.json())
    .then((h) => {
      if (h.max_mb) maxBytes = h.max_mb * 1024 * 1024;
      if (Array.isArray(h.jpg_quality)) {
        el.jpgQuality.min = h.jpg_quality[0];
        el.jpgQuality.max = h.jpg_quality[1];
      }
      if (Array.isArray(h.jpg_dpi)) {
        el.jpgDpi.min = h.jpg_dpi[0];
        el.jpgDpi.max = h.jpg_dpi[1];
      }
      if (!h.ghostscript) {
        el.warning.innerHTML =
          'Ghostscript não foi encontrado no servidor. Instale com ' +
          '<code>sudo apt-get install ghostscript</code> e reinicie o servidor.';
        el.warning.hidden = false;
      }
    })
    .catch(() => {});

  // ------------------------------------------------------------------- modos
  const setMode = (next) => {
    mode = next;
    el.tabs.forEach((tab) => {
      const on = tab.dataset.mode === next;
      tab.classList.toggle('is-active', on);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    el.optsCompress.hidden = next !== 'compress';
    el.optsJpg.hidden = next !== 'jpg';
    el.go.textContent = next === 'compress' ? 'Comprimir PDF' : 'Converter em JPG';
    showError('');
  };

  el.tabs.forEach((tab) =>
    tab.addEventListener('click', () => setMode(tab.dataset.mode)));

  // ------------------------------------------------------- sliders de qualidade
  const QUALITY_HINTS = [
    [40, 'Bem compactado: aceitável para rascunho, com artefatos visíveis.'],
    [70, 'Arquivos pequenos, com alguma perda em imagens e texto fino.'],
    [90, 'Bom equilíbrio entre nitidez e tamanho. Recomendado.'],
    [100, 'Quase sem perdas — arquivos bem maiores.'],
  ];

  const syncQuality = () => {
    const q = Number(el.jpgQuality.value);
    el.jpgQualityOut.textContent = q;
    el.jpgQualityHint.textContent =
      (QUALITY_HINTS.find(([limit]) => q <= limit) || QUALITY_HINTS[3])[1];
  };

  const syncDpi = () => {
    const dpi = Number(el.jpgDpi.value);
    el.jpgDpiOut.textContent = dpi + ' dpi';
    // Referência prática: uma página A4 (8,27 × 11,69 pol) nessa resolução.
    const w = Math.round(8.27 * dpi), h = Math.round(11.69 * dpi);
    el.jpgDpiHint.textContent =
      'Uma página A4 sai com cerca de ' + w + ' × ' + h + ' px.';
  };

  el.jpgQuality.addEventListener('input', syncQuality);
  el.jpgDpi.addEventListener('input', syncDpi);
  syncQuality();
  syncDpi();

  // ------------------------------------------------------------ seleção de arquivo
  const selectFile = (f) => {
    showError('');
    if (!f) return;
    const isPdf = f.type === 'application/pdf' || /\.pdf$/i.test(f.name);
    if (!isPdf) return showError('Selecione um arquivo PDF.');
    if (f.size > maxBytes) {
      return showError('Arquivo maior que o limite de ' + fmt(maxBytes) + '.');
    }
    file = f;
    el.fileName.textContent = f.name;
    el.fileSize.textContent = fmt(f.size);
    el.drop.hidden = true;
    el.picked.hidden = false;
  };

  const resetPick = () => {
    file = null;
    el.file.value = '';
    el.picked.hidden = true;
    el.drop.hidden = false;
    showError('');
    if (result) { URL.revokeObjectURL(result.url); result = null; }
    show('pick');
  };

  el.drop.addEventListener('click', () => el.file.click());
  el.drop.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); el.file.click(); }
  });
  el.file.addEventListener('change', () => selectFile(el.file.files[0]));
  el.clear.addEventListener('click', resetPick);
  el.again.addEventListener('click', resetPick);

  ['dragenter', 'dragover'].forEach((ev) =>
    el.drop.addEventListener(ev, (e) => {
      e.preventDefault();
      el.drop.classList.add('over');
    }));
  ['dragleave', 'drop'].forEach((ev) =>
    el.drop.addEventListener(ev, (e) => {
      e.preventDefault();
      el.drop.classList.remove('over');
    }));
  el.drop.addEventListener('drop', (e) => selectFile(e.dataTransfer.files[0]));
  // Evita que o navegador abra o PDF se soltarem fora da zona.
  window.addEventListener('dragover', (e) => e.preventDefault());
  window.addEventListener('drop', (e) => e.preventDefault());

  // ------------------------------------------------------------------ progresso
  const setProgress = (pct) => {
    el.barFill.classList.remove('indeterminate');
    el.barFill.style.width = pct + '%';
    el.workPct.textContent = pct + '%';
  };

  const setIndeterminate = () => {
    el.barFill.style.width = '';
    el.barFill.classList.add('indeterminate');
    el.workPct.textContent = 'Isso pode levar alguns minutos em arquivos grandes.';
  };

  // ------------------------------------------------------------------ resultado
  const stem = () => file.name.replace(/\.pdf$/i, '');

  const showCompressResult = (request, blob) => {
    const before = Number(request.getResponseHeader('X-Original-Size')) || file.size;
    const after = Number(request.getResponseHeader('X-Compressed-Size')) || blob.size;
    const kept = request.getResponseHeader('X-Result') === 'original';

    result = {
      url: URL.createObjectURL(blob),
      name: stem() + '-comprimido.pdf',
    };

    const pct = before > 0 ? Math.round((1 - blob.size / before) * 100) : 0;
    el.labelBefore.textContent = 'Antes';
    el.labelAfter.textContent = 'Depois';
    el.statBefore.textContent = fmt(before);
    el.statAfter.textContent = fmt(blob.size);
    el.statAfter.classList.toggle('good', !kept);
    el.download.textContent = 'Baixar PDF comprimido';

    if (kept) {
      el.doneTitle.textContent = 'Sem ganho de tamanho';
      el.saving.textContent =
        'A compressão gerou um arquivo maior (' + fmt(after) + '), ' +
        'então o PDF original foi mantido. Tente um nível mais agressivo.';
    } else {
      el.doneTitle.textContent = 'Pronto! Arquivo comprimido.';
      el.saving.textContent =
        'Redução de ' + pct + '% — ' + fmt(before - blob.size) + ' economizados.';
    }
  };

  const showJpgResult = (request, blob) => {
    const before = Number(request.getResponseHeader('X-Original-Size')) || file.size;
    const pages = Number(request.getResponseHeader('X-Page-Count')) || 1;
    const isZip = request.getResponseHeader('X-Output-Type') === 'zip';

    result = {
      url: URL.createObjectURL(blob),
      name: isZip ? stem() + '-jpg.zip' : stem() + '.jpg',
    };

    el.labelBefore.textContent = 'PDF';
    el.labelAfter.textContent = isZip ? 'ZIP' : 'JPG';
    el.statBefore.textContent = fmt(before);
    el.statAfter.textContent = fmt(blob.size);
    el.statAfter.classList.remove('good');

    el.doneTitle.textContent = pages === 1
      ? 'Pronto! 1 página convertida.'
      : 'Pronto! ' + pages + ' páginas convertidas.';
    el.saving.textContent = isZip
      ? 'As ' + pages + ' imagens vêm num ZIP, numeradas na ordem das páginas.'
      : 'O PDF tinha uma única página, então o download é a imagem direta.';
    el.download.textContent = isZip
      ? 'Baixar ZIP com ' + pages + ' imagens'
      : 'Baixar imagem JPG';
  };

  // ---------------------------------------------------------------- envio
  el.go.addEventListener('click', () => {
    if (!file) return;
    showError('');

    let url, label;
    if (mode === 'compress') {
      const quality = document.querySelector('input[name=quality]:checked').value;
      url = '/api/compress?quality=' + encodeURIComponent(quality);
      label = 'Comprimindo com Ghostscript…';
    } else {
      url = '/api/to-jpg'
        + '?quality=' + encodeURIComponent(el.jpgQuality.value)
        + '&dpi=' + encodeURIComponent(el.jpgDpi.value)
        + '&name=' + encodeURIComponent(file.name);
      label = 'Convertendo as páginas em JPG…';
    }

    el.workLabel.textContent = 'Enviando arquivo…';
    setProgress(0);
    show('work');

    xhr = new XMLHttpRequest();
    xhr.open('POST', url);
    xhr.responseType = 'blob';
    xhr.setRequestHeader('Content-Type', 'application/pdf');

    xhr.upload.addEventListener('progress', (e) => {
      if (!e.lengthComputable) return;
      setProgress(Math.round((e.loaded / e.total) * 100));
      if (e.loaded === e.total) {
        el.workLabel.textContent = label;
        setIndeterminate();
      }
    });

    const request = xhr;
    const sentMode = mode;
    request.onload = async () => {
      xhr = null;
      const blob = request.response;
      if (request.status !== 200) {
        let msg = 'Falha ao processar (HTTP ' + request.status + ').';
        try {
          const data = JSON.parse(await blob.text());
          if (data.error) msg = data.error;
        } catch (_) { /* resposta não-JSON */ }
        show('pick');
        return showError(msg);
      }

      if (result) URL.revokeObjectURL(result.url);
      if (sentMode === 'compress') showCompressResult(request, blob);
      else showJpgResult(request, blob);
      show('done');
    };

    request.onerror = () => {
      xhr = null;
      show('pick');
      showError('Não foi possível falar com o servidor. Ele ainda está rodando?');
    };
    request.onabort = () => { xhr = null; show('pick'); };

    request.send(file);
  });

  el.cancel.addEventListener('click', () => {
    if (xhr) xhr.abort();
    else show('pick');
  });

  // -------------------------------------------------------------------- download
  el.download.addEventListener('click', () => {
    if (!result) return;
    const a = document.createElement('a');
    a.href = result.url;
    a.download = result.name;
    document.body.appendChild(a);
    a.click();
    a.remove();
  });

  setMode('compress');
})();
