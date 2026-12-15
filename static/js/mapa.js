/* ============================================================================
   Mapa — Leaflet.

   Papel deste arquivo: desenhar. Ele não decide o que é interessante nem
   calcula nada sobre geometria; pede ao servidor, que pergunta ao PostGIS.

   Toda camada é recarregada quando o mapa se move, porque a resposta é
   recortada pela janela (bbox) e simplificada conforme o zoom — é o que
   permite navegar sobre 72 mil polígonos sem travar.
   ========================================================================== */

const Mapa = (() => {

  const ESTILOS = {
    limite_bioma:        { color: '#5fc49e', weight: 2.5, fill: false, dashArray: '6 4' },
    estado:              { color: '#8fa3b8', weight: 1.5, fill: false },
    municipio:           { color: '#6b7f94', weight: 1, fillColor: '#6b7f94', fillOpacity: 0.05 },
    unidade_conservacao: { color: '#7a9e3f', weight: 1, fillColor: '#7a9e3f', fillOpacity: 0.25 },
    terra_indigena:      { color: '#b08a3e', weight: 1, fillColor: '#b08a3e', fillOpacity: 0.25 },
    desmatamento_anual:  { color: '#c0453f', weight: 0.4, fillColor: '#c0453f', fillOpacity: 0.55 },
    hidrografia:         { color: '#3d7ea6', weight: 0.3, fillColor: '#3d7ea6', fillOpacity: 0.5 },
    foco_calor:          { color: '#e8743b' }
  };

  // Ordem de empilhamento: o que é contexto fica embaixo, o que é o assunto
  // do trabalho fica em cima.
  const ORDEM = ['estado', 'municipio', 'hidrografia', 'unidade_conservacao',
                 'terra_indigena', 'desmatamento_anual', 'limite_bioma', 'foco_calor'];

  const INICIAIS = ['limite_bioma', 'municipio', 'desmatamento_anual', 'foco_calor'];

  let mapa;
  let catalogo = {};
  const camadas = {};        // nome -> L.GeoJSON
  const ligadas = new Set();
  let grupoDestaque, grupoDesenho, grupoRegistro;
  const rotulos = {};        // nome da camada -> L.LayerGroup com os nomes
  let controleDesenho = null;
  let aoConcluirDesenho = null;
  let grupoDesenhoAtivo = null;
  let modoRegistro = false;
  let aoClicarMapa = null;
  let pendentes = 0;
  let recarregarAgendado = null;

  /* ---------------------------------------------------------------- util -- */
  function ocupado(delta) {
    pendentes = Math.max(0, pendentes + delta);
    document.getElementById('carregando').classList.toggle('oculto', pendentes === 0);
  }

  function bbox() {
    const b = mapa.getBounds();
    // Uma folga de 15% evita o vazio branco na borda ao arrastar o mapa.
    const f = b.pad(0.15);
    return [f.getWest(), f.getSouth(), f.getEast(), f.getNorth()]
      .map(v => v.toFixed(5)).join(',');
  }

  function tabelaPropriedades(props) {
    // As chaves com _ sao internas (ancora de rotulo), nao interessam ao usuario.
    const pular = new Set(['geom']);
    const linhas = Object.entries(props)
      .filter(([k, v]) => !pular.has(k) && !k.startsWith('_') && v !== null && v !== '')
      .map(([k, v]) => `<tr><td>${k.replace(/_/g, ' ')}</td><td><strong>${v}</strong></td></tr>`)
      .join('');
    return `<table>${linhas}</table>`;
  }

  /* -------------------------------------------------------------- camadas -- */
  async function carregaCamada(nome) {
    const cfg = catalogo[nome];
    if (!cfg) return;

    const parametros = new URLSearchParams({ bbox: bbox(), zoom: mapa.getZoom() });
    for (const [chave, valor] of Object.entries(Painel.filtrosAtivos())) {
      if (valor && (cfg.filtros || []).includes(chave)) parametros.set(chave, valor);
    }

    ocupado(+1);
    try {
      const resposta = await fetch(`/api/camadas/${nome}?${parametros}`);
      if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
      const colecao = await resposta.json();

      if (camadas[nome]) mapa.removeLayer(camadas[nome]);
      camadas[nome] = montaCamada(nome, colecao);
      if (ligadas.has(nome)) camadas[nome].addTo(mapa);

      montaRotulos(nome, colecao);
      Painel.atualizaContagem(nome, colecao.metadados);
      reordena();
    } catch (erro) {
      Painel.avisa(`Falha ao carregar "${cfg.rotulo}": ${erro.message}`, true);
    } finally {
      ocupado(-1);
    }
  }

  /*
   * Clique numa feicao: normalmente abre o popup, mas quando o usuario esta
   * escolhendo uma posicao (registro de foco ou centro do raio) o clique
   * pertence ao mapa, nao a feicao.
   *
   * Por isso o popup e criado SOB DEMANDA em vez de bindPopup fixo: com
   * bindPopup o Leaflet abre o popup antes de qualquer verificacao nossa, e
   * o clique nunca chegava ao modo de selecao -- era o que impedia registrar
   * um foco em cima de um municipio, ou seja, em qualquer lugar util.
   */
  function ligaInteracao(camada, html) {
    camada.on('click', (evento) => {
      if (controleDesenho) return;
      if (modoRegistro && aoClicarMapa) {
        L.DomEvent.stopPropagation(evento);
        aoClicarMapa(evento.latlng.lat, evento.latlng.lng);
        return;
      }
      L.popup({ maxHeight: 260 })
        .setLatLng(evento.latlng)
        .setContent(html)
        .openOn(mapa);
    });
  }

  function montaCamada(nome, colecao) {
    const estilo = ESTILOS[nome] || {};

    if (catalogo[nome].tipo === 'ponto') {
      return L.geoJSON(colecao, {
        pointToLayer: (feicao, ponto) => {
          const doUsuario = feicao.properties.origem_registro === 'USUARIO';
          return L.circleMarker(ponto, {
            radius: doUsuario ? 7 : 3.2,
            color: doUsuario ? '#5fc49e' : estilo.color,
            weight: doUsuario ? 2 : 0.6,
            fillColor: doUsuario ? '#5fc49e' : estilo.color,
            fillOpacity: doUsuario ? 0.9 : 0.75
          });
        },
        onEachFeature: (feicao, camada) => {
          const extra = feicao.properties.origem_registro === 'USUARIO'
            ? '<p style="color:#5fc49e;margin:4px 0 0">Registro inserido pela aplicação</p>' : '';
          ligaInteracao(camada, tabelaPropriedades(feicao.properties) + extra);
        }
      });
    }

    return L.geoJSON(colecao, {
      style: (feicao) => {
        if (feicao.properties && feicao.properties.origem_registro === 'USUARIO') {
          return {
            color: '#5fc49e',
            weight: 2.2,
            fillColor: '#5fc49e',
            fillOpacity: 0.42
          };
        }
        return estilo;
      },
      onEachFeature: (feicao, camada) => {
        const extra = feicao.properties && feicao.properties.origem_registro === 'USUARIO'
          ? '<p style="color:#5fc49e;margin:4px 0 0">Registro inserido pela aplicação</p>' : '';
        ligaInteracao(camada, tabelaPropriedades(feicao.properties) + extra);
      }
    });
  }

  /*
   * Rotulos permanentes com o nome da feicao.
   *
   * Sao L.marker com divIcon em vez de tooltip ligado ao poligono: o tooltip
   * do Leaflet se prende ao centro da caixa envolvente, que em municipio
   * concavo cai fora da feicao. A ancora vem do banco, por ST_PointOnSurface.
   *
   * interactive:false para que o rotulo nao roube o clique do mapa -- senao
   * voltaria o problema de nao conseguir marcar um ponto embaixo de um nome.
   */
  function montaRotulos(nome, colecao) {
    const cfg = catalogo[nome];
    if (rotulos[nome]) { mapa.removeLayer(rotulos[nome]); delete rotulos[nome]; }
    if (!cfg || !cfg.rotulo_campo) return;
    if (mapa.getZoom() < (cfg.rotulo_zoom || 0)) return;

    // Feicao maior na tela tem prioridade: se dois nomes brigam pelo mesmo
    // espaco, quem fica e o municipio que o espectador consegue enxergar.
    const candidatos = (colecao.features || [])
      .map((feicao) => {
        const p = feicao.properties || {};
        return { texto: p[cfg.rotulo_campo], lat: p._rot_lat, lon: p._rot_lon,
                 area: areaEmPixels(feicao) };
      })
      .filter((c) => c.texto && c.lat != null && c.lon != null)
      .sort((a, b) => b.area - a.area);

    const grupo = L.layerGroup();
    for (const c of candidatos) {
      L.marker([c.lat, c.lon], {
        interactive: false,
        keyboard: false,
        icon: L.divIcon({
          className: `rotulo-mapa rotulo-${nome}`,
          html: String(c.texto),
          iconSize: null
        })
      }).addTo(grupo);
    }

    rotulos[nome] = grupo;
    if (ligadas.has(nome)) {
      grupo.addTo(mapa);
      // So depois de desenhado da para medir o texto de verdade -- com a
      // fonte, o tamanho e o espacamento que o CSS aplicou.
      removeRotulosSobrepostos();
    }
  }

  /* Area da feicao em pixels de tela, no zoom atual. */
  function areaEmPixels(feicao) {
    let oeste = Infinity, leste = -Infinity, sul = Infinity, norte = -Infinity;
    const varre = (c) => {
      if (typeof c[0] === 'number') {
        if (c[0] < oeste) oeste = c[0];
        if (c[0] > leste) leste = c[0];
        if (c[1] < sul)   sul   = c[1];
        if (c[1] > norte) norte = c[1];
        return;
      }
      c.forEach(varre);
    };
    const g = feicao.geometry;
    if (!g || !g.coordinates) return 0;
    varre(g.coordinates);
    if (!isFinite(oeste)) return 0;

    const a = mapa.latLngToContainerPoint([sul, oeste]);
    const b = mapa.latLngToContainerPoint([norte, leste]);
    return Math.abs(b.x - a.x) * Math.abs(b.y - a.y);
  }

  /*
   * Esconde apenas os nomes que de fato colidem.
   *
   * A versao anterior descartava todo rotulo cuja feicao fosse mais estreita
   * que o texto -- o que calava municipios grandes porem alongados mesmo
   * havendo espaco livre ao lado deles. Aqui a regra e so uma: o nome aparece
   * se couber sem cobrir outro ja colocado.
   *
   * A medida sai do proprio elemento desenhado, entao leva em conta a fonte
   * real; estimar a largura por numero de caracteres erra em nomes como
   * "Santo Antonio do Leverger".
   */
  // Quem ganha o espaco disputado, do mais geral para o mais particular: o
  // nome do estado e do bioma situa o espectador, o da terra indigena detalha.
  const PRIORIDADE_ROTULO =
    ['estado', 'limite_bioma', 'municipio', 'unidade_conservacao', 'terra_indigena'];

  function removeRotulosSobrepostos() {
    const colocados = [];
    const margem = 2;

    const ordem = Object.keys(rotulos).sort(
      (a, b) => PRIORIDADE_ROTULO.indexOf(a) - PRIORIDADE_ROTULO.indexOf(b));

    for (const camada of ordem) {
      const grupo = rotulos[camada];
      if (!grupo) continue;

      grupo.getLayers().forEach((marcador) => {
        const el = marcador._icon;
        if (!el) return;
        el.style.visibility = '';
        const r = el.getBoundingClientRect();
        if (!r.width) return;

        const bate = colocados.some((o) =>
          r.left < o.right + margem && r.right + margem > o.left &&
          r.top < o.bottom + margem && r.bottom + margem > o.top);

        if (bate) el.style.visibility = 'hidden';
        else colocados.push(r);
      });
    }
  }

  function reordena() {
    // bringToBack na ordem inversa deixa o primeiro da lista por baixo.
    for (const nome of ORDEM) {
      if (camadas[nome] && ligadas.has(nome) && camadas[nome].bringToBack) {
        camadas[nome].bringToBack();
      }
    }
    if (grupoDestaque) grupoDestaque.bringToFront();
    if (grupoDesenho) grupoDesenho.bringToFront();
  }

  function alterna(nome, ligar) {
    if (ligar) {
      ligadas.add(nome);
      carregaCamada(nome);
    } else {
      ligadas.delete(nome);
      if (camadas[nome]) mapa.removeLayer(camadas[nome]);
      if (rotulos[nome]) {
        mapa.removeLayer(rotulos[nome]);
        delete rotulos[nome];
        removeRotulosSobrepostos();   // os nomes que ela tapava reaparecem
      }
      Painel.atualizaContagem(nome, null);
    }
    atualizaLegenda();
  }

  function recarregaLigadas() {
    for (const nome of ligadas) carregaCamada(nome);
  }

  function garanteCamadaLigada(nome) {
    if (!catalogo[nome]) return;
    if (!ligadas.has(nome)) {
      const caixa = document.querySelector(`input[data-camada="${nome}"]`);
      if (caixa) caixa.checked = true;
      alterna(nome, true);
    } else {
      carregaCamada(nome);
    }
  }

  function agendaRecarga() {
    // O mapa dispara moveend várias vezes seguidas; esperar um instante evita
    // disparar três consultas pesadas para a mesma janela.
    clearTimeout(recarregarAgendado);
    recarregarAgendado = setTimeout(recarregaLigadas, 280);
  }

  function atualizaLegenda() {
    const alvo = document.getElementById('legenda');
    if (!ligadas.size) { alvo.innerHTML = ''; return; }
    alvo.innerHTML = ORDEM.filter(n => ligadas.has(n)).map(nome => {
      const e = ESTILOS[nome] || {};
      const cor = e.fillColor || e.color;
      return `<div class="linha">
                <span class="amostra" style="background:${cor};border-color:${e.color}"></span>
                ${catalogo[nome].rotulo}
              </div>`;
    }).join('');
  }

  /* ------------------------------------------------------------ destaque -- */
  /*
   * Leva o mapa ate uma feicao, pedindo a envolvente ao banco.
   *
   * Sem isto as feicoes pequenas eram inalcancaveis: no zoom inicial
   * Rondonopolis ocupa 2,7 x 5,4 pixels e Juscimeira, 4,8 x 4,7. Elas sao
   * desenhadas, mas ninguem as acha com o olho -- escolher no filtro era o
   * unico caminho possivel, e o filtro nao movia o mapa.
   */
  async function enquadra(camada, chave) {
    if (!chave) return;
    try {
      const r = await fetch(`/api/camadas/${camada}/extensao/${encodeURIComponent(chave)}`);
      if (!r.ok) return;
      const e = await r.json();
      mapa.flyToBounds([[e.sul, e.oeste], [e.norte, e.leste]],
                       { padding: [60, 60], maxZoom: 12, duration: 0.8 });
    } catch (_) { /* enquadrar e conveniencia: falhar aqui nao quebra nada */ }
  }

  function mostraDestaque(colecao, cor = '#f0c674') {
    grupoDestaque.clearLayers();
    if (!colecao || !colecao.features || !colecao.features.length) return;

    L.geoJSON(colecao, {
      style: { color: cor, weight: 2.5, fillColor: cor, fillOpacity: 0.3 },
      pointToLayer: (f, p) => L.circleMarker(p, { radius: 5, color: cor }),
      onEachFeature: (f, c) => ligaInteracao(c, tabelaPropriedades(f.properties))
    }).addTo(grupoDestaque);

    const limites = grupoDestaque.getBounds();
    if (limites.isValid()) mapa.fitBounds(limites, { padding: [40, 40], maxZoom: 11 });
  }

  function enquadraGeoJSON(feicao) {
    if (!feicao || !feicao.geometry) return;
    const camada = L.geoJSON(feicao);
    if (feicao.geometry.type === 'Point') {
      const [lon, lat] = feicao.geometry.coordinates;
      mapa.flyTo([lat, lon], Math.max(mapa.getZoom(), 11), { duration: 0.7 });
      return;
    }
    const limites = camada.getBounds();
    if (limites.isValid()) {
      mapa.flyToBounds(limites, { padding: [60, 60], maxZoom: 13, duration: 0.7 });
    }
  }

  function limpaDestaque() { grupoDestaque.clearLayers(); }

  /* ------------------------------------------------------------- desenho -- */
  function cancelaDesenho() {
    if (controleDesenho) {
      controleDesenho.disable();
      controleDesenho = null;
    }
    aoConcluirDesenho = null;
    grupoDesenhoAtivo = null;
  }

  function iniciaDesenho(aoConcluir, opcoes = {}) {
    mapa.closePopup();
    cancelaDesenho();
    const cor = opcoes.cor || '#f0c674';
    const destino = opcoes.destino === 'registro' ? grupoRegistro : grupoDesenho;
    destino.clearLayers();
    grupoDesenhoAtivo = destino;
    aoConcluirDesenho = aoConcluir || ((g) => Painel.aoDesenharPoligono(g));
    controleDesenho = new L.Draw.Polygon(mapa, {
      shapeOptions: { color: cor, weight: 2, fillOpacity: 0.16 },
      allowIntersection: false,
      drawError: { color: '#d9534f', message: 'As arestas não podem se cruzar.' }
    });
    controleDesenho.enable();
  }

  function limpaDesenho() {
    grupoDesenho.clearLayers();
    cancelaDesenho();
  }

  function desenhaCirculo(lon, lat, metros) {
    grupoDesenho.clearLayers();
    L.circle([lat, lon], { radius: metros, color: '#f0c674', weight: 2, fillOpacity: 0.1 })
      .addTo(grupoDesenho);
    mapa.fitBounds(grupoDesenho.getBounds(), { padding: [40, 40] });
  }

  function marcaPonto(lat, lon) {
    grupoRegistro.clearLayers();
    L.circleMarker([lat, lon], {
      radius: 8, color: '#5fc49e', weight: 2, fillColor: '#5fc49e', fillOpacity: 0.5
    }).addTo(grupoRegistro);
  }

  function limpaMarcaPonto() { grupoRegistro.clearLayers(); }

  function modoCliqueMapa(ativo, callback) {
    if (ativo) mapa.closePopup();
    modoRegistro = ativo;
    aoClicarMapa = ativo ? callback : null;
    mapa.getContainer().style.cursor = ativo ? 'crosshair' : '';
  }

  /* --------------------------------------------------------------- início -- */
  async function inicia() {
    mapa = L.map('mapa', { preferCanvas: true }).setView([-18.2, -56.8], 7);

    // Mapas base sem chave de API. A CARTO passou a exigir chave e estampa
    // "API KEY REQUIRED" sobre os ladrilhos, entao esta fora.
    //
    // A imagem de satelite e o padrao de proposito: o assunto do trabalho e
    // supressao de vegetacao, e sobre a imagem da-se para ver o que o poligono
    // do PRODES esta afirmando.
    const CREDITO_DADOS =
      'Dados: INPE — PRODES e Programa Queimadas (CC BY-SA 4.0)';

    const basesMapa = {
      'Satélite (Esri)': L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 18, attribution: 'Imagem &copy; Esri | ' + CREDITO_DADOS }),

      'Mapa claro (Esri)': L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 16, attribution: '&copy; Esri | ' + CREDITO_DADOS }),

      'Relevo (Esri)': L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Shaded_Relief/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 13, attribution: '&copy; Esri | ' + CREDITO_DADOS }),

      'OpenStreetMap': L.tileLayer(
        'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
        { maxZoom: 19, attribution: '&copy; OpenStreetMap | ' + CREDITO_DADOS }),

      // Sem mapa base: so o que vem do PostGIS fica na tela.
      //
      // Serve a duas coisas. Primeira, e a prova visual de que os dados sao do
      // banco e nao da imagem de fundo -- desligada a imagem, as 8 camadas
      // continuam la. Segunda, os ladrilhos sao a unica parte do sistema que
      // depende de internet; sem eles a aplicacao roda inteira offline.
      'Sem mapa base (só o banco)': L.tileLayer('', {
        attribution: CREDITO_DADOS })
    };

    basesMapa['Satélite (Esri)'].addTo(mapa);
    L.control.layers(basesMapa, null, { position: 'topright' }).addTo(mapa);

    L.control.scale({ imperial: false, position: 'bottomleft' }).addTo(mapa);

    grupoDestaque = L.featureGroup().addTo(mapa);
    grupoDesenho  = L.featureGroup().addTo(mapa);
    grupoRegistro = L.featureGroup().addTo(mapa);

    catalogo = await (await fetch('/api/camadas/')).json();
    Painel.montaListaCamadas(catalogo, INICIAIS, alterna);

    INICIAIS.forEach(n => ligadas.add(n));
    atualizaLegenda();
    recarregaLigadas();

    mapa.on('moveend zoomend', agendaRecarga);

    mapa.on('click', (evento) => {
      if (modoRegistro && aoClicarMapa) {
        aoClicarMapa(evento.latlng.lat, evento.latlng.lng);
      }
    });

    mapa.on(L.Draw.Event.CREATED, (evento) => {
      const alvo = grupoDesenhoAtivo || grupoDesenho;
      alvo.clearLayers();
      evento.layer.addTo(alvo);
      const cb = aoConcluirDesenho;
      controleDesenho = null;
      aoConcluirDesenho = null;
      grupoDesenhoAtivo = null;
      const geom = evento.layer.toGeoJSON().geometry;
      if (cb) cb(geom);
    });

    mapa.on(L.Draw.Event.DRAWSTOP, () => {
      controleDesenho = null;
    });
  }

  return {
    inicia, alterna, recarregaLigadas, garanteCamadaLigada,
    mostraDestaque, limpaDestaque, enquadra, enquadraGeoJSON,
    iniciaDesenho, cancelaDesenho, limpaDesenho, desenhaCirculo,
    marcaPonto, limpaMarcaPonto, modoCliqueMapa, tabelaPropriedades,
    get instancia() { return mapa; }
  };
})();
