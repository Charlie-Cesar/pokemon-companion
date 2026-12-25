// app/web/js/util.js

/** Cria um elemento. Textos entram sempre como texto, nunca como HTML. */
export function h(tag, props = {}, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "style") for (const [p, x] of Object.entries(v)) el.style.setProperty(p, x);
    else if (k in el && !["list", "for"].includes(k)) el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...filhos.flat(Infinity).filter((f) => f !== null && f !== undefined && f !== false));
  return el;
}

export const FASES = { posgame: "Pós-game", evento: "Só por evento", troca: "Precisa de troca", fora: "Não tem neste jogo" };
export const juntar = (l, ultimo = " e ") => l.join(", ").replace(/, ([^,]*)$/, `${ultimo}$1`);
export const semAcento = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
export const numero = (n) => `#${String(n).padStart(3, "0")}`;
export const niveis = (l) => (l.min === l.max ? `Nv. ${l.min}` : `Nv. ${l.min} a ${l.max}`);
export const pct = (n) => `${String(n).replace(".", ",")}%`;
export const nomeTipo = (t) => (t === "CURSE" ? "???" : t[0] + t.slice(1).toLowerCase());

export const tipoTag = (t) => h("span", { class: `tipo t-${t.toLowerCase()}` }, nomeTipo(t));

export function barra(feito, total, rotulo) {
  return h("div", { class: "barra-linha" },
    h("div", { class: "barra", role: "progressbar", "aria-label": rotulo, "aria-valuemin": 0, "aria-valuemax": total, "aria-valuenow": feito },
      h("i", { style: { width: `${total ? (feito / total) * 100 : 0}%` } })),
    h("b", {}, `${feito} / ${total}`));
}

let relogio;
export function avisar(texto, erro = false) {
  const el = document.getElementById("aviso");
  el.textContent = texto;
  el.className = erro ? "erro visivel" : "visivel";
  clearTimeout(relogio);
  relogio = setTimeout(() => { el.className = ""; }, erro ? 8000 : 2500);
}

export async function buscarJson(url) {
  const r = await fetch(url);
  const d = await r.json();
  if (!r.ok) throw new Error(d.erro || `Erro ${r.status}`);
  return d;
}
