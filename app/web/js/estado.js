// app/web/js/estado.js

import { avisar, buscarJson } from "./util.js";

let dados = { status: {}, jogos: {} };
let fila = Promise.resolve();

export async function carregar() {
  dados = await buscarJson("/api/progresso");
}

function ler(caminho) {
  return caminho.reduce((no, c) => no?.[c], dados);
}

/** Muda na hora na tela e grava em ordem no disco. Se a gravação falhar, avisa e volta ao que está salvo. */
function gravar(caminho, valor) {
  let no = dados;
  for (const c of caminho.slice(0, -1)) no = no[c] ??= {};
  if (valor === null) delete no[caminho.at(-1)];
  else no[caminho.at(-1)] = valor;
  fila = fila.then(async () => {
    try {
      const r = await fetch("/api/progresso", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ caminho, valor }), keepalive: true,
      });
      if (!r.ok) throw new Error((await r.json()).erro);
    } catch (e) {
      avisar(`Não foi salvo: ${e.message}. Feche e abra o app antes de continuar marcando.`, true);
      await carregar().catch(() => {});
    }
  });
  return fila;
}

export const statusDe = (jogo) => ler(["status", jogo.id]) ?? "";
export const mudarStatus = (jogo, s) => gravar(["status", jogo.id], s);

export const marca = (jogo, sp, qual) => ler(["jogos", jogo, "pokemon", sp, qual]) ?? false;
export const marcar = (jogo, sp, qual, sim) => gravar(["jogos", jogo, "pokemon", sp, qual], sim || null);
export const obtido = (jogo, sp) => Boolean(marca(jogo, sp, "capturei") || marca(jogo, sp, "evolui"));

export const nota = (jogo, sp) => ler(["jogos", jogo, "pokemon", sp, "nota"]) ?? "";
export const salvarNota = (jogo, sp, texto) => gravar(["jogos", jogo, "pokemon", sp, "nota"], texto || null);

export const coletado = (jogo, id) => Boolean(ler(["jogos", jogo, "coletados", id]));
export const coletar = (jogo, id, sim) => gravar(["jogos", jogo, "coletados", id], sim || null);

export async function importar(texto) {
  await fila;
  const r = await fetch("/api/importar", { method: "POST", headers: { "Content-Type": "application/json" }, body: texto });
  const d = await r.json();
  if (!r.ok) throw new Error(d.erro);
  dados = d;
}
