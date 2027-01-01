// app/web/js/mapa.js

import { calmo, encher, surgir } from "./animar.js";
import { coletado, coletar, marca as marcado, obtido } from "./estado.js";
import { barra, FASES, h, niveis, pct, semAcento } from "./util.js";

const TILE = 16;
const TIPOS = { item: "Itens visíveis", escondido: "Itens escondidos", tm: "TMs e HMs", berry: "Frutas", npc: "Itens de NPCs", fixo: "Pokémon fixos" };
const SINGULAR = { item: "Item visível", escondido: "Item escondido", tm: "TM ou HM", berry: "Fruta", npc: "Item de NPC", fixo: "Pokémon fixo" };
const CORES = { item: "#d8412f", escondido: "#7a4fc4", tm: "#2f7fd0", berry: "#3c9a3f", npc: "#d98a1f", fixo: "#c7a008" };
const ZOOM = [0.06, 8];
const ESCALA_VISAO = 0.4; // abaixo disso o mapa da região usa a imagem reduzida
const PERTO = 0.25; // abaixo disso os marcadores viram pontos
const DICAS = [ // o que cada jeito de encontrar tem de diferente
  [/^Pesca especial/, "Só em 6 casas de água sorteadas, com qualquer vara."],
  [/^Headbutt, árvore rara/, "Poucas árvores são raras, e quais são depende do número do seu treinador (ID). Nelas, sai Pokémon em 80% das vezes."],
  [/^Headbutt/, "Use Headbutt de frente para uma árvore. Nas comuns sai Pokémon em 10% ou em 50% das vezes, conforme a árvore."],
  [/^Rock Smash/, (l) => `Ao quebrar uma pedra, sai Pokémon em cerca de ${pct(l[0].pedras ?? 40)} das vezes. As chances abaixo são de qual aparece.`],
  [/em enxame/, "Só nos dias de enxame, quando um treinador liga avisando."],
  [/^Concurso de Captura/, "Terça, quinta e sábado, com as Park Balls do concurso. Você fica com um só."],
];
function explicar(metodo, lista) {
  const texto = DICAS.find(([r]) => r.test(metodo))?.[1];
  return texto ? h("p", {}, typeof texto === "function" ? texto(lista) : texto) : null;
}
const desligados = new Set();
const imagens = new Map();
const cameras = {}; // cada cena continua de onde parou
const cenaAtual = {}; // e cada jogo, da última cena aberta
const marcas = {}; // onde a última passagem deixou o jogador: { mapa, pontos, texto, volta }
const entradas = {}; // a porta da rua por onde se entrou no lugar fechado: { mapa, ponto }
const AQUI = "#d3135f"; // cor que nenhum marcador usa

function imagem(url, aoCarregar) {
  let im = imagens.get(url);
  if (!im) {
    im = new Image();
    im.src = url;
    imagens.set(url, im);
  }
  if (!im.complete) im.addEventListener("load", aoCarregar, { once: true });
  return im;
}

export function telaMapa(corpo, jogo, alvo, foco) {
  const { cenas, mapas } = jogo.mapas;
  const principal = cenas[0];
  const pinos = mapas.flatMap((m) => m.marcadores.map((k) => ({ ...k, mapa: m })));
  // primeiro os que sobram por baixo dos vizinhos: desenhados antes, e o clique procura de trás para a frente
  const daCena = Map.groupBy(mapas.toSorted((a, b) => Boolean(b.sob) - Boolean(a.sob)), (m) => m.cena);
  const pinosDaCena = Map.groupBy(pinos, (k) => k.mapa.cena);
  const tela = h("canvas", { tabIndex: 0, "aria-label": "Mapa. Arraste para mover e use a roda do mouse para o zoom." });
  const ctx = tela.getContext("2d");
  const dica = h("div", { class: "dica", hidden: true });
  const painel = h("aside", { class: "painel", "aria-label": "Detalhes da área" });
  const url = (n) => `${jogo.img}${n}`;
  const nome = (k) => (k.especie ? jogo.porId[k.especie].nome : jogo.itens[k.item].nome);
  const figura = (k) => url(k.especie ? `icones/${jogo.porId[k.especie].img}.png` : `itens/${jogo.itens[k.item].img}.png`);
  let cena = null;
  let camera = null;
  let grupos = []; // marcadores ligados, um grupo por casa
  let area = null;
  let pino = null;
  let sobre = null;
  let pedido = 0;
  let medida = { w: 0, h: 0 };
  const cor = {}; // as cores do jogo, já calculadas, para o canvas

  let voo = 0; // a câmera andando sozinha até um lugar
  let chegada = null;
  let chegou = -9999; // quando a passagem foi atravessada, para o anel na chegada
  let pulso = 0; // quando o marcador foi escolhido, para o anel em volta dele

  function parar() {
    cancelAnimationFrame(voo);
    voo = 0;
    chegada = null;
  }
  function voar(d, ms = 480) {
    parar();
    if (calmo()) { Object.assign(camera, d); return redesenhar(); }
    const de = { ...camera };
    chegada = d;
    let inicio = null;
    const passo = (agora) => {
      inicio ??= agora;
      const t = Math.min(1, (agora - inicio) / ms);
      const s = 1 - (1 - t) ** 3;
      const z = de.z * (d.z / de.z) ** s;
      // o centro anda no ritmo do zoom, para o destino não fugir da tela
      const k = Math.abs(d.z / de.z - 1) < 0.01 ? s : (1 / de.z - 1 / z) / (1 / de.z - 1 / d.z);
      Object.assign(camera, { x: de.x + (d.x - de.x) * k, y: de.y + (d.y - de.y) * k, z });
      desenhar();
      if (t < 1) voo = requestAnimationFrame(passo);
      else parar();
    };
    voo = requestAnimationFrame(passo);
  }

  const redesenhar = () => { pedido ||= requestAnimationFrame(desenhar); };
  const agrupar = () => {
    const casas = Map.groupBy((pinosDaCena.get(cena.id) ?? []).filter((k) => !desligados.has(k.tipo)), (k) => `${k.mapa.x + k.x},${k.mapa.y + k.y}`);
    grupos = [...casas.values()];
  };
  function mudarCena(id) {
    if (cena?.id !== id) {
      parar();
      if (cena && !calmo()) tela.animate([{ opacity: 0, transform: "scale(.96)" }, { opacity: 1, transform: "none" }], { duration: 320, easing: "ease-out" });
      cena = cenas.find((c) => c.id === id);
      cenaAtual[jogo.id] = id;
      seletor.value = id;
      ajustarVoltar();
      sobre = null;
      dica.hidden = true;
      agrupar();
      camera = cameras[`${jogo.id}/${id}`] ?? null;
      if (!camera) inteiro();
    }
    redesenhar();
  }
  const paraTela = (x, y) => [(x - camera.x) * camera.z + medida.w / 2, (y - camera.y) * camera.z + medida.h / 2];
  const paraMundo = (x, y) => [(x - medida.w / 2) / camera.z + camera.x, (y - medida.h / 2) / camera.z + camera.y];

  function desenhar() {
    pedido = 0;
    if (!camera || !medida.w) return;
    const dpr = devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = cor.fundo;
    ctx.fillRect(0, 0, medida.w, medida.h);
    const longe = cena.visao && camera.z < ESCALA_VISAO;
    ctx.imageSmoothingEnabled = camera.z < 1;
    if (longe) {
      const im = imagem(url(`mapas/${cena.visao}`), redesenhar);
      const [x, y] = paraTela(0, 0);
      if (im.complete && im.naturalWidth) ctx.drawImage(im, x, y, cena.largura * TILE * camera.z, cena.altura * TILE * camera.z);
    }
    const rotulos = [];
    for (const m of daCena.get(cena.id)) {
      const [x, y] = paraTela(m.x * TILE, m.y * TILE);
      const [w, a] = [m.w * TILE * camera.z, m.h * TILE * camera.z];
      if (x > medida.w || y - 30 > medida.h || x + w < 0 || y + a < 0) continue;
      if (!longe) {
        const im = imagem(url(`mapas/${m.img}`), redesenhar);
        if (im.complete && im.naturalWidth) ctx.drawImage(im, Math.floor(x), Math.floor(y), Math.ceil(w) + 1, Math.ceil(a) + 1);
      }
      if (m === area) {
        ctx.strokeStyle = cor.acento;
        ctx.lineWidth = 4;
        ctx.strokeRect(x, y, w, a);
      } else if (cena.visao) {
        ctx.strokeStyle = "rgba(255,255,255,.28)";
        ctx.lineWidth = 1;
        ctx.strokeRect(x, y, w, a);
      }
      rotulos.push([m, x, y, w]);
    }
    if (camera.z >= 0.7) for (const m of daCena.get(cena.id)) for (const p of m.passagens) if (p.x !== null) desenharPorta(m, p);
    for (const g of grupos) desenharPino(g);
    const marca = marcas[jogo.id];
    const aqui = marca?.mapa.cena === cena.id ? marca : null;
    for (const p of aqui?.pontos ?? []) desenharAnel(aqui.mapa, p);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const usados = [];
    const peso = (m) => (m === area ? 2 : m.curto.startsWith("Route") ? 0 : 1); // cidades antes das rotas
    for (const [m, x, y, w] of rotulos.sort((a, b) => peso(b[0]) - peso(a[0]))) {
      ctx.font = `600 ${m === area ? 14 : 12}px Bahnschrift, "Segoe UI", sans-serif`;
      const lt = ctx.measureText(m.curto).width + 16;
      const cx = Math.min(medida.w - lt / 2 - 4, Math.max(x + lt / 2, Math.min(x + w - lt / 2, Math.max(lt / 2 + 4, x + w / 2))));
      const cy = cena.rua ? y + 14 : y - 12;
      // nome que não cabe ou encosta em outro espera o zoom
      if (m !== area && ((cena.visao && lt > Math.max(w * 1.25, m.curto.startsWith("Route") ? 0 : 130)) || usados.some((u) => Math.abs(u[0] - cx) < (u[2] + lt) / 2 && Math.abs(u[1] - cy) < 20))) continue;
      usados.push([cx, cy, lt]);
      ctx.fillStyle = m === area ? cor.acento : cor.sup;
      ctx.beginPath();
      ctx.roundRect(cx - lt / 2, cy - 11, lt, 22, 6);
      ctx.fill();
      ctx.fillStyle = m === area ? cor["sobre-acento"] : cor.tinta;
      ctx.fillText(m.curto, cx, cy + 1);
    }
    const baloes = [];
    for (const p of aqui?.pontos ?? []) desenharAviso(aqui.mapa, p, aqui.texto, baloes);
  }

  const meio = (m, [x, y]) => ({ x: (m.x + x + 0.5) * TILE, y: (m.y + y + 0.5) * TILE });
  const ladoMarca = () => Math.max(9, Math.min(17, 8.5 * camera.z));
  function desenharAnel(m, p) {
    const c = meio(m, p);
    const [x, y] = paraTela(c.x, c.y);
    const l = ladoMarca();
    const idade = (performance.now() - chegou) / 700;
    if (idade < 3) {
      const a = idade % 1;
      ctx.globalAlpha = 1 - a;
      ctx.beginPath();
      ctx.arc(x, y, l + 46 * (1 - (1 - a) ** 2), 0, Math.PI * 2);
      ctx.lineWidth = 6;
      ctx.strokeStyle = AQUI;
      ctx.stroke();
      ctx.globalAlpha = 1;
      requestAnimationFrame(redesenhar);
    }
    for (const [cor1, larg] of [["#fff", 8], [AQUI, 4]]) {
      ctx.beginPath();
      ctx.roundRect(x - l, y - l, l * 2, l * 2, l * 0.4);
      ctx.lineWidth = larg;
      ctx.strokeStyle = cor1;
      ctx.stroke();
    }
  }
  function desenharAviso(m, p, texto, baloes) {
    const c = meio(m, p);
    const [x, y] = paraTela(c.x, c.y);
    if (x < 0 || y < 0 || x > medida.w || y > medida.h) return;
    ctx.font = '700 14px Bahnschrift, "Segoe UI", sans-serif';
    const lt = ctx.measureText(texto).width + 22;
    const l = ladoMarca() + 5;
    const baixo = y - l - 38 < 0; // sem espaço em cima, o balão vai para baixo
    const s = baixo ? 1 : -1;
    const cx = Math.max(lt / 2 + 4, Math.min(medida.w - lt / 2 - 4, x));
    const cy = y + s * (l + 22);
    if (baloes.some((b) => Math.abs(b[0] - cx) < lt + 6 && Math.abs(b[1] - cy) < 36)) return; // portas vizinhas: um balão só, e o anel em cada uma
    baloes.push([cx, cy]);
    ctx.fillStyle = AQUI;
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(cx - lt / 2, cy - 14, lt, 28, 8);
    ctx.stroke();
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(x - 7, cy - s * 13);
    ctx.lineTo(x, y + s * l);
    ctx.lineTo(x + 7, cy - s * 13);
    ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.fillText(texto, cx, cy + 1);
  }

  function desenharPorta(m, p) {
    const [x, y] = paraTela((m.x + p.x + 0.5) * TILE, (m.y + p.y + 0.5) * TILE);
    if (x < -10 || y < -10 || x > medida.w + 10 || y > medida.h + 10) return;
    const l = Math.max(7, Math.min(12, 6 * camera.z));
    ctx.fillStyle = cor.sup;
    ctx.beginPath();
    ctx.roundRect(x - l, y - l, l * 2, l * 2, l * 0.4);
    ctx.fill();
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(x - l * 0.5, y);
    ctx.lineTo(x + l * 0.5, y);
    ctx.lineTo(x + l * 0.1, y - l * 0.45);
    ctx.moveTo(x + l * 0.5, y);
    ctx.lineTo(x + l * 0.1, y + l * 0.45);
    ctx.stroke();
  }

  const raio = () => (camera.z < PERTO ? 4 : Math.max(9, Math.min(20, 9 * camera.z)));

  function desenharPino(g) {
    const k = g.includes(pino) ? pino : g[0];
    const [x, y] = paraTela((k.mapa.x + k.x + 0.5) * TILE, (k.mapa.y + k.y + 0.5) * TILE);
    const r = raio();
    if (x < -r || y < -r || x > medida.w + r || y > medida.h + r) return;
    const feito = g.every((q) => coletado(jogo.id, q.id));
    const idade = k === pino ? (performance.now() - pulso) / 600 : 9;
    if (idade < 2) {
      const a = idade % 1;
      ctx.globalAlpha = 1 - a;
      ctx.beginPath();
      ctx.arc(x, y, r + 34 * (1 - (1 - a) ** 2), 0, Math.PI * 2);
      ctx.lineWidth = 5;
      ctx.strokeStyle = cor.acento;
      ctx.stroke();
      requestAnimationFrame(redesenhar);
    }
    ctx.globalAlpha = feito ? 0.55 : 1;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    if (r < 6) {
      ctx.fillStyle = CORES[k.tipo];
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = g === sobre || k === pino ? cor.acento : "#fffdf2";
      ctx.stroke();
      ctx.globalAlpha = 1;
      return;
    }
    ctx.fillStyle = "#fffdf2";
    ctx.fill();
    ctx.lineWidth = k === pino || g === sobre ? 5 : 3;
    ctx.strokeStyle = CORES[k.tipo];
    ctx.stroke();
    const im = imagem(figura(k), redesenhar);
    const f = k.especie ? 1.05 : 0.85;
    if (im.complete && im.naturalWidth) ctx.drawImage(im, x - r * f, y - r * f, r * f * 2, r * f * 2);
    ctx.globalAlpha = 1;
    if (feito) {
      ctx.fillStyle = "#1d7a4c";
      ctx.beginPath();
      ctx.arc(x + r * 0.7, y - r * 0.7, 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x + r * 0.7 - 3, y - r * 0.7);
      ctx.lineTo(x + r * 0.7 - 1, y - r * 0.7 + 3);
      ctx.lineTo(x + r * 0.7 + 4, y - r * 0.7 - 3);
      ctx.stroke();
    } else if (g.length > 1) {
      ctx.fillStyle = "#10231f";
      ctx.beginPath();
      ctx.arc(x + r * 0.8, y + r * 0.8, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#fff";
      ctx.font = "700 11px Bahnschrift, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(g.length, x + r * 0.8, y + r * 0.8 + 1);
    }
  }

  const centro = (m) => ({ x: (m.x + m.w / 2) * TILE, y: (m.y + m.h / 2) * TILE, z: Math.min((medida.w - 60) / (m.w * TILE), (medida.h - 110) / (m.h * TILE), 3) });
  function enquadrar(m, d = centro(m)) {
    const mesma = cena?.id === m.cena && area !== null;
    mudarCena(m.cena);
    if (mesma || cena.rua) voar(d);
    else Object.assign(camera, d);
    redesenhar();
  }
  const enquadrarPino = (k) => enquadrar(k.mapa, { x: (k.mapa.x + k.x + 0.5) * TILE, y: (k.mapa.y + k.y + 0.5) * TILE, z: Math.max(centro(k.mapa).z, 1.4) });

  // ------------------------------------------------------------ passagens
  function marcar(mapa, pontos, texto, volta) {
    marcas[jogo.id] = { mapa, pontos, texto, volta };
    chegou = calmo() ? -9999 : performance.now();
    const c = centro(mapa);
    // sala que cabe na tela aparece inteira; lugar grande abre perto da porta
    enquadrar(mapa, pontos.length > 1 || c.z >= 1.4 ? c : { ...meio(mapa, pontos[0]), z: 1.8 });
    escolherArea(mapa);
  }
  /** Onde marcar a chegada: na seta de volta, quando ela está colada no ponto em que se chega. */
  function pontoDeChegada(m, p) {
    const volta = jogo.mapaPorId[p.para].passagens.find((q) => q.para === m.id && q.x !== null && Math.abs(q.x - p.sai[0]) + Math.abs(q.y - p.sai[1]) === 1);
    const exata = jogo.mapaPorId[p.para].passagens.some((q) => q.x === p.sai[0] && q.y === p.sai[1]);
    return volta && !exata ? [volta.x, volta.y] : p.sai;
  }
  /** Passa pela porta p do mapa m e mostra onde ela deixa o jogador. */
  function atravessar(m, p) {
    const para = jogo.mapaPorId[p.para];
    const [de, ate] = [m, para].map((a) => cenas.find((c) => c.id === a.cena));
    if (ate.rua) delete entradas[jogo.id];
    else if (de.rua) entradas[jogo.id] = p.x === null ? null : { mapa: m, ponto: [p.x, p.y] };
    if (!p.sai) { delete marcas[jogo.id]; return mostrarArea(para); }
    marcar(para, [pontoDeChegada(m, p)], "Você chegou aqui", { mapa: m, ponto: p.x === null ? null : [p.x, p.y] });
  }
  function escolherDestino({ m, ps }) {
    escolherArea(m);
    const quadro = h("section", { class: "destinos" }, h("h3", {}, "Para onde?"), h("ul", { class: "lista-itens" },
      ps.map((p) => h("li", {}, h("button", { type: "button", onclick: () => atravessar(m, p) }, jogo.mapaPorId[p.para].nome, etiqueta(jogo.mapaPorId[p.para].fase))))));
    painel.querySelector("h2").after(quadro);
    surgir([quadro], { x: 22, y: 0 });
    quadro.querySelector("button").focus({ preventScroll: true });
  }
  /** Pela lista do painel não se sabe qual das portas foi usada: com mais de uma, mostra todas. */
  function irPelaLista(m, para) {
    const ps = m.passagens.filter((p) => p.para === para.id);
    if (ps.length === 1) return atravessar(m, ps[0]);
    const pontos = ps.filter((p) => p.sai).map((p) => pontoDeChegada(m, p)).filter((a, i, l) => l.findIndex((b) => b[0] === a[0] && b[1] === a[1]) === i);
    if (!pontos.length) return irArea(para);
    esquecer();
    marcar(para, pontos, pontos.length > 1 ? `Vem de ${m.curto}` : "Você chegou aqui", { mapa: m, ponto: null });
  }
  function voltarPelaPorta({ mapa, ponto }) {
    const daqui = marcas[jogo.id];
    if (cenas.find((c) => c.id === mapa.cena).rua) delete entradas[jogo.id];
    if (!ponto) { delete marcas[jogo.id]; return mostrarArea(mapa); }
    marcar(mapa, [ponto], "Você entrou por aqui", daqui?.pontos.length === 1 ? { mapa: daqui.mapa, ponto: daqui.pontos[0] } : null);
  }
  function esquecer() {
    delete marcas[jogo.id];
    delete entradas[jogo.id];
  }
  const ajustarVoltar = () => {
    const e = cena.rua ? null : entradas[jogo.id];
    voltar.hidden = cena === principal;
    voltar.textContent = `Voltar a ${e ? cenas.find((c) => c.id === e.mapa.cena).nome : principal.nome}`;
  };
  const limite = (z) => Math.max(ZOOM[0], Math.min(ZOOM[1], z));
  function zoomSuave(fator) {
    const de = chegada ?? camera;
    voar({ x: de.x, y: de.y, z: limite(de.z * fator) }, 220);
  }
  function zoom(fator, cx = medida.w / 2, cy = medida.h / 2) {
    const [mx, my] = paraMundo(cx, cy);
    parar();
    camera.z = limite(camera.z * fator);
    camera.x = mx - (cx - medida.w / 2) / camera.z;
    camera.y = my - (cy - medida.h / 2) / camera.z;
    redesenhar();
  }
  const longeDe = (k, x, y) => {
    const [px, py] = paraTela((k.mapa.x + k.x + 0.5) * TILE, (k.mapa.y + k.y + 0.5) * TILE);
    return Math.hypot(px - x, py - y);
  };
  const grupoEm = (x, y) => {
    let melhor = null;
    let dist = raio() + 3;
    for (const g of grupos) {
      const d = longeDe(g[0], x, y);
      if (d <= dist) [melhor, dist] = [g, d];
    }
    return melhor;
  };
  const mapaEm = (x, y) => {
    const [mx, my] = paraMundo(x, y).map((v) => v / TILE);
    return daCena.get(cena.id).findLast((m) => mx >= m.x && my >= m.y && mx < m.x + m.w && my < m.y + m.h);
  };
  const portaEm = (x, y) => {
    if (camera.z < 0.7) return null;
    const [mx, my] = paraMundo(x, y).map((v) => v / TILE);
    let melhor = null;
    let dist = 1;
    for (const m of daCena.get(cena.id)) for (const p of m.passagens) {
      const d = p.x === null ? 9 : Math.max(Math.abs(m.x + p.x + 0.5 - mx), Math.abs(m.y + p.y + 0.5 - my)) / 0.8;
      if (d < dist) [melhor, dist] = [{ m, p }, d];
    }
    // barco e elevador levam do mesmo ponto a vários lugares
    return melhor && { m: melhor.m, ps: melhor.m.passagens.filter((p) => p.x === melhor.p.x && p.y === melhor.p.y) };
  };

  // ------------------------------------------------------------ painel
  const etiqueta = (fase) => (fase === "historia" ? null : h("span", { class: `selo ${fase}` }, FASES[fase]));
  const requisito = (n) => (jogo.notas.requisitos[n] ? [h("b", {}, n), `: ${jogo.notas.requisitos[n]}`] : h("b", {}, n));

  function fichaPino(k) {
    const it = k.item && jogo.itens[k.item];
    const p = k.especie && jogo.porId[k.especie];
    const ponto = grupos.find((g) => g.includes(k)) ?? [k];
    const nota = jogo.notas.marcadores[k.id];
    const precisa = [...k.precisa.map((n) => h("li", {}, requisito(n))),
      k.ou.length ? h("li", {}, k.ou.map((c, i) => [i ? " ou " : null, h("b", {}, c.join(" + "))])) : null,
      k.mare ? h("li", {}, h("b", {}, `Maré ${k.mare}`), k.mare === "alta" ? ": 0h às 2h59, 9h às 14h59 ou a partir das 21h" : ": 3h às 8h59 ou 15h às 20h59") : null,
      k.exato ? null : h("li", {}, "Resolver o enigma do lugar para abrir o caminho")].filter(Boolean);
    return h("section", { class: "ficha-item" },
      ponto.length > 1 ? h("div", { class: "neste-ponto" }, h("small", {}, `${ponto.length} no mesmo ponto`), h("div", { class: "chips" }, ponto.map((q) =>
        h("button", { type: "button", "aria-pressed": String(q === k), onclick: () => escolherPino(q) }, nome(q))))) : null,
      h("div", { class: "ficha-item-topo" }, h("img", { src: figura(k), alt: "", width: 48, height: 48 }),
        h("div", {}, h("h3", {}, nome(k)), h("small", {}, p ? [k.forma, k.nivel ? `, Nv. ${k.nivel}` : null] : SINGULAR[k.tipo]), etiqueta(k.fase ?? k.mapa.fase))),
      it?.descricao ? h("p", { class: "desc" }, it.descricao) : null,
      p ? h("p", {}, h("a", { class: "botao pequeno", href: `#/${jogo.id}/pokemon/${p.id}` }, `Ver página de ${p.nome}`)) : null,
      h("dl", {},
        nota ? [h("dt", {}, "Como conseguir"), h("dd", {}, nota)] : k.id.startsWith("NPC_") && !p ? [h("dt", {}, "Como conseguir"), h("dd", {}, k.tipo === "item" ? "Examine este ponto." : "Fale com o personagem neste ponto.")] : null,
        k.tipo === "escondido" ? [h("dt", {}, "Como achar"), h("dd", {}, "Não aparece no chão. O Itemfinder reage perto dele. Fique ao lado do ponto e aperte A.")] : null,
        h("dt", {}, "Como chegar"), h("dd", {}, k.caminho),
        h("dt", {}, "O que é preciso"), h("dd", {}, precisa.length ? h("ul", {}, precisa) : "Nada, dá para chegar a pé."),
        k.tipo === "berry" ? [h("dt", {}, "Renova"), h("dd", {}, "O pé dá frutas de novo se você replantar.")] : null),
      botaoColetado(k));
  }
  function botaoColetado(k) {
    const sim = coletado(jogo.id, k.id);
    return h("button", { type: "button", class: "marca capturei", "aria-pressed": String(sim), onclick: () => { coletar(jogo.id, k.id, !sim); mostrarPainel(); if (!sim) painel.querySelector(".marca")?.classList.add("agora"); redesenhar(); } },
      k.tipo === "berry" ? "Colhi" : k.tipo === "fixo" ? "Já resolvi" : "Coletei");
  }
  function mostrarPainel(destaque) {
    if (!area) {
      const da = cena === principal ? pinos : pinosDaCena.get(cena.id) ?? [];
      painel.replaceChildren(h("h2", {}, cena.nome), barra(da.filter((k) => coletado(jogo.id, k.id)).length, da.length, "Marcadores coletados"),
        h("p", {}, cena.rua ? `${cena === principal ? "Progresso do jogo inteiro. " : ""}Clique numa área para ver os Pokémon e os itens dela, ou numa porta para entrar.` : "Clique numa sala para ver os detalhes."));
      return;
    }
    const metodos = Map.groupBy(area.encontros, (e) => e.metodo);
    const lista = pinos.filter((k) => k.mapa === area);
    const especies = [...new Set(area.encontros.map((e) => e.especie))];
    const portas = [...new Set(area.passagens.map((p) => p.para))].map((id) => jogo.mapaPorId[id]).filter((m) => m !== area);
    const marca = marcas[jogo.id]?.mapa === area ? marcas[jogo.id] : null;
    painel.replaceChildren(
      h("h2", {}, area.nome, etiqueta(area.fase)),
      marca?.volta ? h("div", { class: "veio-de" }, h("p", {}, "Você veio de ", h("b", {}, marca.volta.mapa.nome)),
        h("button", { type: "button", class: "botao pequeno", onclick: () => voltarPelaPorta(marca.volta) }, "Voltar por onde vim"),
        h("button", { type: "button", class: "botao pequeno", onclick: () => marcar(marca.mapa, marca.pontos, marca.texto, marca.volta) }, "Mostrar a porta")) : "",
      area.aviso ? h("p", { class: "alerta atencao" }, area.aviso) : "",
      area.escuro ? h("p", { class: "alerta info" }, "É escuro aqui. Flash ilumina o caminho.") : "",
      lista.length ? barra(lista.filter((k) => coletado(jogo.id, k.id)).length, lista.length, "Coletados na área") : "",
      pino ? fichaPino(pino) : "",
      ...(lista.length ? [h("h3", {}, "Itens e Pokémon fixos"),
        h("ul", { class: "lista-itens" }, lista.map((k) => h("li", {},
          h("button", { type: "button", class: coletado(jogo.id, k.id) ? "feito" : null, "aria-pressed": String(k === pino), onclick: () => escolherPino(k) },
            h("img", { src: figura(k), alt: "", width: 24, height: 24 }), nome(k),
            h("small", {}, coletado(jogo.id, k.id) ? "feito" : k.tipo === "fixo" ? k.forma : SINGULAR[k.tipo])))))] : []),
      ...(metodos.size ? [h("h3", {}, "Pokémon selvagens"), barra(especies.filter((id) => obtido(jogo.id, id)).length, especies.length, "Pokémon da área já pegos")] : lista.length ? [] : [h("p", {}, "Aqui não há itens nem Pokémon selvagens.")]),
      ...[...metodos].map(([met, l]) => h("section", { class: "metodo" }, h("h4", {}, met), explicar(met, l),
        h("ul", {}, l.toSorted((a, b) => b.chance - a.chance).map((e) => {
          const p = jogo.porId[e.especie];
          const como = marcado(jogo.id, p.id, "capturei") ? "capturei" : marcado(jogo.id, p.id, "evolui") ? "evolui" : null;
          return h("li", {}, h("a", { href: `#/${jogo.id}/pokemon/${p.id}`, class: [p.id === destaque && "destaque", como && `pego ${como}`].filter(Boolean).join(" ") || null },
            h("img", { src: url(`icones/${p.img}.png`), alt: "", width: 32, height: 32 }), h("span", {}, p.nome, h("small", {}, niveis(e), e.quando ? `, ${e.quando}` : null), como ? h("small", { class: "ja" }, como === "capturei" ? "Já capturei" : "Já evoluí") : null),
            h("i", { class: "chance" }, h("i", { style: { width: `${e.chance}%` } })), h("b", {}, pct(e.chance))));
        })))),
      ...(portas.length ? [h("h3", {}, "Passagens"), h("ul", { class: "lista-itens" }, portas.map((m) => h("li", {},
        h("button", { type: "button", onclick: () => irPelaLista(area, m) }, m.nome, m.marcadores.length ? h("small", {}, `${m.marcadores.filter((k) => coletado(jogo.id, k.id)).length} / ${m.marcadores.length}`) : null))))] : []));
  }
  function escolherArea(m, destaque) {
    area = m;
    pino = null;
    mostrarPainel(destaque);
    painel.scrollTop = 0;
    surgir(painel.children, { passo: 30, x: 22, y: 0 });
    encher(painel.querySelectorAll(".chance i"));
    redesenhar();
  }
  function mostrarArea(m, destaque) {
    enquadrar(m);
    escolherArea(m, destaque);
  }
  function irArea(m, destaque) { // pela busca ou por um link: não se passou por porta nenhuma
    esquecer();
    mostrarArea(m, destaque);
  }
  function escolherPino(k) {
    const outra = area !== k.mapa;
    area = k.mapa;
    pino = k;
    pulso = calmo() ? 0 : performance.now();
    mostrarPainel();
    painel.scrollTop = 0;
    surgir(outra ? painel.children : painel.querySelectorAll(".ficha-item"), { passo: 30, x: 22, y: 0 });
    redesenhar();
  }

  // ------------------------------------------------------------ busca e filtros
  const seletor = h("select", { "aria-label": "Escolher mapa", onchange: () => { esquecer(); area = pino = null; mudarCena(seletor.value); mostrarPainel(); } },
    cenas.map((c) => h("option", { value: c.id }, c.nome)));
  const voltar = h("button", { type: "button", class: "tudo", onclick: () => { const e = cena.rua ? null : entradas[jogo.id]; if (e) return voltarPelaPorta(e); esquecer(); area = pino = null; mudarCena(principal.id); mostrarPainel(); } }, `Voltar a ${principal.nome}`);
  const resultados = h("ul", { class: "resultados", hidden: true });
  const busca = h("input", { type: "search", placeholder: "Item, Pokémon ou local", "aria-label": "Buscar no mapa" });
  const LIMITE = 60;
  function buscar() {
    const q = semAcento(busca.value.trim());
    const op = (n, det, acao) => h("li", {}, h("button", { type: "button", onclick: () => { acao(); resultados.hidden = true; } }, n, h("small", {}, det)));
    const irPino = (k) => () => {
      if (desligados.delete(k.tipo)) { desenharFiltros(); agrupar(); }
      esquecer();
      enquadrarPino(k);
      escolherPino(k);
    };
    const tem = (t) => semAcento(t).includes(q);
    const vendas = Object.values(jogo.itens).filter((i) => tem(i.nome)).flatMap((i) => i.onde.filter((o) => o.mapa && !o.marcador).map((o) => [i, o]));
    const achados = q.length < 2 ? [] : [
      ...jogo.pokemon.filter((p) => tem(p.nome)).flatMap((p) => {
        const fixos = pinos.filter((k) => k.especie === p.id).map((k) => op(p.nome, `${k.forma}, ${k.mapa.nome}`, irPino(k)));
        const areas = Map.groupBy(p.locais, (l) => l.mapa);
        const soltos = [...areas].map(([id, l]) => op(p.nome, `${pct(Math.max(...l.map((x) => x.chance)))}, ${jogo.mapaPorId[id].nome}`, () => irArea(jogo.mapaPorId[id], p.id)));
        return fixos.length + soltos.length ? [...fixos, ...soltos] : [h("li", {}, h("a", { href: `#/${jogo.id}/pokemon/${p.id}` }, p.nome, h("small", {}, "Não aparece no mapa. Ver como obter")))];
      }),
      ...mapas.filter((m) => tem(m.nome)).map((m) => op(m.nome, "Local", () => irArea(m))),
      ...pinos.filter((k) => k.item && tem(nome(k))).map((k) => op(nome(k), k.mapa.nome, irPino(k))),
      ...vendas.map(([i, o]) => op(i.nome, `${o.como}, ${o.local}`, () => irArea(jogo.mapaPorId[o.mapa]))),
    ];
    resultados.hidden = q.length < 2;
    resultados.replaceChildren(...(achados.length ? achados.slice(0, LIMITE) : [h("li", { class: "off" }, "Nada encontrado")]),
      achados.length > LIMITE ? h("li", { class: "off" }, `Mais ${achados.length - LIMITE}. Escreva mais letras.`) : "");
  }
  busca.addEventListener("input", buscar);
  busca.addEventListener("focus", buscar);
  const filtros = h("div", { class: "filtros-mapa", role: "group", "aria-label": "Tipos de marcador" });
  function desenharFiltros() {
    filtros.replaceChildren(...Object.entries(TIPOS).map(([t, n]) => {
      const todos = pinos.filter((k) => k.tipo === t);
      if (!todos.length) return "";
      return h("button", { type: "button", "aria-pressed": String(!desligados.has(t)), style: { "--cor-tipo": CORES[t] },
        onclick: () => { desligados.has(t) ? desligados.delete(t) : desligados.add(t); desenharFiltros(); agrupar(); redesenhar(); } }, n, h("small", {}, todos.length));
    }));
  }
  desenharFiltros();

  // ------------------------------------------------------------ mouse e teclado
  let arrasto = null;
  tela.addEventListener("pointerdown", (e) => { parar(); arrasto = { x: e.offsetX, y: e.offsetY, cx: camera.x, cy: camera.y, moveu: false }; tela.setPointerCapture(e.pointerId); });
  tela.addEventListener("pointermove", (e) => {
    if (arrasto) {
      const [dx, dy] = [e.offsetX - arrasto.x, e.offsetY - arrasto.y];
      if (Math.hypot(dx, dy) > 4) arrasto.moveu = true;
      if (arrasto.moveu) {
        camera.x = Math.max(0, Math.min(cena.largura * TILE, arrasto.cx - dx / camera.z));
        camera.y = Math.max(0, Math.min(cena.altura * TILE, arrasto.cy - dy / camera.z));
        dica.hidden = true;
        redesenhar();
      }
      return;
    }
    const g = grupoEm(e.offsetX, e.offsetY);
    if (g !== sobre) { sobre = g; redesenhar(); }
    const porta = g ? null : portaEm(e.offsetX, e.offsetY);
    tela.style.cursor = g || porta || mapaEm(e.offsetX, e.offsetY) ? "pointer" : "grab";
    dica.hidden = !g && !porta;
    if (g || porta) {
      dica.textContent = g ? [...new Set(g.map(nome))].join(", ") : porta.ps.length > 1 ? `Escolher entre ${porta.ps.length} destinos` : `Ir para ${jogo.mapaPorId[porta.ps[0].para].nome}`;
      dica.style.transform = `translate(${Math.min(e.offsetX + 14, medida.w - dica.offsetWidth - 8)}px, ${e.offsetY + 14}px)`;
    }
  });
  tela.addEventListener("pointerup", (e) => {
    const clicou = arrasto && !arrasto.moveu;
    arrasto = null;
    if (!clicou) return;
    resultados.hidden = true;
    const g = grupoEm(e.offsetX, e.offsetY);
    if (g) return escolherPino(g.find((k) => !coletado(jogo.id, k.id)) ?? g[0]);
    const porta = portaEm(e.offsetX, e.offsetY);
    if (porta) return porta.ps.length > 1 ? escolherDestino(porta) : atravessar(porta.m, porta.ps[0]);
    const m = mapaEm(e.offsetX, e.offsetY);
    if (m) escolherArea(m);
  });
  tela.addEventListener("pointercancel", () => { arrasto = null; });
  tela.addEventListener("pointerleave", () => { dica.hidden = true; });
  tela.addEventListener("wheel", (e) => { e.preventDefault(); zoom(1.0015 ** -e.deltaY, e.offsetX, e.offsetY); }, { passive: false });
  tela.addEventListener("keydown", (e) => {
    if (e.key.startsWith("Arrow")) parar();
    const passo = 80 / camera.z;
    const acao = { ArrowLeft: () => { camera.x -= passo; }, ArrowRight: () => { camera.x += passo; }, ArrowUp: () => { camera.y -= passo; }, ArrowDown: () => { camera.y += passo; }, "+": () => zoomSuave(1.3), "=": () => zoomSuave(1.3), "-": () => zoomSuave(1 / 1.3) }[e.key];
    if (acao) { e.preventDefault(); acao(); redesenhar(); }
  });

  function inteiro() {
    camera = cameras[`${jogo.id}/${cena.id}`] = tudo();
    redesenhar();
  }
  function tudo() {
    return { x: (cena.largura * TILE) / 2, y: (cena.altura * TILE) / 2, z: Math.min(medida.w / (cena.largura * TILE), (medida.h - 40) / (cena.altura * TILE), 3) * 0.94 };
  }
  const palco = h("div", { class: "palco" }, tela, dica,
    h("div", { class: "busca-mapa" }, seletor, busca, resultados), filtros,
    h("div", { class: "zoom" }, voltar, h("button", { type: "button", class: "tudo", onclick: () => voar(tudo()) }, "Ver tudo"),
      h("button", { type: "button", "aria-label": "Aproximar", onclick: () => zoomSuave(1.4) }, "+"), h("button", { type: "button", "aria-label": "Afastar", onclick: () => zoomSuave(1 / 1.4) }, "−")));
  corpo.append(palco, painel);

  let primeira = true;
  const observador = new ResizeObserver(() => {
    medida = { w: palco.clientWidth, h: palco.clientHeight };
    const dpr = devicePixelRatio || 1;
    tela.width = Math.round(medida.w * dpr);
    tela.height = Math.round(medida.h * dpr);
    if (primeira && medida.w) {
      for (const n of ["fundo", "sup", "tinta", "acento", "sobre-acento"]) {
        palco.style.color = `var(--${n})`;
        cor[n] = getComputedStyle(palco).color;
      }
      palco.style.color = "";
      primeira = false;
      const k = pinos.find((x) => x.id === foco);
      mudarCena(jogo.mapaPorId[alvo]?.cena ?? cenaAtual[jogo.id] ?? principal.id);
      if (k) {
        enquadrarPino(k);
        escolherPino(k);
      } else if (jogo.mapaPorId[alvo]) irArea(jogo.mapaPorId[alvo], foco);
      else mostrarPainel();
    }
    if (medida.w) desenhar();
  });
  observador.observe(palco);
  return () => { observador.disconnect(); parar(); cancelAnimationFrame(pedido); };
}
