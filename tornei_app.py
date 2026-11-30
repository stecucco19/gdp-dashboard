"""Generatore di calendari per tornei di calcio.

Avvio:  streamlit run tornei_app.py
"""

import html
import json
from datetime import date, datetime, time

import altair as alt
import pandas as pd
import streamlit as st

from tornei import motore as m

st.set_page_config(page_title="Generatore Tornei", page_icon="⚽", layout="wide")

GIORNI = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]
FORMATI = {
    "Gironi + fase finale": "gironi",
    "Girone unico (tutti contro tutti)": "girone_unico",
    "Eliminazione diretta": "eliminazione",
}
CAMPI_DEFAULT = pd.DataFrame(
    [
        {"nome": "Campo 1", "tipo": "Sintetico a 7", "apertura": time(9, 0), "chiusura": time(19, 0), "gironi": True, "finali": True},
        {"nome": "Campo 2", "tipo": "Sintetico a 7", "apertura": time(9, 0), "chiusura": time(19, 0), "gironi": True, "finali": True},
    ]
)
SQUADRE_DEFAULT = "\n".join(
    ["PSG", "Aquile", "Leoni", "Falchi", "Tigri", "Lupi", "Orsi", "Pantere", "Squali", "Volpi", "Grifoni", "Draghi"]
)

ss = st.session_state
ss.setdefault("torneo", None)  # dict: impostazioni, campi, squadre, gironi, partite
ss.setdefault("risultati", {})


# ------------------------------------------------------------------ utilità
def fmt_ora(t: datetime | None, con_giorno: bool) -> str:
    if t is None:
        return ""
    return f"{GIORNI[t.weekday()]} {t:%d/%m} {t:%H:%M}" if con_giorno else f"{t:%H:%M}"


def nome(rif: dict) -> str:
    t = ss.torneo
    risolto = m.risolvi(rif, t["gironi"], t["partite"], ss.risultati)
    return risolto if risolto else m.etichetta(rif)


def piu_giorni() -> bool:
    return len({p["inizio"].date() for p in ss.torneo["partite"]}) > 1


def tabella_calendario(partite: list[dict]) -> pd.DataFrame:
    g = piu_giorni()
    righe = []
    for p in partite:
        r = ss.risultati.get(p["id"], {})
        punteggio = ""
        if m._risultato(ss.risultati, p["id"]):
            punteggio = f"{int(r['gc'])} - {int(r['go'])}"
            if m.vincitore(p["id"], ss.risultati) and r["gc"] == r["go"]:
                punteggio += f" ({int(r['rc'])}-{int(r['ro'])} rig.)"
        righe.append({"Ora": fmt_ora(p["inizio"], g), "Fine": fmt_ora(p["fine"], False), "Campo": p["campo"],
                      "Fase": p["fase"], "N°": p["id"], "Squadra 1": nome(p["casa"]),
                      "Squadra 2": nome(p["ospite"]), "Risultato": punteggio})
    return pd.DataFrame(righe)


def campi_da_df(df: pd.DataFrame) -> list[m.Campo]:
    campi = []
    for _, r in df.dropna(subset=["nome"]).iterrows():
        if not str(r["nome"]).strip():
            continue
        campi.append(m.Campo(str(r["nome"]).strip(), str(r.get("tipo") or ""),
                             r["apertura"] or time(9), r["chiusura"] or time(19),
                             bool(r["gironi"]), bool(r["finali"])))
    return campi


def esporta_html() -> str:
    t = ss.torneo
    parti = [f"<h1>{html.escape(t['nome'])}</h1>"]
    df = tabella_calendario(t["partite"])
    for campo, sotto in df.groupby("Campo", sort=False):
        parti.append(f"<h2>{html.escape(str(campo))}</h2>")
        parti.append(sotto.drop(columns=["Campo"]).to_html(index=False, escape=True))
    for g, sq in t["gironi"].items():
        cl = m.classifica(sq, [p for p in t["partite"] if p["girone"] == g], ss.risultati)
        parti.append(f"<h2>Classifica Girone {g}</h2>")
        parti.append(pd.DataFrame(cl)[["Pos", "Squadra", "Pt", "G", "V", "N", "P", "GF", "GS", "DR"]].to_html(index=False))
    stile = ("<style>body{font-family:system-ui,sans-serif;margin:24px}table{border-collapse:collapse;"
             "width:100%;margin-bottom:18px}th,td{border:1px solid #ccc;padding:4px 8px;text-align:left;"
             "font-size:13px}th{background:#eef}h2{page-break-after:avoid}</style>")
    return f"<!doctype html><html><head><meta charset='utf-8'>{stile}</head><body>{''.join(parti)}</body></html>"


# --------------------------------------------------------------------- UI
st.title("⚽ Generatore calendari tornei")
st.caption("Inserisci squadre, tempi di gioco e campi: l'app crea incroci, orari, classifiche e tabellone delle fasi finali.")

tab_imp, tab_cal, tab_ris, tab_tab, tab_file = st.tabs(
    ["⚙️ Programmazione", "📅 Calendario", "📊 Risultati e classifiche", "🏆 Tabellone fasi finali", "💾 Salva / Carica"]
)

# ----------------------------------------------------------- programmazione
with tab_imp:
    c1, c2 = st.columns([1, 1.4])
    with c1:
        st.subheader("Squadre")
        nome_torneo = st.text_input("Nome torneo", "Torneo PSG")
        testo_squadre = st.text_area(
            "Una squadra per riga", SQUADRE_DEFAULT, height=280,
            help="L'ordine conta: le prime squadre sono le teste di serie e finiscono in gironi diversi.",
        )
        squadre = [s.strip() for s in testo_squadre.splitlines() if s.strip()]
        mescola = st.checkbox("Sorteggio casuale (ignora l'ordine)")
        seme = st.number_input("N° sorteggio", 1, 9999, 1, disabled=not mescola,
                               help="Lo stesso numero ripete lo stesso sorteggio.")
        st.caption(f"{len(squadre)} squadre")

    with c2:
        st.subheader("Formula")
        formato_lbl = st.radio("Formato", list(FORMATI), horizontal=True)
        formato = FORMATI[formato_lbl]
        f1, f2, f3, f4 = st.columns(4)
        num_gironi = f1.number_input("N° gironi", 1, 16, 3 if len(squadre) >= 9 else 2,
                                     disabled=formato != "gironi")
        qualificate = f2.number_input(
            "Qualificate per girone", 0, 16, 2 if formato == "gironi" else 4, disabled=formato == "eliminazione",
            help="0 = nessuna fase finale. Se il totale non è una potenza di 2, le migliori saltano il primo turno.",
        )
        terzo = f3.checkbox("Finale 3°/4° posto", True)
        finale_ultima = f4.checkbox("Finale come ultima partita", True, disabled=not terzo)

        st.subheader("Tempi di gioco")
        t1, t2, t3 = st.columns(3)
        n_tempi = t1.selectbox("Tempi", [1, 2], index=1)
        min_tempo = t2.number_input("Minuti per tempo", 1, 60, 10)
        intervallo = t3.number_input("Intervallo (min)", 0, 30, 2, disabled=n_tempi == 1)
        durata_gironi = n_tempi * min_tempo + (intervallo if n_tempi == 2 else 0)
        diversa = st.checkbox("Fasi finali con durata diversa")
        durata_finali = durata_gironi
        if diversa:
            d1, d2 = st.columns(2)
            min_finali = d1.number_input("Minuti per tempo (fasi finali)", 1, 60, 15)
            durata_finali = n_tempi * min_finali + (intervallo if n_tempi == 2 else 0)
        p1, p2 = st.columns(2)
        pausa = p1.number_input("Pausa tra partite sullo stesso campo (min)", m.PAUSA_MINIMA, 60, 10,
                                help="Cambio squadre, riscaldamento, arbitro. Minimo 10 minuti.")
        riposo = p2.number_input("Riposo minimo di una squadra tra due gare (min)", m.PAUSA_MINIMA, 180, 10)
        st.caption(f"Durata di ogni partita: **{durata_gironi} min** nei gironi, **{durata_finali} min** nelle fasi finali.")

    st.subheader("Campi")
    data_inizio = st.date_input("Primo giorno del torneo", date.today(), format="DD/MM/YYYY")
    df_campi = st.data_editor(
        CAMPI_DEFAULT, num_rows="dynamic", width="stretch", key="editor_campi",
        column_config={
            "nome": st.column_config.TextColumn("Nome campo", required=True),
            "tipo": st.column_config.TextColumn("Caratteristiche", help="es. erba naturale a 11, sintetico a 5…"),
            "apertura": st.column_config.TimeColumn("Disponibile dalle", format="HH:mm", step=300),
            "chiusura": st.column_config.TimeColumn("Fino alle", format="HH:mm", step=300),
            "gironi": st.column_config.CheckboxColumn("Gironi"),
            "finali": st.column_config.CheckboxColumn("Fasi finali", help="Es. riserva il campo centrale alle finali."),
        },
    )
    st.caption("Se le partite non stanno in un giorno, il calendario continua il giorno dopo agli stessi orari.")

    if st.button("🗓️ Genera calendario", type="primary"):
        imp = m.Impostazioni(
            data_inizio=data_inizio, formato=formato, num_gironi=int(num_gironi),
            qualificate_per_girone=int(qualificate), finale_terzo_posto=terzo, finale_per_ultima=finale_ultima,
            durata_gironi=int(durata_gironi), durata_finali=int(durata_finali),
            pausa_campo=int(pausa), riposo_squadra=int(riposo), mescola=mescola, seme=int(seme),
        )
        try:
            campi = campi_da_df(df_campi)
            gironi, partite = m.genera_torneo(squadre, imp)
            partite = m.pianifica(partite, campi, imp)
            problemi = m.verifica(partite, imp)
        except ValueError as e:
            st.error(str(e))
        else:
            ss.torneo = {"nome": nome_torneo, "impostazioni": imp, "campi": campi, "squadre": squadre,
                         "gironi": gironi, "partite": partite}
            ss.risultati = {}
            if problemi:
                st.error("Calendario con violazioni:\n\n" + "\n".join(f"- {x}" for x in problemi))
            else:
                ultima = max(p["fine"] for p in partite)
                st.success(
                    f"Calendario creato: **{len(partite)} partite**, dalle "
                    f"{min(p['inizio'] for p in partite):%H:%M} alle {ultima:%H:%M}"
                    f"{' del ' + ultima.strftime('%d/%m') if ultima.date() != data_inizio else ''}. "
                    f"Vincoli verificati: pausa ≥ {pausa}′ sui campi, riposo ≥ {riposo}′ per squadra. "
                    "Apri la scheda **Calendario**."
                )

    if ss.torneo and ss.torneo["gironi"]:
        st.subheader("Composizione gironi")
        cols = st.columns(min(len(ss.torneo["gironi"]), 6))
        for i, (g, sq) in enumerate(ss.torneo["gironi"].items()):
            cols[i % len(cols)].markdown(f"**Girone {g}**\n\n" + "\n".join(f"- {s}" for s in sq))

# --------------------------------------------------------------- calendario
with tab_cal:
    if not ss.torneo:
        st.info("Genera prima il calendario nella scheda Programmazione.")
    else:
        t = ss.torneo
        partite = t["partite"]
        f1, f2, f3 = st.columns(3)
        filtro_campo = f1.multiselect("Campo", [c.nome for c in t["campi"]])
        filtro_fase = f2.multiselect("Fase", list(dict.fromkeys(p["fase"] for p in partite)))
        filtro_sq = f3.selectbox("Programma di una squadra", ["Tutte"] + t["squadre"])

        sel = [p for p in partite
               if (not filtro_campo or p["campo"] in filtro_campo)
               and (not filtro_fase or p["fase"] in filtro_fase)
               and (filtro_sq == "Tutte" or filtro_sq in (nome(p["casa"]), nome(p["ospite"])))]
        if filtro_sq != "Tutte":
            st.caption("Le gare delle fasi finali compaiono qui quando la squadra si è qualificata (dopo i risultati).")
        st.dataframe(tabella_calendario(sel), hide_index=True, width="stretch",
                     height=min(38 + 35 * len(sel), 640))

        st.subheader("Occupazione dei campi")
        giorni = sorted({p["inizio"].date() for p in partite})
        giorno = st.selectbox("Giorno", giorni, format_func=lambda d: f"{GIORNI[d.weekday()]} {d:%d/%m/%Y}") \
            if len(giorni) > 1 else giorni[0]
        gantt = pd.DataFrame([{"inizio": p["inizio"], "fine": p["fine"], "campo": p["campo"], "fase": p["fase"],
                               "id": p["id"], "partita": f"{nome(p['casa'])} – {nome(p['ospite'])}"}
                              for p in partite if p["inizio"].date() == giorno])
        base = alt.Chart(gantt).encode(
            x=alt.X("inizio:T", title=None, axis=alt.Axis(format="%H:%M")), x2="fine:T",
            y=alt.Y("campo:N", title=None))
        st.altair_chart(
            (base.mark_bar(cornerRadius=3).encode(
                color=alt.Color("fase:N", title="Fase"),
                tooltip=["id", "partita", "fase", alt.Tooltip("inizio:T", format="%H:%M"),
                         alt.Tooltip("fine:T", format="%H:%M")])
             + base.mark_text(color="white", dx=0, fontSize=10).encode(
                 x=alt.X("centro:T"), text="id")
             ).transform_calculate(centro="(datum.inizio + datum.fine) / 2")
            .properties(height=70 + 45 * gantt["campo"].nunique()),
            width="stretch",
        )

        d1, d2 = st.columns(2)
        d1.download_button("⬇️ Calendario CSV (Excel)", tabella_calendario(partite).to_csv(index=False, sep=";").encode("utf-8-sig"),
                           f"{t['nome']}.csv", "text/csv")
        d2.download_button("🖨️ Versione stampabile (HTML)", esporta_html().encode(), f"{t['nome']}.html", "text/html")

# ---------------------------------------------------- risultati e classifiche
with tab_ris:
    if not ss.torneo:
        st.info("Genera prima il calendario nella scheda Programmazione.")
    else:
        t = ss.torneo
        st.caption("Inserisci i gol: classifiche e tabellone si aggiornano da soli. Nelle fasi finali, "
                   "in caso di pareggio, indica i rigori.")

        def editor_risultati(lista: list[dict], chiave: str, rigori: bool) -> None:
            righe = []
            for p in lista:
                r = ss.risultati.get(p["id"], {})
                riga = {"N°": p["id"], "Ora": fmt_ora(p["inizio"], piu_giorni()), "Campo": p["campo"],
                        "Squadra 1": nome(p["casa"]), "Gol 1": r.get("gc"), "Gol 2": r.get("go"),
                        "Squadra 2": nome(p["ospite"])}
                if rigori:
                    riga |= {"Rig. 1": r.get("rc"), "Rig. 2": r.get("ro")}
                righe.append(riga)
            df = pd.DataFrame(righe)
            numeri = {c: st.column_config.NumberColumn(c, min_value=0, max_value=99, step=1, width="small")
                      for c in ("Gol 1", "Gol 2", "Rig. 1", "Rig. 2")}
            mod = st.data_editor(df, hide_index=True, width="stretch", key=chiave,
                                 disabled=["N°", "Ora", "Campo", "Squadra 1", "Squadra 2"], column_config=numeri)
            cambiato = False
            for _, r in mod.iterrows():
                nuovo = {"gc": r["Gol 1"], "go": r["Gol 2"]}
                if rigori:
                    nuovo |= {"rc": r["Rig. 1"], "ro": r["Rig. 2"]}
                nuovo = {k: (None if pd.isna(v) else int(v)) for k, v in nuovo.items()}
                if ss.risultati.get(r["N°"]) != nuovo:
                    ss.risultati[r["N°"]] = nuovo
                    cambiato = True
            if cambiato:
                st.rerun()

        for g, sq in t["gironi"].items():
            st.subheader(f"Girone {g}")
            pg = [p for p in t["partite"] if p["girone"] == g]
            a, b = st.columns([1.5, 1])
            with a:
                editor_risultati(pg, f"ris_{g}", rigori=False)
            with b:
                cl = pd.DataFrame(m.classifica(sq, pg, ss.risultati))[
                    ["Pos", "Squadra", "Pt", "G", "V", "N", "P", "GF", "GS", "DR"]]
                q = t["impostazioni"].qualificate_per_girone
                st.dataframe(
                    cl.style.apply(lambda r: ["background-color: rgba(42,157,143,.18)" if r["Pos"] <= q else ""] * len(r), axis=1),
                    hide_index=True, width="stretch")
                if m.girone_concluso(g, t["partite"], ss.risultati):
                    st.caption("✅ Girone concluso")
        if t["gironi"]:
            st.caption("Criteri di classifica: punti (3-1-0) → scontri diretti → differenza reti → gol fatti → sorteggio.")

        finali = [p for p in t["partite"] if not p["girone"]]
        if finali:
            st.subheader("Fasi finali")
            editor_risultati(sorted(finali, key=lambda p: p["inizio"]), "ris_finali", rigori=True)

# ----------------------------------------------------------------- tabellone
with tab_tab:
    if not ss.torneo or not [p for p in ss.torneo["partite"] if not p["girone"]]:
        st.info("Nessuna fase finale prevista: imposta le qualificate per girone o l'eliminazione diretta.")
    else:
        t = ss.torneo
        finali = [p for p in t["partite"] if not p["girone"]]
        fasi = sorted({(p["ordine_fase"], p["fase"]) for p in finali})
        g = piu_giorni()

        def riga(rif, gol, vince):
            n = html.escape(nome(rif))
            stile = "font-weight:700" if vince else ("opacity:.55" if rif["t"] != "squadra" and nome(rif) == m.etichetta(rif) else "")
            return (f"<div style='display:flex;justify-content:space-between;{stile}'>"
                    f"<span>{n}</span><span>{'' if gol is None else gol}</span></div>")

        colonne = st.columns(len(fasi))
        for col, (_, fase) in zip(colonne, fasi):
            with col:
                st.markdown(f"**{fase}**")
                for p in sorted([x for x in finali if x["fase"] == fase], key=lambda x: x["id"]):
                    r = ss.risultati.get(p["id"], {})
                    v = m.vincitore(p["id"], ss.risultati)
                    rig = f" · rig. {r['rc']}-{r['ro']}" if v and r.get("gc") == r.get("go") else ""
                    st.markdown(
                        "<div style='border:1px solid rgba(128,128,128,.35);border-radius:8px;padding:8px 10px;"
                        "margin-bottom:12px'>"
                        f"<div style='font-size:12px;opacity:.7'>{p['id']} · {fmt_ora(p['inizio'], g)} · "
                        f"{html.escape(p['campo'])}{rig}</div>"
                        f"{riga(p['casa'], r.get('gc'), v == 'casa')}{riga(p['ospite'], r.get('go'), v == 'ospite')}"
                        "</div>",
                        unsafe_allow_html=True,
                    )
        campione = m.risolvi({"t": "vinc", "id": "F"}, t["gironi"], t["partite"], ss.risultati) \
            if any(p["id"] == "F" for p in finali) else None
        if campione:
            st.success(f"🏆 Vincitore del torneo: **{campione}**")

# -------------------------------------------------------------- salva/carica
with tab_file:
    st.subheader("Salva il torneo")
    if ss.torneo:
        t = ss.torneo
        dati = m.a_json({
            "nome": t["nome"], "impostazioni": vars(t["impostazioni"]),
            "campi": [vars(c) for c in t["campi"]], "squadre": t["squadre"], "gironi": t["gironi"],
            "partite": t["partite"], "risultati": ss.risultati,
        })
        st.download_button("💾 Scarica file torneo (.json)", json.dumps(dati, ensure_ascii=False, indent=1).encode(),
                           f"{t['nome']}.json", "application/json")
        st.caption("Contiene calendario e risultati: ricaricalo per riprendere da dove eri.")
    else:
        st.info("Nessun torneo da salvare.")

    st.subheader("Carica un torneo")
    file = st.file_uploader("File .json salvato in precedenza", type="json")
    if file is not None and st.button("Apri torneo"):
        d = json.load(file)
        imp = d["impostazioni"]
        imp["data_inizio"] = date.fromisoformat(imp["data_inizio"])
        campi = [m.Campo(**{**c, "apertura": time.fromisoformat(c["apertura"]),
                            "chiusura": time.fromisoformat(c["chiusura"])}) for c in d["campi"]]
        ss.torneo = {"nome": d["nome"], "impostazioni": m.Impostazioni(**imp), "campi": campi,
                     "squadre": d["squadre"], "gironi": d["gironi"], "partite": m.partite_da_json(d["partite"])}
        ss.risultati = d.get("risultati", {})
        st.success(f"Torneo «{d['nome']}» caricato.")
        st.rerun()
