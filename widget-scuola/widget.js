const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o }), pill = (label, color, { icon, font = 15, ...o }) => HStack({ spacing: 6, clip: "capsule", ...o }, icon ? Icon(icon, { font: 17, weight: "semibold", color }) : null, t(label, font, "semibold", { color, padding: { trailing: icon ? 4 : 0 } }));
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    main: (label, action, args, o = {}) => Button({ action, args }, pill(label, ground, { height: 40, padding: { horizontal: 16 }, background: ink, ...o })),
    quiet: (label, action, args, o = {}) => Button({ action, args }, pill(label, ink, { height: 32, padding: { horizontal: 12 }, border: { color: { color: ink, opacity: 0.2 }, width: 1 }, ...o })),
    round: (icon, label, action, args, o = {}) => Button({ action, args }, Icon(icon, { label, font: 17, color: gray, width: 32, height: 32, ...o })),
    tile: (name, o = {}) => Icon(name, { font: 20, color: accent, width: 36, height: 36, background: well, cornerRadius: 12, ...o }),
    hero: (label, value, font = 34, o = {}) => VStack({ align: "leading", spacing: 2 }, t(label, 15, "regular", { color: gray }), t(value, font, "bold", { contentTransition: "numericText", accentable: true, ...o })),
    pair: (title, line, font = 15, o = {}) => VStack({ align: "leading", spacing: font > 13 ? 6 : 4, maxWidth: "infinity", frameAlign: "leading" }, t(title, font, "semibold", o), line ? t(line, font, "regular", { color: gray, ...o }) : null),
    chip: (value, font = 15, o = {}) => t(value, font, "bold", { color: ground, background: accent, cornerRadius: 10, height: 36, padding: { horizontal: 8 }, ...o }),
    box: (o, ...kids) => VStack({ align: "leading", spacing: 6, padding: 12, background: well, cornerRadius: 16, ...o }, kids),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };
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

const P = (light, dark) => ({ light, dark }), LEFT = { maxWidth: "infinity", frameAlign: "leading" }, WIDE = { maxWidth: "infinity" };
const { t, second, main, quiet, box, root, ink, accent, ground } = system({ ground: P("#E0C8FE", "#2E1C41"), well: P("#D5B2FF", "#3F2956"), ink: P("#261736", "#F5EEFF"), gray: P("#261736BF", "#F5EEFFB8"), accent: P("#5D258B", "#D7B6FF"), muted: P("#261736B8", "#F5EEFF9E") });

const COURSES = [
  { b: "Modellaz.", s: "Mod", m: "Modellazione e fabbricazione", n: "Tecnico Modellazione e Fabbricazione Digitale", y: ["Materia e calore", "Ambiente ed ecologia", "Chimica dei materiali"] },
  { b: "Acconc.", s: "Acc", m: "Benessere, acconciatura", n: "Operatore del Benessere, Acconciatura", y: ["Ambiente", "Cellula e chimica del colore", "Corpo umano, tessuti e capello"] },
  { b: "OSI", s: "OSI", m: "Servizi di impresa (OSI)", n: "Operatore ai Servizi di Impresa", y: ["Ambiente", "Corpo umano ed ergonomia", "Basi scientifiche della sostenibilità"] },
  { b: "Elettrico", s: "Ele", m: "Operatore elettrico", n: "Operatore e Tecnico Elettrico", y: ["Materia ed energia", "Elettricità e magnetismo", "Sicurezza elettrica e corpo umano"] },
];
const KINDS = [["Esercizi", "esercitazione", "pencil-simple"], ["Coppie", "ripasso a coppie", "users"], ["Gruppo", "attività di gruppo", "users-three"], ["Verifica", "verifica da due ore", "exam"], ["Lampo", "Ripasso lampo", "lightning"]];
const RULES = ["Almeno 10 voci per esercizio", "Spazi da completare", "Punteggio in 100 punti", "Scheda studente e chiave docente"];

const matches = s => !!s.task && s.task.c === s.c && s.task.y === s.y && s.task.k === s.k;
const ask = (c, y, k, title) => "https://claude.ai/new?q=" + encodeURIComponent("Scheda: " + KINDS[k][1] + (title ? " \"" + title + "\"" : "") + " su " + COURSES[c].y[y] + ", Scienze, " + (y + 1) + "° anno " + COURSES[c].n + ". Solito layout CIOFS: scheda studente e chiave docente.");
const go = (url, label, o = {}) => Link(url, HStack({ spacing: 6, height: 32, padding: { horizontal: 12 }, border: { color: { color: ink, opacity: 0.2 }, width: 1 }, clip: "capsule", ...o }, Icon("arrow-square-out", { font: 17, color: ink }), t(label, 15, "semibold", { padding: { trailing: 4 } })));

widget = {
  layout: 2,
  initialState: { c: 2, y: 1, k: 0, task: null, past: [], log: {} },
  actions: {
    course(ctx) { ctx.state.c = (ctx.state.c + 1) % COURSES.length; },
    year(ctx) { ctx.state.y = (ctx.state.y + 1) % 3; },
    pick(ctx) { const s = ctx.state; s.y = (s.y + 1) % 3; if (s.y === 0) s.c = (s.c + 1) % COURSES.length; },
    kind(ctx) { ctx.state.k = (ctx.state.k + 1) % KINDS.length; },
    async make(ctx) {
      const s = ctx.state, C = COURSES[s.c], seen = s.past.filter(p => p.c === s.c && p.y === s.y).map(p => p.title).slice(0, 4);
      const raw = await claude.ask("Prepara la traccia di una " + KINDS[s.k][1] + " di Scienze per allievi IeFP (14-17 anni) del " + (s.y + 1) + "° anno, corso " + C.n + ". Tema dell'anno: " + C.y[s.y] + ". Scegli un sottoargomento preciso" + (seen.length ? ", diverso da: " + seen.join("; ") : "") + ". Metodo: dal fenomeno che conoscono per esperienza al meccanismo, causa ed effetto espliciti, nessuna scelta multipla. Rispondi solo con JSON: {\"titolo\": \"max 40 caratteri\", \"passi\": [\"4 voci, ognuna max 30 caratteri\"]}",
        { system: "Sei un assistente didattico per un formatore. Rispondi in italiano, solo con il JSON richiesto.", maxTokens: 400 });
      let title = "", steps = [];
      try { const j = JSON.parse(String(raw).match(/\{[\s\S]*\}/)[0]); title = String(j.titolo || ""); steps = (Array.isArray(j.passi) ? j.passi : []).map(String); }
      catch (e) { const lines = String(raw).split("\n").map(l => l.replace(/^[-*\d.\s]+/, "").trim()).filter(Boolean); title = lines[0] || ""; steps = lines.slice(1); }
      if (!title) throw new Error("empty reply");
      if (s.task) s.past = [s.task, ...s.past].slice(0, 8);
      s.task = { title: title.slice(0, 60), steps: steps.slice(0, 4).map(x => x.slice(0, 60)), c: s.c, y: s.y, k: s.k };
      const d = dayOf(ctx.now, ctx.timeZone); s.log[d] = (s.log[d] || 0) + 1;
      for (const key of Object.keys(s.log)) if (+key < d - 30) delete s.log[key];
    },
  },
  leftOut: { small: ["course", "year", "kind", "pick"], medium: ["course", "year"], large: ["pick"] },
  render(ctx) {
    const f = ctx.family, s = ctx.state, C = COURSES[s.c], K = KINDS[s.k], has = matches(s);
    const title = has ? s.task.title : C.y[s.y], lines = has ? s.task.steps : RULES, url = ask(s.c, s.y, s.k, has ? s.task.title : "");
    const col = { ...root, align: "leading", spacing: 0 };
    const tag = (font, width) => Button({ action: "kind" }, HStack({ spacing: 6, height: 32, width, padding: { horizontal: 10 }, background: accent, clip: "capsule" }, Icon(K[2], { font: 17, color: ground, style: "fill" }), t(K[0], font, "semibold", { color: ground, ...LEFT })));
    const course = (font, width) => quiet(C.b, "course", undefined, { font, width });
    const year = (font, width) => quiet((s.y + 1) + "° anno", "year", undefined, { font, width });
    const make = (o = {}) => main("Crea", "make", undefined, { icon: "sparkle", ...o });
    const out = { horizontal: -4, bottom: -4 };
    if (f === "small") return VStack(col,
      HStack({ spacing: 8, height: 36, align: "top" },
        VStack({ align: "leading", spacing: 4, ...LEFT }, second((s.y + 1) + "° " + C.b, 13), second(K[0], 13)),
        Button({ action: "make" }, Icon("sparkle", { label: "Crea traccia", font: 17, weight: "semibold", color: ground, width: 36, height: 36, background: ink, clip: "circle", margin: { top: -4, trailing: -4 } }))),
      Spacer({ minLength: 4 }),
      t(title, 15, "bold", { lineLimit: 4, ...LEFT, accentable: true }));
    if (f === "medium") return HStack({ ...root, spacing: 12, align: "top" },
      VStack({ spacing: 8, width: 100, margin: { leading: -4, top: -4, bottom: -4 } },
        Button({ action: "kind" }, VStack({ spacing: 6, width: 100, height: 82, background: accent, cornerRadius: 16 }, Icon(K[2], { font: 40, color: ground, style: "fill" }), t(K[0], 13, "semibold", { color: ground }))),
        quiet((s.y + 1) + "° " + C.s, "pick", undefined, { font: 13, width: 100 })),
      VStack({ align: "leading", spacing: 0, ...FULL },
        t(title, 20, "bold", { lineLimit: 3, minScale: 0.85, ...LEFT, accentable: true }),
        Spacer({ minLength: 8 }),
        HStack({ spacing: 8, margin: { trailing: -4, bottom: -4 } }, make({ ...WIDE }),
          Link(url, Icon("arrow-square-out", { label: "Sviluppa in Claude", font: 17, color: ink, width: 40, height: 40, border: { color: { color: ink, opacity: 0.2 }, width: 1 }, clip: "circle" })))));
    const xl = f === "extraLarge";
    const steps = box({ spacing: 8, ...LEFT, margin: { horizontal: -4 }, padding: { horizontal: 16, vertical: 12 } },
      lines.map((l, i) => HStack({ spacing: 8, align: "top" }, t(String(i + 1), 13, "bold", { color: accent, width: 12 }), t(l, 13, "regular", { lineLimit: 2, ...LEFT }))));
    const recent = List({ id: "past", spacing: 0 },
      Header({ height: 32 }, t("Ultime tracce", 17, "semibold", { ...LEFT, minScale: 0.8 })),
      s.past.map((p, i) => Link(ask(p.c, p.y, p.k, p.title), VStack({ align: "leading", spacing: 4, height: 56, ...LEFT, id: "p" + i },
        t(p.title, 13, "semibold", { ...LEFT, lineLimit: 2 }), second((p.y + 1) + "° " + COURSES[p.c].b + " · " + KINDS[p.k][0], 13, LEFT)))));
    return VStack(col,
      HStack({ spacing: 8, margin: { top: -4, leading: -4 }, ...LEFT }, course(13, 88), year(13, 76), tag(13, 112)),
      Spacer({ minLength: 12, maxHeight: 12 }),
      second("Scienze · " + C.m, 15, LEFT),
      t(title, 20, "bold", { lineLimit: 2, height: 52, ...LEFT, frameAlign: "topLeading", accentable: true }),
      Spacer({ minLength: 12, maxHeight: 12 }),
      steps,
      xl ? (s.past.length ? VStack({ ...FULL, padding: { top: 12 } }, recent) : VStack({ ...FULL, align: "leading", spacing: 6, padding: { top: 16 } }, t("Ultime tracce", 17, "semibold"), second("Le tracce create restano qui", 15))) : Spacer({ minLength: 12 }),
      HStack({ spacing: 8, margin: out, padding: { top: xl ? 12 : 0 } }, make({ ...WIDE }), go(url, "Sviluppa")));
  },
};
