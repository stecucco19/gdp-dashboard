const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const midnights = (now, n = 3) => Array.from({ length: n }, (_, i) => { const d = new Date(now); return { at: new Date(d.getFullYear(), d.getMonth(), d.getDate() + i + 1).getTime() + 1000, state: {} }; });

const GROUND = "#1D2540", WELL = "#2C3660", INK = "#FFFFFF", GRAY = "#FFFFFFBF", LAMP = "#F2B45A", DIM = "#1D2540";
const LEFT = { maxWidth: "infinity", frameAlign: "leading" }, WIDE = { maxWidth: "infinity" };
const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: INK, lineLimit: 1, ...o });
const second = (s, font = 15, o = {}) => t(s, font, "regular", { color: GRAY, ...o });

const THEMES = [["Coppia", "heart"], ["Famiglia", "house"], ["Amicizie", "users"], ["Lavoro", "briefcase"], ["Con te", "user"]];
const SEEDS = [
  [["Cosa non hai ancora detto, e perché?", "Gottman: i piccoli gesti di connessione quotidiani contano più dei grandi."], ["Chi ti ascolta davvero, e come lo senti?", "Ascolto attivo: riformulare prima di rispondere cambia la conversazione."], ["Quale bisogno c'era dietro l'ultima lite?", "Comunicazione non violenta: dal giudizio al bisogno che lo muove."]],
  [["Quale ruolo avevi in famiglia da piccolo?", "Sistemi familiari: ogni ruolo tiene in equilibrio l'intero sistema."], ["Chi vorresti ringraziare, e per cosa?", "Gratitudine espressa: rinforza il legame in chi dà e in chi riceve."], ["Dove metti un confine, e dove no?", "Bowen: differenziarsi è restare vicini senza fondersi."]],
  [["Con chi puoi essere del tutto te stesso?", "Sicurezza relazionale: ci si mostra dove non si teme il giudizio."], ["Quale amicizia vorresti riaccendere?", "Dunbar: i legami stretti chiedono tempo regolare, non solo affetto."], ["Cosa dai, e cosa ricevi, nelle amicizie?", "Reciprocità: l'equilibrio si misura negli anni, non nel singolo gesto."]],
  [["Con chi lavori meglio, e cosa lo rende possibile?", "Sicurezza psicologica: si osa sbagliare solo dove ci si fida."], ["Quale conversazione stai rimandando?", "Conversazioni difficili: separare fatti, emozioni e identità."], ["Cosa ti fa sentire riconosciuto al lavoro?", "Riconoscimento: uno dei motori della motivazione intrinseca."]],
  [["Quale emozione hai provato di più oggi?", "Granularità emotiva: dare il nome giusto aiuta a regolarla."], ["Cosa ti diresti, se fossi un tuo amico?", "Neff: autocompassione è gentilezza, umanità comune, presenza."], ["Di cosa hai bisogno questa settimana?", "Interocezione: il corpo segnala i bisogni prima della mente."]],
];
const current = (ctx) => { const s = ctx.state; if (s.q && s.q.th === s.th) return s.q; const d = dayOf(ctx.now, ctx.timeZone), seed = SEEDS[s.th][((d % 3) + 3) % 3]; return { th: s.th, q: seed[0], lens: seed[1] }; };
const talk = (q) => "https://claude.ai/new?q=" + encodeURIComponent("Vorrei confrontarmi con te su un tema di relazioni (" + THEMES[q.th][0].toLowerCase() + "). Lo spunto: " + q.q + " Fammi domande una alla volta, ascoltami e aiutami a vedere il sistema di relazioni intorno.");

const lamp = (i, on, size, iconSize, o = {}) => Button({ action: "theme", args: { i } }, ZStack({ width: size, height: size, background: on ? LAMP : WELL, cornerRadius: Math.round(size / 4.5) },
  Icon(THEMES[i][1], { font: iconSize, color: on ? DIM : GRAY, style: on ? "fill" : undefined, label: THEMES[i][0] + (on ? ", scelto" : "") })), o);
const ask = (o = {}) => Button({ action: "ask" }, HStack({ spacing: 6, height: 40, padding: { horizontal: 16 }, background: INK, clip: "capsule", ...o }, Icon("sparkle", { font: 17, weight: "semibold", color: GROUND }), t("Altra domanda", 15, "semibold", { color: GROUND, padding: { trailing: 4 } })));
const go = (url, label, o = {}) => Link(url, HStack({ height: 40, padding: { horizontal: 14 }, border: { color: { color: INK, opacity: 0.35 }, width: 1 }, clip: "capsule", ...o }, t(label, 15, "semibold")));

widget = {
  layout: 2,
  initialState: { th: 0, q: null, past: [], log: {} },
  refreshMinutes: 720,
  leftOut: { small: ["theme"] },
  timeline(ctx) { return midnights(ctx.now); },
  actions: {
    theme(ctx, args) { const s = ctx.state; s.th = typeof args?.i === "number" ? args.i : (s.th + 1) % THEMES.length; },
    async ask(ctx) {
      const s = ctx.state, seen = s.past.filter(p => p.th === s.th).map(p => p.q).slice(0, 5);
      const raw = await claude.ask("Tema relazionale: " + THEMES[s.th][0] + ". Proponi una nuova domanda di riflessione personale, in seconda persona, senza genere grammaticale (max 50 caratteri), e una lente per pensarci: un concetto preciso da psicologia delle relazioni, neuroscienze sociali o teoria dei sistemi, con il suo nome (max 80 caratteri)." + (seen.length ? " Diversa da: " + seen.join(" | ") : "") + " Rispondi solo con JSON: {\"domanda\": \"...\", \"lente\": \"...\"}",
        { system: "Sei un confidente caldo e lucido, non un terapeuta: niente diagnosi né consigli medici. Rispondi in italiano, solo con il JSON richiesto.", maxTokens: 300 });
      let q = "", lens = "";
      try { const j = JSON.parse(String(raw).match(/\{[\s\S]*\}/)[0]); q = String(j.domanda || ""); lens = String(j.lente || ""); }
      catch (e) { const lines = String(raw).split("\n").map(l => l.trim()).filter(Boolean); q = lines[0] || ""; lens = lines[1] || ""; }
      if (!q) throw new Error("empty reply");
      if (s.q) s.past = [s.q, ...s.past].slice(0, 8);
      s.q = { th: s.th, q: q.slice(0, 80), lens: lens.slice(0, 120) };
      const d = dayOf(ctx.now, ctx.timeZone); s.log[d] = (s.log[d] || 0) + 1;
      for (const key of Object.keys(s.log)) if (+key < d - 30) delete s.log[key];
    },
  },
  render(ctx) {
    const f = ctx.family, s = ctx.state, q = current(ctx), name = THEMES[s.th][0];
    const root = { containerBackground: { linear: [GROUND, GROUND] }, tint: LAMP, color: INK, design: "rounded", lineGap: 3, padding: 4, ...FULL };
    if (f === "small") return VStack({ ...root, align: "leading", spacing: 0 },
      HStack({ spacing: 8, height: 36, margin: { top: -4, trailing: -4 } },
        t(name, 15, "semibold", { ...LEFT, color: LAMP }),
        Button({ action: "ask" }, Icon("sparkle", { label: "Altra domanda", font: 17, weight: "semibold", color: GROUND, width: 36, height: 36, background: INK, clip: "circle" }))),
      Spacer({ minLength: 4 }),
      t(q.q, 15, "bold", { lineLimit: 4, ...LEFT, accentable: true }));
    if (f === "medium") return HStack({ ...root, spacing: 16, align: "top" },
      Button({ action: "theme" }, VStack({ spacing: 8, width: 96, height: 130, background: LAMP, cornerRadius: "concentric", margin: { top: -4, bottom: -4, leading: -4 } },
        Icon(THEMES[s.th][1], { font: 40, color: DIM, style: "fill", label: "Tema " + name }), t(name, 15, "semibold", { color: DIM }))),
      VStack({ align: "leading", spacing: 0, ...FULL },
        t(q.q, 20, "bold", { lineLimit: 3, minScale: 0.85, ...LEFT, accentable: true }),
        Spacer({ minLength: 8 }),
        HStack({ spacing: 8, margin: { bottom: -4, trailing: -4 } },
          Button({ action: "ask" }, Icon("sparkle", { label: "Altra domanda", font: 17, weight: "semibold", color: GROUND, width: 40, height: 40, background: INK, clip: "circle" })),
          go(talk(q), "Parliamone", WIDE))));
    const xl = f === "extraLarge", size = Math.floor((ctx.width - 40 + 8 - 4 * 10) / 5);
    const past = List({ id: "past", spacing: 0 },
      Header({ height: 32 }, t("Domande recenti", 17, "semibold", { ...LEFT, minScale: 0.8 })),
      s.past.map((p, i) => Link(talk(p), VStack({ align: "leading", spacing: 4, height: 56, ...LEFT, id: "q" + i },
        t(p.q, 13, "semibold", { ...LEFT, lineLimit: 2 }), second(THEMES[p.th][0], 13, LEFT)))));
    return VStack({ ...root, align: "leading", spacing: 0 },
      HStack({ spacing: 10, margin: { top: -4, horizontal: -4 } }, THEMES.map((_, i) => lamp(i, i === s.th, size, 28))),
      Spacer({ minLength: 16, maxHeight: 16 }),
      second(name, 15),
      t(q.q, 20, "bold", { lineLimit: 3, height: 76, ...LEFT, frameAlign: "topLeading", padding: { top: 4 }, accentable: true }),
      Spacer({ minLength: 8, maxHeight: 8 }),
      second(q.lens, 15, { lineLimit: 3, height: 60, ...LEFT, frameAlign: "topLeading" }),
      xl ? (s.past.length ? VStack({ ...FULL, padding: { top: 12 } }, past) : VStack({ ...FULL, align: "leading", spacing: 6, padding: { top: 16 } }, t("Domande recenti", 17, "semibold"), second("Le domande passate restano qui", 15))) : Spacer({ minLength: 12 }),
      HStack({ spacing: 8, margin: { horizontal: -4, bottom: -4 }, padding: { top: xl ? 12 : 0 } }, ask(WIDE), go(talk(q), "Parliamone")));
  },
};
