"use strict";

const API_URL = "http://127.0.0.1:5000";
const RATING_MIN = 800;
const RATING_MAX = 2700;
const SVG_NS = "http://www.w3.org/2000/svg";
const DONUT_LENGTH = 2 * Math.PI * 50;

const PIECES = {
  K: { glyph: "♚︎", name: "Rei" },
  Q: { glyph: "♛︎", name: "Dama" },
  R: { glyph: "♜︎", name: "Torre" },
  B: { glyph: "♝︎", name: "Bispo" },
  N: { glyph: "♞︎", name: "Cavalo" },
};
const PAWN_GLYPH = "♟︎";
const ENDINGS = { mate: "Xeque-mate", resign: "Abandono", outoftime: "Tempo esgotado" };
const SIDES = { white: "Brancas", black: "Pretas" };
const ICONS = {
  yes: "M3 8.5l3.2 3.2L13 5",
  no: "M4 4l8 8M12 4l-8 8",
};

const $ = (id) => document.getElementById(id);
let lastRequest = null;

/* ---------- helpers ---------- */

function percent(value, digits = 0) {
  return (value * 100).toFixed(digits).replace(".", ",") + "%";
}

function show(element, visible) {
  element.hidden = !visible;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(pathData) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  const path = document.createElementNS(SVG_NS, "path");
  path.setAttribute("d", pathData);
  svg.appendChild(path);
  return svg;
}

class ApiError extends Error {
  constructor(status, body) {
    super("api error");
    this.status = status;
    this.body = body;
  }
}

async function callApi(path, options) {
  let response;
  try {
    response = await fetch(API_URL + path, options);
  } catch (error) {
    throw new ApiError(0, null);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body);
  return body;
}

/** Runs a request, showing its loading text and the "server down" banner when needed. */
async function request(loadingElement, action) {
  lastRequest = () => request(loadingElement, action);
  show($("api-error"), false);
  show(loadingElement, true);
  try {
    await action();
  } catch (error) {
    if (error instanceof ApiError && error.status === 422) {
      showServerValidation(error.body);
    } else if (error instanceof ApiError && error.status === 404) {
      showFieldError("white", "Essa partida não está disponível.");
    } else {
      show($("api-error"), true);
    }
  } finally {
    show(loadingElement, false);
  }
}

/* ---------- form ---------- */

function ratingFields(side) {
  return { input: $(side + "-rating"), slider: $(side + "-slider"), error: $(side + "-error") };
}

function paintSlider(slider) {
  const fill = ((slider.value - RATING_MIN) / (RATING_MAX - RATING_MIN)) * 100;
  slider.style.setProperty("--fill", fill + "%");
}

function showFieldError(side, message) {
  const { input, error } = ratingFields(side);
  input.setAttribute("aria-invalid", message ? "true" : "false");
  error.textContent = message || "";
  show(error, Boolean(message));
}

function readRating(side) {
  const raw = ratingFields(side).input.value.trim();
  const value = Number(raw);
  if (!/^\d+$/.test(raw) || value < RATING_MIN || value > RATING_MAX) {
    showFieldError(side, `Use um rating inteiro entre ${RATING_MIN} e ${RATING_MAX}.`);
    return null;
  }
  showFieldError(side, "");
  return value;
}

function readForm() {
  const white = readRating("white");
  const black = readRating("black");
  if (white === null || black === null) return null;
  const [baseMin, increment] = $("time-control").value.split("+").map(Number);
  return { white_rating: white, black_rating: black, base_min: baseMin, increment_s: increment };
}

function showServerValidation(body) {
  const errors = (body && body.errors) || [];
  let shown = false;
  for (const item of errors) {
    const side = item.field === "white_rating" ? "white" : item.field === "black_rating" ? "black" : null;
    if (side) {
      showFieldError(side, `Use um rating inteiro entre ${RATING_MIN} e ${RATING_MAX}.`);
      shown = true;
    }
  }
  if (!shown) showFieldError("white", "Entrada inválida. Confira os valores e tente de novo.");
}

function bindRating(side) {
  const { input, slider } = ratingFields(side);
  paintSlider(slider);
  slider.addEventListener("input", () => {
    input.value = slider.value;
    paintSlider(slider);
    showFieldError(side, "");
  });
  input.addEventListener("input", () => {
    const value = Number(input.value);
    if (value >= RATING_MIN && value <= RATING_MAX) {
      slider.value = value;
      paintSlider(slider);
    }
  });
}

/* ---------- block 1: prediction ---------- */

function paintDonut(svgId, whiteChance, label) {
  const svg = $(svgId);
  const filled = whiteChance * DONUT_LENGTH;
  svg.querySelector(".donut-value").setAttribute("stroke-dasharray", `${filled} ${DONUT_LENGTH - filled}`);
  svg.querySelector(".donut-number").textContent = percent(whiteChance, 1);
  svg.setAttribute("aria-label", `${label}: ${percent(whiteChance, 1)} de chance para as brancas`);
}

function predictionNote(model, elo) {
  if (elo.white === 0.5) {
    return "Com ratings iguais, a fórmula Elo dá 50% para cada lado. O modelo aprendeu com as partidas reais que as brancas, que começam jogando, vencem um pouco mais.";
  }
  const gap = Math.abs(elo.white - 0.5) - Math.abs(model.white - 0.5);
  if (gap > 0.02) {
    return "O modelo dá menos chance ao favorito do que a fórmula: nas partidas reais, o favorito tropeça mais do que a teoria prevê.";
  }
  if (gap < -0.02) {
    return "Aqui o modelo dá mais chance ao favorito do que a fórmula Elo.";
  }
  return "Modelo e fórmula Elo dão praticamente a mesma chance.";
}

async function predict(form) {
  const result = await callApi("/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(form),
  });
  paintDonut("donut-model", result.model.white, "Modelo treinado");
  paintDonut("donut-elo", result.elo.white, "Fórmula Elo");
  $("model-black").textContent = "Pretas: " + percent(result.model.black, 1);
  $("elo-black").textContent = "Pretas: " + percent(result.elo.black, 1);
  $("prediction-note").textContent = predictionNote(result.model, result.elo);
  show($("prediction"), true);
}

/* ---------- block 2: similar games ---------- */

function verdict(correct) {
  const span = element("span", "verdict " + (correct ? "verdict-yes" : "verdict-no"));
  span.append(icon(correct ? ICONS.yes : ICONS.no), correct ? "Sim" : "Não");
  return span;
}

function gameRow(game) {
  const row = document.createElement("tr");
  row.dataset.gameId = game.game_id;
  const cells = [
    element("td", "", String(game.white_rating)),
    element("td", "", String(game.black_rating)),
    element("td", "tempo", game.time_control),
    element("td", "", percent(game.model_white_chance)),
    element("td", "", SIDES[game.winner]),
    element("td"),
    element("td"),
  ];
  cells[5].appendChild(verdict(game.model_correct));
  const button = element("button", "row-button", "Ver");
  button.type = "button";
  button.setAttribute("aria-label", `Ver a partida ${game.white_rating} x ${game.black_rating}`);
  cells[6].appendChild(button);
  row.append(...cells);
  row.addEventListener("click", () => openGame(game.game_id));
  return row;
}

async function loadSimilar(form) {
  show($("similar-section"), true);
  show($("similar-content"), false);
  show($("similar-empty"), false);
  const query = new URLSearchParams({ white_rating: form.white_rating, black_rating: form.black_rating });
  const result = await callApi("/games/similar?" + query);
  if (result.count === 0) {
    $("similar-empty-text").textContent =
      `Não há partidas reais com ${form.white_rating} x ${form.black_rating} (margem de 50 pontos). ` +
      "Tente ratings mais próximos um do outro: diferenças muito grandes são raras.";
    show($("similar-empty"), true);
    return;
  }
  $("tile-count").textContent = result.count;
  $("tile-real").textContent = percent(result.white_win_rate);
  $("tile-model").textContent = percent(result.model_white_chance);
  $("games-body").replaceChildren(...result.games.map(gameRow));
  $("similar-footnote").textContent =
    `Mostrando ${result.games.length} de ${result.count}. "Modelo previa" é a chance das brancas antes do primeiro lance.`;
  show($("similar-content"), true);
}

/* ---------- block 3: game detail ---------- */

function figurine(san) {
  const piece = PIECES[san.charAt(0)];
  if (san.startsWith("O-O")) return { glyph: "", text: san, name: "Roque" };
  if (!piece) return { glyph: PAWN_GLYPH, text: san, name: "Peão " + san };
  return { glyph: piece.glyph, text: san.slice(1), name: `${piece.name} ${san.slice(1)}` };
}

function moveNode(san, className, isTurn) {
  const { glyph, text, name } = figurine(san);
  const span = element("span", `move ${className}${isTurn ? " is-turn" : ""}`);
  span.title = name;
  if (glyph) {
    const piece = element("span", "piece", glyph);
    piece.setAttribute("aria-hidden", "true");
    span.appendChild(piece);
  }
  span.append(text);
  return span;
}

function renderMoves(moves, turningPly) {
  const items = [];
  for (let index = 0; index < moves.length; index += 2) {
    const whiteTurn = index + 1 === turningPly;
    const blackTurn = index + 2 === turningPly;
    const item = element("li", whiteTurn || blackTurn ? "is-turn" : "");
    item.append(element("span", "move-number", `${index / 2 + 1}.`), moveNode(moves[index], "move-white", whiteTurn));
    if (moves[index + 1]) item.appendChild(moveNode(moves[index + 1], "move-black", blackTurn));
    items.push(item);
  }
  $("moves").replaceChildren(...items);
}

function renderChart(chances, turningPoint) {
  const last = chances.length - 1;
  const x = (ply) => ((ply / last) * 1000).toFixed(1);
  const y = (chance) => ((1 - chance) * 260).toFixed(1);
  let line = `M0 ${y(chances[0])}`;
  for (let ply = 1; ply <= last; ply += 1) line += ` H${x(ply)} V${y(chances[ply])}`;
  $("chart-line").setAttribute("d", line);
  $("chart-area").setAttribute("d", line + " V260 H0 Z");
  $("chart-last").textContent = `Lance ${Math.ceil(last / 2)} · 0%`;

  const flag = $("chart-flag");
  if (!turningPoint) {
    $("chart-marker").setAttribute("d", "");
    show(flag, false);
    $("chart").setAttribute("aria-label", "Gráfico da chance das brancas ao longo da partida, sem queda grande.");
    return;
  }
  const position = turningPoint.ply / last;
  $("chart-marker").setAttribute("d", `M${x(turningPoint.ply)} 0 V260`);
  flag.textContent = `Capivarada · ${turnLabel(turningPoint)}`;
  flag.style.left = position * 100 + "%";
  flag.classList.toggle("flag-right", position < 0.35);
  show(flag, true);
  $("chart").setAttribute(
    "aria-label",
    `Gráfico da chance das brancas: de ${percent(turningPoint.white_chance_before)} para ` +
      `${percent(turningPoint.white_chance_after)} no lance ${turningPoint.move_number}.`
  );
}

function turnLabel(turningPoint) {
  const dots = turningPoint.color === "white" ? "." : "...";
  return `${turningPoint.move_number}${dots} ${turningPoint.san}`;
}

function renderTurning(turningPoint) {
  const box = $("turning");
  if (!turningPoint) {
    box.className = "callout callout-calm";
    box.replaceChildren(
      element("strong", "", "Nenhum lance virou esta partida"),
      element("span", "", "A chance não teve uma queda grande em nenhum momento. Para o modelo, que só conta peças, o jogo seguiu sem reviravolta.")
    );
    return;
  }
  const side = turningPoint.color === "white" ? "das brancas" : "das pretas";
  box.className = "callout callout-turn";
  box.replaceChildren(
    element("strong", "", `O lance que virou o jogo: ${turnLabel(turningPoint)}, ${side}`),
    element(
      "span",
      "",
      `Depois dele e da resposta do adversário, a chance das brancas foi de ` +
        `${percent(turningPoint.white_chance_before)} para ${percent(turningPoint.white_chance_after)}.`
    )
  );
}

function renderBadges(game) {
  const winner = $("badge-winner");
  winner.className = "badge badge-" + game.winner;
  winner.textContent = `${SIDES[game.winner]} venceram`;

  const model = $("badge-model");
  const favorite = game.model_white_chance >= 0.5 ? "brancas" : "pretas";
  const chance = Math.max(game.model_white_chance, 1 - game.model_white_chance);
  model.className = "badge " + (game.model_correct ? "badge-right" : "badge-wrong");
  model.replaceChildren(
    icon(game.model_correct ? ICONS.yes : ICONS.no),
    `Modelo ${game.model_correct ? "acertou" : "errou"}: previa ${percent(chance)} para as ${favorite}`
  );
  model.firstChild.setAttribute("width", "16");
  model.firstChild.setAttribute("height", "16");
}

async function loadGame(gameId) {
  show($("detail-section"), true);
  show($("detail-content"), false);
  const game = await callApi(`/games/${encodeURIComponent(gameId)}`);
  $("detail-white").textContent = game.white_rating;
  $("detail-black").textContent = game.black_rating;
  $("detail-tempo").textContent = game.time_control;
  $("detail-length").textContent = `${Math.ceil(game.moves.length / 2)} lances`;
  $("detail-ending").textContent = ENDINGS[game.victory_status] || game.victory_status;
  renderBadges(game);
  renderChart(game.white_chances, game.turning_point);
  renderTurning(game.turning_point);
  renderMoves(game.moves, game.turning_point ? game.turning_point.ply : null);
  for (const row of $("games-body").children) {
    row.classList.toggle("is-open", row.dataset.gameId === String(gameId));
  }
  show($("detail-content"), true);
}

function openGame(gameId) {
  request($("detail-loading"), () => loadGame(gameId));
}

/* ---------- wiring ---------- */

function start() {
  bindRating("white");
  bindRating("black");

  $("predict-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const form = readForm();
    if (!form) return;
    show($("similar-section"), false);
    show($("detail-section"), false);
    const button = $("predict-button");
    button.disabled = true;
    request($("prediction-loading"), () => predict(form)).finally(() => {
      button.disabled = false;
    });
  });

  $("similar-button").addEventListener("click", () => {
    const form = readForm();
    if (!form) return;
    show($("detail-section"), false);
    request($("similar-loading"), () => loadSimilar(form));
  });

  $("tempo-info-button").addEventListener("click", () => {
    const info = $("tempo-info");
    show(info, info.hidden);
    $("tempo-info-button").setAttribute("aria-expanded", String(!info.hidden));
  });

  $("api-retry").addEventListener("click", () => {
    if (lastRequest) lastRequest();
  });
}

start();
