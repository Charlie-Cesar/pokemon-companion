// app/web/js/animar.js

// Toda animação aqui acontece uma vez e para: o app fica aberto ao lado do jogo e não pode gastar placa de vídeo à toa.

export const calmo = () => document.hidden || matchMedia("(prefers-reduced-motion: reduce)").matches;
const SAIDA = "cubic-bezier(.2, .8, .2, 1)";
const MOLA = "cubic-bezier(.3, 1.7, .5, 1)";

/** Troca a tela com transição. Espera a troca terminar, não a animação. */
export async function transicao(mudar) {
  if (calmo() || !document.startViewTransition) return mudar();
  const t = document.startViewTransition(mudar);
  t.ready.catch(() => {}); // outra troca no meio cancela esta, e tudo bem
  t.finished.catch(() => {});
  return t.updateCallbackDone;
}

const nomeados = new Set();
/** Marca o elemento que "viaja" entre duas telas. O nome não pode se repetir na página. */
export function viaja(el, nome) {
  for (const n of nomeados) n.style.viewTransitionName = "";
  nomeados.clear();
  const r = el?.getBoundingClientRect();
  if (!r || r.bottom < 0 || r.top > innerHeight) return;
  el.style.viewTransitionName = nome;
  nomeados.add(el);
}

/** Faz os elementos entrarem um depois do outro. */
export function surgir(els, { passo = 25, x = 0, y = 12, ate = 14 } = {}) {
  if (calmo()) return;
  [...els].slice(0, ate).forEach((el, i) => el.animate(
    [{ opacity: 0, transform: `translate(${x}px, ${y}px)` }, { opacity: 1, transform: "none" }],
    { duration: 320, delay: i * passo, easing: SAIDA, fill: "backwards" }));
}

/** Enche as barras a partir do zero. */
export function encher(barras) {
  if (calmo()) return;
  [...barras].slice(0, 30).forEach((b, i) => b.animate([{ transform: "scaleX(0)" }, { transform: "none" }], { duration: 550, delay: 80 + i * 35, easing: SAIDA, fill: "backwards" }));
}

/** A Poké Ball puxa o sprite, balança e fecha. */
export function capturar(placa) {
  const img = placa?.querySelector("img");
  if (!img || calmo()) return;
  for (const velho of placa.querySelectorAll(".bola, .estouro")) velho.remove();
  const bola = Object.assign(document.createElement("span"), { className: "bola" });
  const estouro = Object.assign(document.createElement("span"), { className: "estouro" });
  placa.append(estouro, bola);
  const tempo = { duration: 1350, easing: "linear" };
  img.animate([
    { transform: "none", filter: "none", offset: 0 },
    { transform: "scale(1.05)", filter: "brightness(2.5)", offset: 0.14, easing: "ease-in" },
    { transform: "scale(0)", filter: "brightness(4)", offset: 0.28 },
    { transform: "scale(0)", filter: "brightness(4)", offset: 0.76, easing: MOLA },
    { transform: "none", filter: "none", offset: 1 },
  ], tempo);
  const b = (transform, offset, opacity = 1) => ({ transform: `translate(-50%, -50%) ${transform}`, offset, opacity });
  bola.animate([
    b("translateY(-70px) rotate(-200deg)", 0, 0), b("translateY(-34px) rotate(0)", 0.14), b("translateY(-34px)", 0.28), b("translateY(12px)", 0.38), b("translateY(4px)", 0.42), b("translateY(12px)", 0.46),
    b("translateY(12px) rotate(-22deg)", 0.52), b("translateY(12px) rotate(20deg)", 0.59), b("translateY(12px) rotate(-14deg)", 0.65), b("translateY(12px)", 0.7), b("translateY(12px) scale(.92)", 0.74), b("translateY(12px) scale(1.5)", 0.84, 0), b("scale(1.5)", 1, 0),
  ], tempo).onfinish = () => { bola.remove(); estouro.remove(); };
  estouro.animate([
    { transform: "translate(-50%, -50%) scale(.2)", opacity: 0, offset: 0 }, { transform: "translate(-50%, -50%) scale(.2)", opacity: 0, offset: 0.73 },
    { transform: "translate(-50%, -50%) scale(.4)", opacity: 1, offset: 0.76, easing: "ease-out" }, { transform: "translate(-50%, -50%) scale(1.5)", opacity: 0, offset: 1 },
  ], tempo);
}

/** O brilho branco que pulsa cada vez mais rápido, como nos jogos. */
export function evoluir(placa) {
  const img = placa?.querySelector("img");
  if (!img || calmo()) return;
  const branco = "brightness(0) invert(1)";
  const quadros = [{ transform: "none", filter: "none", offset: 0 }, { transform: "none", filter: branco, offset: 0.15 }];
  for (const [i, o] of [0.32, 0.46, 0.57, 0.66, 0.73, 0.79].entries()) quadros.push({ transform: i % 2 ? "scale(1.08)" : "scale(.72)", filter: branco, offset: o });
  img.animate([...quadros, { transform: "scale(1.15)", filter: "none", offset: 0.9 }, { transform: "none", filter: "none", offset: 1 }], { duration: 1200, easing: "ease-in-out" });
}

/** A capa inclina na direção do mouse. */
export function inclinar(capa) {
  capa.addEventListener("pointermove", (e) => {
    if (calmo()) return;
    const r = capa.getBoundingClientRect();
    const [x, y] = [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height];
    for (const [k, v] of [["--rx", `${(0.5 - y) * 18}deg`], ["--ry", `${(x - 0.5) * 18}deg`], ["--bx", `${x * 100}%`], ["--by", `${y * 100}%`]]) capa.style.setProperty(k, v);
  });
  capa.addEventListener("pointerleave", () => { for (const k of ["--rx", "--ry"]) capa.style.removeProperty(k); });
  return capa;
}
