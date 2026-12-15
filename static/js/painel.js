/* ============================================================================
   Painel — abas, filtros, consultas, recorte, registro e gráficos.
   Fala com a API; não calcula nada sobre geometria.
   ========================================================================== */

const Painel = (() => {

  let dominios = {};
  let consultas = [];
  let consultaAtiva = null;
  let posicaoRegistro = null;
  let modoRegistroAtual = 'ponto';
  let geometriaArea = null;
  const graficos = {};

  const CORES = ['#5fc49e', '#e8743b', '#3d7ea6', '#b08a3e', '#c0453f',
                 '#7a9e3f', '#9b7fc4', '#4a9d7f', '#d98e5a', '#6b8fb3'];

  /* ---------------------------------------------------------------- util -- */
  const $ = (id) => document.getElementById(id);

  function numero(valor, casas = 2) {
    if (valor === null || valor === undefined || valor === '') return '—';
    const n = Number(valor);
    if (Number.isNaN(n)) return valor;
    return n.toLocaleString('pt-BR', {
      minimumFractionDigits: casas, maximumFractionDigits: casas
    });
  }

  function inteiro(valor) {
    if (valor === null || valor === undefined) return '—';
    return Number(valor).toLocaleString('pt-BR');
  }

  function ehNumerico(chave) {
    return /área|area|km2|focos|poligonos|risco|frp|mw|dias|precipita|ano|total/i.test(chave);
  }

  function tabela(linhas) {
    if (!linhas || !linhas.length) return '<p class="nota">Nenhum resultado.</p>';
    const chaves = Object.keys(linhas[0]).filter(k => k !== 'geocodigo' && k !== 'id');
    const cabeca = chaves.map(k =>
      `<th class="${ehNumerico(k) ? 'num' : ''}">${k.replace(/_/g, ' ')}</th>`).join('');
    const corpo = linhas.map(linha => '<tr>' + chaves.map(k => {
      const v = linha[k];
      const num = ehNumerico(k);
      const texto = (v === null || v === undefined) ? '—'
                  : (num && !Number.isNaN(Number(v)))
                    ? (k === 'ano' ? v : numero(v, String(v).includes('.') ? 2 : 0))
                    : v;
      return `<td class="${num ? 'num' : ''}">${texto}</td>`;
    }).join('') + '</tr>').join('');
    return `<table><thead><tr>${cabeca}</tr></thead><tbody>${corpo}</tbody></table>`;
  }

  function mensagem(alvo, texto, tipo = 'ok', detalhe = '') {
    $(alvo).innerHTML =
      `<div class="mensagem ${tipo}">
         <div class="cabeca">${texto}</div>
         ${detalhe ? `<div class="sql">${detalhe}</div>` : ''}
       </div>`;
  }

  /* ---------------------------------------------------------------- abas -- */
  function montaAbas() {
    document.querySelectorAll('.aba').forEach(botao => {
      botao.addEventListener('click', () => {
        document.querySelectorAll('.aba').forEach(b => b.classList.remove('ativa'));
        document.querySelectorAll('.secao').forEach(s => s.classList.remove('ativa'));
        botao.classList.add('ativa');
        $(`secao-${botao.dataset.aba}`).classList.add('ativa');
        if (botao.dataset.aba === 'graficos') carregaGraficos();
      });
    });
  }

  /* ------------------------------------------------------------- camadas -- */
  function montaListaCamadas(catalogo, iniciais, aoAlternar) {
    const alvo = $('lista-camadas');
    const ordem = ['limite_bioma', 'estado', 'municipio', 'unidade_conservacao',
                   'terra_indigena', 'hidrografia', 'desmatamento_anual', 'foco_calor'];
    alvo.innerHTML = ordem.filter(n => catalogo[n]).map(nome => {
      const cfg = catalogo[nome];
      const marcado = iniciais.includes(nome) ? 'checked' : '';
      const dicas = [];
      if (cfg.denso) dicas.push('Camada densa: a resposta é recortada pela janela do mapa');
      if (cfg.aviso) dicas.push(cfg.aviso);

      // O aviso de recorte fica à vista, não só no title: quem compara o mapa
      // com o Google Maps precisa saber antes de concluir que o dado está errado.
      const marca = cfg.aviso
        ? '<span class="marca-recorte" title="' + cfg.aviso + '">recorte</span>' : '';

      return `<label class="camada-item ${cfg.denso ? 'denso' : ''}" title="${dicas.join(' · ')}">
                <input type="checkbox" data-camada="${nome}" ${marcado}>
                <span class="amostra" data-amostra="${nome}"></span>
                <span class="rotulo">${cfg.rotulo}${marca}</span>
                <span class="contagem" data-contagem="${nome}"></span>
              </label>`;
    }).join('');

    alvo.querySelectorAll('input[data-camada]').forEach(caixa => {
      caixa.addEventListener('change', () => aoAlternar(caixa.dataset.camada, caixa.checked));
    });

    // Amostra de cor, lida do mesmo mapa de estilos que o Leaflet usa.
    const estilos = {
      limite_bioma: '#5fc49e', estado: '#8fa3b8', municipio: '#6b7f94',
      unidade_conservacao: '#7a9e3f', terra_indigena: '#b08a3e',
      hidrografia: '#3d7ea6', desmatamento_anual: '#c0453f', foco_calor: '#e8743b'
    };
    alvo.querySelectorAll('[data-amostra]').forEach(el => {
      el.style.background = estilos[el.dataset.amostra] || '#888';
    });
  }

  function atualizaContagem(nome, metadados) {
    const alvo = document.querySelector(`[data-contagem="${nome}"]`);
    if (!alvo) return;
    if (!metadados) { alvo.textContent = ''; return; }
    alvo.textContent = metadados.truncada
      ? `${inteiro(metadados.retornadas)} de ${inteiro(metadados.total_no_filtro)}`
      : inteiro(metadados.total_no_filtro);
    alvo.style.color = metadados.truncada ? '#e8743b' : '';

    const truncadas = [...document.querySelectorAll('[data-contagem]')]
      .filter(e => e.style.color).length;
    const aviso = $('aviso-camadas');
    aviso.classList.toggle('truncado', truncadas > 0);
    aviso.textContent = truncadas > 0
      ? 'As camadas em laranja estão truncadas: aproxime o mapa ou use os filtros para ver tudo.'
      : '';
  }

  function avisa(texto, erro = false) {
    const aviso = $('aviso-camadas');
    aviso.textContent = texto;
    aviso.classList.toggle('truncado', erro);
  }

  /* ------------------------------------------------------------- filtros -- */
  function filtrosAtivos() {
    return {
      ano:       $('f-ano').value,
      uf:        $('f-uf').value,
      municipio: $('f-municipio').value,
      data_de:   $('f-data-de').value,
      data_ate:  $('f-data-ate').value,
      satelite:  $('f-satelite').value,
      risco_min: $('f-risco').value
    };
  }

  async function carregaDominios() {
    dominios = await (await fetch('/api/stats/dominios')).json();

    $('f-ano').innerHTML = '<option value="">todos</option>' +
      dominios.anos.map(a => `<option value="${a}">${a}</option>`).join('');

    $('f-uf').innerHTML = '<option value="">todas</option>' +
      dominios.ufs.map(u => `<option value="${u.sigla}">${u.sigla} — ${u.nome}</option>`).join('');

    const opcoesMunicipio = dominios.municipios
      .map(m => `<option value="${m.geocodigo}">${m.nome} (${m.sigla_uf})</option>`).join('');
    $('f-municipio').innerHTML = '<option value="">todos</option>' + opcoesMunicipio;
    $('n-municipio-forcado').innerHTML =
      '<option value="">derivar do mapa</option>' + opcoesMunicipio;

    $('f-satelite').innerHTML = '<option value="">todos</option>' +
      dominios.satelites.map(s =>
        `<option value="${s.codigo}">${s.nome || s.codigo}</option>`).join('');

    if (dominios.periodo_focos) {
      $('f-data-de').min = dominios.periodo_focos.de;
      $('f-data-de').max = dominios.periodo_focos.ate;
      $('f-data-ate').min = dominios.periodo_focos.de;
      $('f-data-ate').max = dominios.periodo_focos.ate;
      $('n-data').value = dominios.periodo_focos.ate + 'T12:00';
    }

    const satelites = await (await fetch('/api/focos/satelites?programa=QUEIMADAS')).json();
    $('n-satelite').innerHTML = satelites
      .map(s => `<option value="${s.codigo}">${s.nome} (${s.programa})</option>`).join('');

    const domAreas = await (await fetch('/api/areas/dominios')).json();
    const opsProdes = (domAreas.satelites_prodes || [])
      .map(s => `<option value="${s.codigo}" ${s.codigo === 'Sentinel-2' ? 'selected' : ''}>${s.nome}</option>`)
      .join('');
    $('a-desm-satelite').innerHTML = '<option value="">não informado</option>' + opsProdes;
    $('a-hidro-satelite').innerHTML = '<option value="">não informado</option>' + opsProdes;

    $('dl-sensores').innerHTML = (domAreas.sensores || [])
      .map(v => `<option value="${v}">`).join('');
    $('dl-uc-categorias').innerHTML = (domAreas.uc_categorias || [])
      .map(v => `<option value="${v}">`).join('');
    $('dl-ti-fases').innerHTML = (domAreas.ti_fases || [])
      .map(v => `<option value="${v}">`).join('');
  }

  async function carregaResumo() {
    const r = await (await fetch('/api/stats/resumo')).json();
    const meus = Number(r.focos_usuario || 0) + Number(r.areas_usuario || 0);
    const blocoMeus = meus > 0
      ? `<div class="item"><span class="valor">+${inteiro(meus)}</span>
           <span class="rotulo">seus registros</span></div>`
      : '';
    $('resumo').innerHTML = `
      <div class="item"><span class="valor">${numero(r.area_suprimida_km2, 0)}</span>
        <span class="rotulo">km² suprimidos</span></div>
      <div class="item"><span class="valor">${inteiro(r.poligonos_supressao)}</span>
        <span class="rotulo">polígonos PRODES</span></div>
      <div class="item"><span class="valor">${inteiro(r.focos_inpe)}</span>
        <span class="rotulo">focos de calor</span></div>
      <div class="item"><span class="valor">${r.primeiro_ano}–${r.ultimo_ano}</span>
        <span class="rotulo">período</span></div>${blocoMeus}`;
  }

  /* ----------------------------------------------------------- consultas -- */
  async function montaConsultas() {
    consultas = await (await fetch('/api/consultas/')).json();
    $('lista-consultas').innerHTML = consultas.map(c => `
      <div class="consulta-item" data-consulta="${c.id}">
        <div class="ct">${c.id}. ${c.titulo}</div>
        <div class="cd">${c.descricao}</div>
        <div class="operadores">${c.operadores.map(o => `<span class="operador">${o}</span>`).join('')}</div>
      </div>`).join('');

    document.querySelectorAll('[data-consulta]').forEach(item => {
      item.addEventListener('click', () => executaConsulta(item.dataset.consulta));
    });
  }

  async function executaConsulta(identificador) {
    document.querySelectorAll('[data-consulta]').forEach(e =>
      e.classList.toggle('ativa', e.dataset.consulta === identificador));
    consultaAtiva = identificador;

    const direto = $('c-direto').checked ? '1' : '0';
    $('resultado-consulta').innerHTML = direto === '1'
      ? '<p class="nota">Executando a consulta espacial ao vivo. Isso pode levar alguns minutos.</p>'
      : '<p class="nota">Consultando o banco…</p>';

    try {
      const r = await fetch(`/api/consultas/${identificador}?direto=${direto}`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const dados = await r.json();

      $('resultado-consulta').innerHTML = `
        <div class="cartao">
          <div class="rotulo">${dados.fonte} · ${numero(dados.segundos, 3)} s</div>
        </div>
        ${tabela(dados.linhas)}`;

      if (dados.destaque) Mapa.mostraDestaque(dados.destaque);
      else Mapa.limpaDestaque();
    } catch (erro) {
      mensagem('resultado-consulta', 'Falha ao executar a consulta', 'erro', erro.message);
    }
  }

  /* ------------------------------------------------------------- recorte -- */
  function mostraResumoRecorte(dados) {
    const focos = dados.focos || {};
    $('resultado-recorte').innerHTML = `
      <div class="cartao">
        <div class="rotulo">${dados.tipo_recorte} · ${numero(dados.area_recorte_km2)} km²</div>
      </div>
      <div class="cartao">
        <span class="numero">${inteiro(focos.focos || 0)}</span>
        <span class="rotulo">focos de calor no recorte</span>
        ${focos.risco_fogo_medio ? `<div class="rotulo">risco médio ${numero(focos.risco_fogo_medio)} · FRP máx. ${numero(focos.frp_maximo_mw, 1)} MW</div>` : ''}
      </div>
      <div class="cartao">
        <span class="numero">${numero(dados.area_suprimida_total_km2, 2)}</span>
        <span class="rotulo">km² suprimidos dentro do recorte</span>
      </div>
      <h2>Supressão por ano</h2>
      ${tabela(dados.supressao_por_ano)}
      <h2>Municípios tocados</h2>
      ${tabela(dados.municipios)}
      ${dados.unidades_conservacao.length ? '<h2>Unidades de conservação</h2>' + tabela(dados.unidades_conservacao) : ''}
      ${dados.terras_indigenas.length ? '<h2>Terras indígenas</h2>' + tabela(dados.terras_indigenas) : ''}`;
  }

  async function aoDesenharPoligono(geometria) {
    $('resultado-recorte').innerHTML = '<p class="nota">Consultando o banco…</p>';
    try {
      const r = await fetch('/api/espacial/recorte', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ geometria })
      });
      const dados = await r.json();
      if (!r.ok) { mensagem('resultado-recorte', dados.erro || 'Falha no recorte', 'erro'); return; }
      mostraResumoRecorte(dados);

      const focos = await (await fetch('/api/espacial/focos-no-recorte', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ geometria })
      })).json();
      Mapa.mostraDestaque(focos, '#e8743b');
    } catch (erro) {
      mensagem('resultado-recorte', 'Falha ao consultar o recorte', 'erro', erro.message);
    }
  }

  async function consultaRaio(lat, lon) {
    const metros = Number($('r-raio').value) || 25000;
    Mapa.desenhaCirculo(lon, lat, metros);
    $('resultado-recorte').innerHTML = '<p class="nota">Consultando o banco…</p>';
    try {
      const r = await fetch('/api/espacial/raio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lon, lat, raio_m: metros })
      });
      const dados = await r.json();
      if (!r.ok) { mensagem('resultado-recorte', dados.erro || 'Falha', 'erro'); return; }
      mostraResumoRecorte(dados);
    } catch (erro) {
      mensagem('resultado-recorte', 'Falha ao consultar o raio', 'erro', erro.message);
    } finally {
      Mapa.modoCliqueMapa(false);
      $('btn-raio').classList.remove('ativo');
    }
  }

  function montaRecorte() {
    $('btn-desenhar').addEventListener('click', () => {
      Mapa.modoCliqueMapa(false);
      $('btn-raio').classList.remove('ativo');
      Mapa.iniciaDesenho();
      $('resultado-recorte').innerHTML =
        '<p class="nota">Clique no mapa para marcar os vértices; clique no primeiro ponto para fechar.</p>';
    });

    $('btn-raio').addEventListener('click', () => {
      const botao = $('btn-raio');
      const ativando = !botao.classList.contains('ativo');
      botao.classList.toggle('ativo', ativando);
      Mapa.modoCliqueMapa(ativando, (lat, lon) => consultaRaio(lat, lon));
      $('resultado-recorte').innerHTML = ativando
        ? '<p class="nota">Clique no mapa para definir o centro.</p>' : '';
    });

    $('btn-limpar-recorte').addEventListener('click', () => {
      Mapa.limpaDesenho();
      Mapa.limpaDestaque();
      Mapa.modoCliqueMapa(false);
      $('btn-raio').classList.remove('ativo');
      $('resultado-recorte').innerHTML = '';
    });
  }

  /* ------------------------------------------------------------ registro -- */
  function atualizaCamposCamadaArea() {
    const camada = $('a-camada').value;
    document.querySelectorAll('.campos-camada').forEach(bloco => {
      bloco.classList.toggle('oculto', bloco.id !== `campos-${camada}`);
    });
  }

  function limpaDesenhoArea() {
    geometriaArea = null;
    Mapa.cancelaDesenho();
    Mapa.limpaMarcaPonto();
    $('a-status-geom').textContent = 'nenhum polígono desenhado';
    $('btn-gravar-area').disabled = true;
  }

  function ativaModoRegistro(modo) {
    modoRegistroAtual = modo;
    document.querySelectorAll('[data-modo-registro]').forEach(b => {
      b.classList.toggle('ativo', b.dataset.modoRegistro === modo);
    });
    $('form-ponto').classList.toggle('oculto', modo !== 'ponto');
    $('form-area').classList.toggle('oculto', modo !== 'area');

    Mapa.cancelaDesenho();
    Mapa.modoCliqueMapa(false);

    if (modo === 'ponto') {
      Mapa.modoCliqueMapa(true, (lat, lon) => {
        posicaoRegistro = { lat, lon };
        $('r-posicao').textContent = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
        $('btn-gravar').disabled = false;
        Mapa.marcaPonto(lat, lon);
      });
    }
  }

  async function mostraMeusRegistros() {
    const [colFocos, colAreas] = await Promise.all([
      fetch('/api/focos/meus').then(r => r.json()),
      fetch('/api/areas/meus').then(r => r.json())
    ]);
    const focos = colFocos.features || [];
    const areas = colAreas.features || [];
    const total = focos.length + areas.length;

    if (!total) {
      $('resultado-registro').innerHTML =
        '<p class="nota">Nenhum registro inserido pela aplicação até agora.</p>';
      Mapa.limpaDestaque();
      return;
    }

    const itens = [
      ...focos.map((f, idx) => ({
        idx: `f-${idx}`,
        tipo: 'foco',
        etiqueta: 'Foco de calor (Ponto)',
        urlDelete: `/api/focos/${f.properties.id_foco}`,
        feicao: f
      })),
      ...areas.map((a, idx) => ({
        idx: `a-${idx}`,
        tipo: 'area',
        etiqueta: `${a.properties._rotulo_camada} (Área)`,
        urlDelete: `/api/areas/${a.properties._camada}/${encodeURIComponent(a.properties._chave)}`,
        feicao: a
      }))
    ];

    $('resultado-registro').innerHTML = `
      <h2>${total} registro(s) seu(s) (${focos.length} ponto(s) · ${areas.length} área(s))</h2>
      ${itens.map(item => `
        <div class="cartao">
          <div class="etiqueta-registro">${item.etiqueta}</div>
          ${Mapa.tabelaPropriedades(item.feicao.properties)}
          <div class="acoes">
            <button type="button" data-localizar="${item.idx}">Localizar</button>
            <button type="button" data-remover-url="${item.urlDelete}">Remover</button>
          </div>
        </div>`).join('')}`;

    const mapaPorIdx = Object.fromEntries(itens.map(i => [i.idx, i.feicao]));
    document.querySelectorAll('[data-localizar]').forEach(botao => {
      botao.addEventListener('click', () => {
        Mapa.enquadraGeoJSON(mapaPorIdx[botao.dataset.localizar]);
      });
    });

    document.querySelectorAll('[data-remover-url]').forEach(botao => {
      botao.addEventListener('click', async () => {
        const r = await fetch(botao.dataset.removerUrl, { method: 'DELETE' });
        const dados = await r.json();
        if (r.ok) {
          await mostraMeusRegistros();
          Mapa.recarregaLigadas();
          carregaResumo();
        } else {
          mensagem('resultado-registro', dados.erro || 'Falha ao remover', 'erro');
        }
      });
    });

    Mapa.mostraDestaque({
      type: 'FeatureCollection',
      features: [...focos, ...areas]
    }, '#5fc49e');
  }

  function montaCorpoArea(camada) {
    if (camada === 'desmatamento_anual') {
      return {
        geometria: geometriaArea,
        ano: $('a-desm-ano').value,
        satelite: $('a-desm-satelite').value,
        sensor: $('a-desm-sensor').value,
        data_imagem: $('a-desm-data').value
      };
    }
    if (camada === 'unidade_conservacao') {
      return {
        geometria: geometriaArea,
        nome: $('a-uc-nome').value,
        categoria: $('a-uc-categoria').value,
        grupo: $('a-uc-grupo').value,
        esfera: $('a-uc-esfera').value,
        ano_criacao: $('a-uc-ano').value
      };
    }
    if (camada === 'terra_indigena') {
      return {
        geometria: geometriaArea,
        nome_terra: $('a-ti-nome').value,
        etnia: $('a-ti-etnia').value,
        fase: $('a-ti-fase').value,
        codigo_terra: $('a-ti-codigo').value
      };
    }
    return {
      geometria: geometriaArea,
      ano: $('a-hidro-ano').value,
      satelite: $('a-hidro-satelite').value,
      sensor: $('a-hidro-sensor').value,
      data_imagem: $('a-hidro-data').value
    };
  }

  function montaRegistro() {
    document.querySelectorAll('[data-modo-registro]').forEach(botao => {
      botao.addEventListener('click', () => ativaModoRegistro(botao.dataset.modoRegistro));
    });

    $('a-camada').addEventListener('change', atualizaCamposCamadaArea);
    atualizaCamposCamadaArea();

    // Entrar na aba de registro ativa o modo atual (ponto ou área).
    document.querySelector('[data-aba="registro"]').addEventListener('click', () => {
      ativaModoRegistro(modoRegistroAtual);
    });

    document.querySelectorAll('.aba:not([data-aba="registro"])').forEach(b =>
      b.addEventListener('click', () => {
        Mapa.modoCliqueMapa(false);
        Mapa.cancelaDesenho();
      }));

    $('btn-gravar').addEventListener('click', async () => {
      if (!posicaoRegistro) return;
      const corpo = {
        lon: posicaoRegistro.lon,
        lat: posicaoRegistro.lat,
        data_hora_gmt: $('n-data').value,
        satelite: $('n-satelite').value,
        risco_fogo: $('n-risco').value,
        frp: $('n-frp').value,
        dias_sem_chuva: $('n-dias').value,
        precipitacao_mm: $('n-precip').value,
        cod_municipio_forcado: $('n-municipio-forcado').value
      };

      $('btn-gravar').disabled = true;
      try {
        const r = await fetch('/api/focos/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(corpo)
        });
        const dados = await r.json();

        if (r.ok) {
          mensagem('resultado-registro',
            `Foco gravado. O banco derivou o município ${dados.foco.cod_municipio} por ST_Within.`,
            'ok', JSON.stringify(dados.foco, null, 2));
          Mapa.limpaMarcaPonto();
          Mapa.garanteCamadaLigada('foco_calor');
          carregaResumo();
        } else {
          mensagem('resultado-registro',
            `O banco recusou o registro — ${dados.restricao || 'validação'}`,
            'erro',
            `${dados.mensagem || dados.erro || ''}\n\n${dados.explicacao || ''}`.trim());
        }
      } catch (erro) {
        mensagem('resultado-registro', 'Falha na gravação', 'erro', erro.message);
      } finally {
        $('btn-gravar').disabled = false;
      }
    });

    $('btn-desenhar-area').addEventListener('click', () => {
      Mapa.modoCliqueMapa(false);
      $('a-status-geom').textContent = 'desenhando… clique nos vértices e feche no primeiro ponto';
      Mapa.iniciaDesenho((geometria) => {
        geometriaArea = geometria;
        const anel = (geometria.coordinates && geometria.coordinates[0]) || [];
        const vertices = Math.max(0, anel.length - 1);
        $('a-status-geom').textContent = `polígono pronto (${vertices} vértices)`;
        $('btn-gravar-area').disabled = false;
      }, { destino: 'registro', cor: '#5fc49e' });
    });

    $('btn-limpar-area').addEventListener('click', limpaDesenhoArea);

    $('btn-gravar-area').addEventListener('click', async () => {
      if (!geometriaArea) return;
      const camada = $('a-camada').value;
      const corpo = montaCorpoArea(camada);

      $('btn-gravar-area').disabled = true;
      try {
        const r = await fetch(`/api/areas/${camada}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(corpo)
        });
        const dados = await r.json();

        if (r.ok) {
          const areaTxt = dados.area && dados.area.area_km2 != null
            ? ` (${numero(dados.area.area_km2, 3)} km²)` : '';
          mensagem('resultado-registro',
            `${dados.rotulo} gravada no banco${areaTxt}.`,
            'ok', JSON.stringify(dados.area, null, 2));
          limpaDesenhoArea();
          Mapa.garanteCamadaLigada(camada);
          carregaResumo();
        } else {
          mensagem('resultado-registro',
            `O banco recusou a área — ${dados.restricao || 'validação'}`,
            'erro',
            `${dados.mensagem || dados.erro || ''}\n\n${dados.explicacao || ''}`.trim());
          $('btn-gravar-area').disabled = false;
        }
      } catch (erro) {
        mensagem('resultado-registro', 'Falha na gravação', 'erro', erro.message);
        $('btn-gravar-area').disabled = false;
      }
    });

    $('btn-meus').addEventListener('click', mostraMeusRegistros);
    $('btn-meus-area').addEventListener('click', mostraMeusRegistros);
  }

  /* ------------------------------------------------------------- gráficos -- */
  function desenha(id, tipo, rotulos, series, opcoes = {}) {
    if (graficos[id]) graficos[id].destroy();
    const contexto = $(id).getContext('2d');
    graficos[id] = new Chart(contexto, {
      type: tipo,
      data: { labels: rotulos, datasets: series },
      options: Object.assign({
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: series.length > 1, labels: { color: '#94a3b2', font: { size: 11 } } } },
        scales: {
          x: { ticks: { color: '#94a3b2', font: { size: 10 } }, grid: { color: '#2a3440' } },
          y: { ticks: { color: '#94a3b2', font: { size: 10 } }, grid: { color: '#2a3440' }, beginAtZero: true }
        }
      }, opcoes)
    });
  }

  let graficosCarregados = false;
  async function carregaGraficos() {
    if (graficosCarregados) return;
    graficosCarregados = true;

    const serie = await (await fetch('/api/stats/supressao-por-ano')).json();
    // Os anos ausentes (2012 e 2015) entram como null para que a linha fique
    // interrompida: ligar os pontos sugeriria um dado que não existe.
    const anos = [];
    const valores = [];
    if (serie.linhas.length) {
      const primeiro = serie.linhas[0].ano;
      const ultimo = serie.linhas[serie.linhas.length - 1].ano;
      const porAno = Object.fromEntries(serie.linhas.map(l => [l.ano, Number(l.area_km2)]));
      for (let a = primeiro; a <= ultimo; a++) {
        anos.push(a);
        valores.push(a in porAno ? porAno[a] : null);
      }
    }
    desenha('g-serie', 'line', anos, [{
      label: 'km² suprimidos', data: valores,
      borderColor: '#c0453f', backgroundColor: 'rgba(192,69,63,.2)',
      tension: 0.2, spanGaps: false, pointRadius: 2.5, fill: true
    }]);
    $('nota-serie').textContent = serie.ressalva;

    const ranking = await (await fetch('/api/stats/ranking-municipios?limite=10')).json();
    desenha('g-ranking', 'bar',
      ranking.linhas.map(l => l.nome),
      [{ label: 'km²', data: ranking.linhas.map(l => Number(l.area_suprimida_km2)),
         backgroundColor: '#c0453f' }],
      { indexAxis: 'y' });

    const satelite = await (await fetch('/api/stats/focos-por-satelite')).json();
    desenha('g-satelite', 'bar',
      satelite.linhas.map(l => l.satelite_nome || l.satelite),
      [{ label: 'focos', data: satelite.linhas.map(l => Number(l.focos)),
         backgroundColor: CORES }],
      { indexAxis: 'y' });
    $('nota-satelite').textContent = satelite.ressalva;

    const mes = await (await fetch('/api/stats/focos-por-mes')).json();
    desenha('g-mes', 'bar', mes.linhas.map(l => l.mes),
      [{ label: 'focos', data: mes.linhas.map(l => Number(l.focos)),
         backgroundColor: '#e8743b' }]);
    $('nota-mes').textContent = mes.ressalva;

    const risco = await (await fetch('/api/stats/distribuicao-risco')).json();
    desenha('g-risco', 'bar',
      risco.risco.map(l => `${l.de}–${l.ate}`),
      [{ label: 'focos', data: risco.risco.map(l => Number(l.focos)),
         backgroundColor: '#e8743b' }]);
    $('nota-risco').textContent =
      `${risco.ressalva} Focos sem risco informado: ${inteiro(risco.focos_sem_risco)}.`;
  }

  /* --------------------------------------------------------------- início -- */
  async function inicia() {
    montaAbas();
    montaRecorte();
    montaRegistro();
    await carregaDominios();
    await carregaResumo();
    await montaConsultas();

    $('btn-aplicar').addEventListener('click', () => Mapa.recarregaLigadas());

    // Escolher um municipio leva o mapa ate ele. Sem isso as feicoes pequenas
    // eram inalcancaveis: no zoom inicial Rondonopolis tem 2,7 x 5,4 pixels e
    // Juscimeira, 4,8 x 4,7 -- desenhadas, porem impossiveis de achar no olho.
    $('f-municipio').addEventListener('change', (ev) => {
      if (ev.target.value) Mapa.enquadra('municipio', ev.target.value);
    });
    $('f-uf').addEventListener('change', (ev) => {
      if (ev.target.value) Mapa.enquadra('estado', ev.target.value);
    });
    $('btn-limpar').addEventListener('click', () => {
      ['f-ano', 'f-uf', 'f-municipio', 'f-data-de', 'f-data-ate', 'f-satelite', 'f-risco']
        .forEach(id => { $(id).value = ''; });
      Mapa.recarregaLigadas();
    });
  }

  return {
    inicia, montaListaCamadas, atualizaContagem, filtrosAtivos,
    aoDesenharPoligono, avisa
  };
})();

window.addEventListener('DOMContentLoaded', async () => {
  await Painel.inicia();
  await Mapa.inicia();
});
