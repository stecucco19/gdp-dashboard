"""Piano di Risparmio & Accumulo: budget, obiettivi, PAC e diario versamenti.

Avvio:  streamlit run streamlit_app.py
"""

from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from risparmio import calcoli as c

st.set_page_config(page_title="Piano di Accumulo", page_icon="🌱", layout="wide")

CARTELLA_DATI = Path(__file__).parent / "data"
FILE_VERSAMENTI = CARTELLA_DATI / "versamenti.csv"
FILE_OBIETTIVI = CARTELLA_DATI / "obiettivi.csv"
CASSETTI = ["Fondo emergenza", "Liquidità per obiettivi", "PAC investimento"]


def euro(x: float) -> str:
    return f"€ {x:,.0f}".replace(",", ".")


def euro2(x: float) -> str:
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {s}"


# --------------------------------------------------------------------------- dati
def carica_versamenti() -> pd.DataFrame:
    if FILE_VERSAMENTI.exists():
        df = pd.read_csv(FILE_VERSAMENTI, parse_dates=["data"])
    else:
        df = pd.DataFrame(columns=["data", "importo", "cassetto", "nota"])
    df["data"] = pd.to_datetime(df["data"])
    df["importo"] = pd.to_numeric(df["importo"], errors="coerce").fillna(0.0)
    return df


def salva_versamenti(df: pd.DataFrame) -> None:
    CARTELLA_DATI.mkdir(exist_ok=True)
    df.sort_values("data").to_csv(FILE_VERSAMENTI, index=False, date_format="%Y-%m-%d")


def carica_obiettivi() -> pd.DataFrame:
    if FILE_OBIETTIVI.exists():
        df = pd.read_csv(FILE_OBIETTIVI, parse_dates=["scadenza"])
    else:
        df = pd.DataFrame(
            {
                "obiettivo": ["Viaggio", "Corso di formazione", "Nuova bici"],
                "importo": [1500.0, 800.0, 1200.0],
                "scadenza": pd.to_datetime(["2027-07-01", "2027-03-01", "2027-10-01"]),
                "accantonato": [200.0, 0.0, 100.0],
            }
        )
    df["scadenza"] = pd.to_datetime(df["scadenza"]).dt.date
    return df


# ----------------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("🧾 Il tuo mese")
    entrate = st.number_input("Entrate nette mensili", 0.0, 100_000.0, 1800.0, 50.0)
    spese_fisse = st.number_input(
        "Spese fisse (affitto, bollette, abbonamenti…)", 0.0, 100_000.0, 850.0, 25.0
    )
    spese_variabili = st.number_input(
        "Spese variabili (spesa, uscite, svago…)", 0.0, 100_000.0, 500.0, 25.0
    )
    st.divider()
    st.header("🛟 Cuscinetto")
    mesi_copertura = st.slider("Mesi di spese da coprire", 3, 12, 6)
    fondo_attuale = st.number_input("Quanto hai già da parte (liquido)", 0.0, 1_000_000.0, 1000.0, 100.0)

capacita = c.capacita_di_risparmio(entrate, spese_fisse, spese_variabili)
obiettivo_emergenza = c.fondo_emergenza(spese_fisse + spese_variabili * 0.6, mesi_copertura)

st.title("🌱 Piano di Risparmio & Accumulo")
st.caption(
    "Un sistema a cassetti: **flusso** (budget) → **cuscinetto** (emergenza) → "
    "**obiettivi** a breve → **accumulo** a lungo termine. Tu esegui i movimenti su Satispay, "
    "l'app ti dice quanto, dove e tiene traccia."
)

tab_budget, tab_obiettivi, tab_pac, tab_diario, tab_satispay = st.tabs(
    ["🧭 Budget", "🎯 Obiettivi", "📈 Simulatore PAC", "📒 Diario versamenti", "🟥 Satispay: come farlo"]
)

# ------------------------------------------------------------------------ budget
with tab_budget:
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Capacità di risparmio / mese", euro(capacita))
    k2.metric("Tasso di risparmio", f"{(capacita / entrate * 100) if entrate else 0:.0f}%")
    k3.metric("Fondo emergenza obiettivo", euro(obiettivo_emergenza))
    k4.metric(
        "Fondo emergenza completato",
        f"{min(fondo_attuale / obiettivo_emergenza * 100, 100) if obiettivo_emergenza else 100:.0f}%",
    )

    if capacita <= 0:
        st.error(
            "Le uscite superano le entrate: prima di investire serve riequilibrare il flusso. "
            "Parti dalle spese variabili, sono quelle con più margine."
        )
    else:
        st.subheader("Dove va il risparmio di questo mese")
        quota_pac = st.slider(
            "Dopo aver completato il fondo emergenza, quota del risparmio da investire nel PAC",
            0.0, 1.0, 0.7, 0.05, format="%.2f",
        )
        rip = c.ripartizione_mensile(capacita, fondo_attuale, obiettivo_emergenza, quota_pac)
        cols = st.columns(3)
        for col, (nome, val) in zip(cols, rip.items()):
            col.metric(nome, euro2(val))
        mancante = max(obiettivo_emergenza - fondo_attuale, 0)
        if mancante > 0 and rip["Fondo emergenza"] > 0:
            mesi = -(-mancante // rip["Fondo emergenza"])
            st.info(
                f"Al ritmo attuale completi il fondo emergenza in circa **{int(mesi)} mesi**. "
                "Intanto una piccola quota va già al PAC: conta di più far partire l'abitudine "
                "che la cifra iniziale."
            )

    st.subheader("Confronto con la regola 50/30/20")
    st.caption("50% bisogni · 30% desideri · 20% risparmio: un punto di riferimento, non un dogma.")
    confronto = pd.DataFrame(
        {
            "voce": ["Bisogni (fisse)", "Desideri (variabili)", "Risparmio"] * 2,
            "tipo": ["Tu"] * 3 + ["50/30/20"] * 3,
            "importo": [spese_fisse, spese_variabili, max(capacita, 0),
                        entrate * 0.5, entrate * 0.3, entrate * 0.2],
        }
    )
    st.altair_chart(
        alt.Chart(confronto)
        .mark_bar()
        .encode(
            x=alt.X("importo:Q", title="€ / mese"),
            y=alt.Y("tipo:N", title=None),
            color=alt.Color("voce:N", title=None, sort=["Bisogni (fisse)", "Desideri (variabili)", "Risparmio"]),
            tooltip=["voce", "tipo", alt.Tooltip("importo:Q", format=",.0f")],
        )
        .properties(height=140),
        width="stretch",
    )

# --------------------------------------------------------------------- obiettivi
with tab_obiettivi:
    st.subheader("Obiettivi a breve e medio termine")
    st.caption(
        "Per orizzonti sotto i 3 anni conviene liquidità remunerata, non investimenti azionari: "
        "il tempo è troppo poco per assorbire un eventuale calo."
    )
    if "obiettivi" not in st.session_state:
        st.session_state.obiettivi = carica_obiettivi()

    tasso_obiettivi = st.number_input(
        "Rendimento annuo ipotizzato sulla liquidità remunerata (%)", 0.0, 10.0, 2.0, 0.25
    ) / 100

    modificati = st.data_editor(
        st.session_state.obiettivi,
        num_rows="dynamic",
        width="stretch",
        column_config={
            "obiettivo": st.column_config.TextColumn("Obiettivo", required=True),
            "importo": st.column_config.NumberColumn("Importo €", min_value=0, step=50, format="%.0f"),
            "scadenza": st.column_config.DateColumn("Scadenza", format="DD/MM/YYYY"),
            "accantonato": st.column_config.NumberColumn("Già accantonato €", min_value=0, step=50, format="%.0f"),
        },
        key="editor_obiettivi",
    )
    if st.button("💾 Salva obiettivi"):
        st.session_state.obiettivi = modificati
        CARTELLA_DATI.mkdir(exist_ok=True)
        modificati.to_csv(FILE_OBIETTIVI, index=False)
        st.success("Obiettivi salvati.")

    oggi = date.today()
    righe = []
    for _, r in modificati.dropna(subset=["importo", "scadenza"]).iterrows():
        scad = pd.Timestamp(r["scadenza"]).date()
        mesi = max((scad.year - oggi.year) * 12 + scad.month - oggi.month, 0)
        acc = float(r["accantonato"]) if pd.notna(r["accantonato"]) else 0.0
        imp = float(r["importo"])
        rata = c.rata_per_obiettivo(imp, mesi, tasso_obiettivi, acc)
        righe.append({"Obiettivo": r["obiettivo"], "Mesi rimasti": mesi, "Rata mensile": rata,
                      "Avanzamento": min(acc / imp, 1.0) if imp else 0.0})
    if righe:
        piano = pd.DataFrame(righe)
        st.dataframe(
            piano,
            width="stretch",
            hide_index=True,
            column_config={
                "Rata mensile": st.column_config.NumberColumn(format="€ %.2f"),
                "Avanzamento": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.0f%%"),
            },
        )
        totale_rate = piano["Rata mensile"].sum()
        disponibile = c.ripartizione_mensile(capacita, fondo_attuale, obiettivo_emergenza)["Liquidità per obiettivi"]
        st.metric("Totale rate obiettivi / mese", euro2(totale_rate))
        if capacita > 0 and totale_rate > capacita:
            st.warning(
                "Gli obiettivi richiedono più della tua capacità di risparmio: allunga una scadenza, "
                "riduci un importo o scegli quale viene prima."
            )
        elif disponibile and totale_rate > disponibile:
            st.info(
                f"Il cassetto 'Liquidità per obiettivi' oggi vale {euro2(disponibile)}/mese: "
                "per coprire le rate puoi ridurre temporaneamente la quota PAC."
            )

# --------------------------------------------------------------------------- PAC
with tab_pac:
    st.subheader("Simulatore Piano di Accumulo")
    sx, dx = st.columns([1, 2])
    with sx:
        nome_profilo = st.selectbox("Profilo di rischio", list(c.PROFILI), index=2)
        prof = c.PROFILI[nome_profilo]
        st.caption(prof.descrizione)
        suggerito = c.ripartizione_mensile(capacita, fondo_attuale, obiettivo_emergenza)["PAC investimento"]
        rata = st.number_input("Versamento mensile €", 0.0, 50_000.0, float(round(max(suggerito, 50), 0)), 10.0)
        arrot = st.checkbox("Aggiungi arrotondamenti dei pagamenti")
        if arrot:
            n_pag = st.slider("Pagamenti al mese con l'app", 0, 150, 40)
            extra = c.stima_arrotondamenti(n_pag)
            st.caption(f"≈ {euro2(extra)} in più al mese, quasi senza accorgersene.")
            rata += extra
        iniziale = st.number_input("Capitale iniziale €", 0.0, 1_000_000.0, 0.0, 100.0)
        anni = st.slider("Durata (anni)", 1, 40, 15)
        aumento = st.slider("Aumento annuo del versamento (%)", 0.0, 10.0, 0.0, 0.5) / 100
        with st.expander("Ipotesi (modificabili)"):
            rend = st.slider("Rendimento atteso annuo lordo (%)", 0.0, 12.0, prof.rendimento_atteso * 100, 0.25) / 100
            vol = st.slider("Volatilità annua (%)", 0.0, 30.0, prof.volatilita * 100, 0.5) / 100
            ter = st.slider("Costi annui del prodotto (TER, %)", 0.0, 3.0, prof.ter * 100, 0.05) / 100
            infl = st.slider("Inflazione annua (%)", 0.0, 6.0, 2.0, 0.1) / 100

    det = c.proiezione_pac(rata, anni, rend, iniziale, ter, aumento, infl)
    mc = c.simulazione_monte_carlo(rata, anni, rend, vol, iniziale, ter)
    fin = det.iloc[-1]

    with dx:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Versato", euro(fin["versato"]))
        m2.metric("Valore atteso", euro(fin["valore"]), f"+{euro(fin['guadagno'])}")
        m3.metric("Netto tasse (26%)", euro(fin["valore_netto_tasse"]))
        m4.metric("In potere d'acquisto di oggi", euro(fin["valore_reale"]))

        base = alt.Chart(mc).encode(x=alt.X("anno:Q", title="Anni"))
        ventaglio = alt.layer(
            base.mark_area(opacity=0.18, color="#2a9d8f").encode(
                y=alt.Y("p10:Q", title="Valore €"), y2="p90:Q"),
            base.mark_area(opacity=0.30, color="#2a9d8f").encode(y="p25:Q", y2="p75:Q"),
            base.mark_line(color="#1d6f65", strokeWidth=2.5).encode(
                y="p50:Q", tooltip=[alt.Tooltip("anno:Q", format=".1f"), alt.Tooltip("p50:Q", title="mediana", format=",.0f")]),
            base.mark_line(color="#6c757d", strokeDash=[5, 4]).encode(y="versato:Q"),
        ).properties(height=380)
        st.altair_chart(ventaglio, width="stretch")
        st.caption(
            "Fascia scura: 50% degli scenari · fascia chiara: 80% · linea: mediana · "
            "tratteggio: quanto hai versato. Simulazione su 2.000 percorsi casuali "
            "(senza aumento annuo del versamento)."
        )
        p_sotto = c.probabilita_sotto_versato(rata, anni, rend, vol, ter) if rata > 0 else 0.0
        f1, f2, f3 = st.columns(3)
        f1.metric("Scenario sfavorevole (10°)", euro(mc["p10"].iloc[-1]))
        f2.metric("Scenario mediano", euro(mc["p50"].iloc[-1]))
        f3.metric("Probabilità di finire sotto il versato", f"{p_sotto * 100:.0f}%")

    st.markdown(
        "**Un pensiero sistemico sul tempo.** Prova a muovere *Durata* lasciando fermo tutto il resto: "
        "la probabilità di perdere scende mentre la fascia degli scenari si allarga in valore assoluto. "
        "Su orizzonti lunghi l'interesse composto conta più della scelta del momento in cui investi; "
        "su orizzonti brevi conta il rischio di sequenza. Per questo un orizzonte breve va in liquidità "
        "e uno lungo in un PAC."
    )

# ------------------------------------------------------------------------ diario
with tab_diario:
    st.subheader("Diario dei versamenti")
    st.caption("Registra ogni movimento che fai su Satispay. Il diario è salvato in `data/versamenti.csv`.")
    vers = carica_versamenti()

    with st.form("nuovo_versamento", clear_on_submit=True):
        a, b, cc, d = st.columns([1, 1, 1.3, 2])
        data_v = a.date_input("Data", date.today(), format="DD/MM/YYYY")
        importo_v = b.number_input("Importo €", 0.0, 100_000.0, 50.0, 5.0)
        cassetto_v = cc.selectbox("Cassetto", CASSETTI, index=2)
        nota_v = d.text_input("Nota", placeholder="es. stipendio di novembre")
        if st.form_submit_button("➕ Aggiungi versamento") and importo_v > 0:
            nuovo = pd.DataFrame([{"data": pd.Timestamp(data_v), "importo": importo_v,
                                   "cassetto": cassetto_v, "nota": nota_v}])
            vers = pd.concat([vers, nuovo], ignore_index=True)
            salva_versamenti(vers)
            st.success("Versamento registrato.")

    if vers.empty:
        st.info("Nessun versamento ancora. Il primo conta più di tutti gli altri.")
    else:
        mesi = vers["data"].dt.to_period("M")
        serie = c.serie_consecutiva(list(mesi))
        totali = vers.groupby("cassetto")["importo"].sum()
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Totale accantonato", euro2(vers["importo"].sum()))
        s2.metric("Mesi consecutivi 🔥", serie)
        s3.metric("Questo mese", euro2(vers.loc[mesi == pd.Period(date.today(), "M"), "importo"].sum()))
        s4.metric("Nel PAC", euro2(totali.get("PAC investimento", 0.0)))

        cumul = vers.sort_values("data").copy()
        cumul["cumulato"] = cumul.groupby("cassetto")["importo"].cumsum()
        st.altair_chart(
            alt.Chart(cumul).mark_line(point=True, interpolate="step-after").encode(
                x=alt.X("data:T", title=None),
                y=alt.Y("cumulato:Q", title="€ cumulati"),
                color=alt.Color("cassetto:N", title=None),
                tooltip=["data:T", "cassetto", alt.Tooltip("importo:Q", format=",.2f"), "nota"],
            ).properties(height=300),
            width="stretch",
        )

        with st.expander("Modifica o elimina righe"):
            editato = st.data_editor(vers, num_rows="dynamic", width="stretch", key="editor_vers",
                                     column_config={"cassetto": st.column_config.SelectboxColumn(options=CASSETTI)})
            if st.button("💾 Salva modifiche al diario"):
                salva_versamenti(editato)
                st.success("Diario aggiornato.")
                st.rerun()

    st.download_button(
        "⬇️ Scarica backup CSV",
        vers.to_csv(index=False, date_format="%Y-%m-%d").encode(),
        "versamenti.csv",
        "text/csv",
    )
    caricato = st.file_uploader("Ripristina da un backup CSV", type="csv")
    if caricato is not None and st.button("Sostituisci il diario con questo file"):
        df_up = pd.read_csv(caricato, parse_dates=["data"])
        salva_versamenti(df_up)
        st.success("Diario ripristinato.")
        st.rerun()

# ---------------------------------------------------------------------- satispay
with tab_satispay:
    st.subheader("Tradurre il piano in azioni su Satispay")
    st.warning(
        "Satispay non offre API pubbliche per i conti personali: nessuna app esterna può spostare "
        "denaro per te. Sei tu a fare i movimenti nell'app Satispay, poi li segni nel Diario. "
        "Nomi, costi e condizioni dei prodotti cambiano: verificali nell'app e nei documenti "
        "informativi (KID) prima di sottoscrivere."
    )
    rip = c.ripartizione_mensile(capacita, fondo_attuale, obiettivo_emergenza)
    st.markdown(
        f"""
| Cassetto del piano | Questo mese | Strumento Satispay | Orizzonte |
|---|---|---|---|
| 🛟 Fondo emergenza | **{euro2(rip['Fondo emergenza'])}** | Salvadanaio remunerato (fondo monetario) | Sempre disponibile |
| 🎯 Liquidità per obiettivi | **{euro2(rip['Liquidità per obiettivi'])}** | Salvadanaio remunerato, eventualmente separato per obiettivo | < 3 anni |
| 📈 PAC investimento | **{euro2(rip['PAC investimento'])}** | Sezione Investimenti (fondi per profilo di rischio) o ETF | > 5 anni |
"""
    )

    st.markdown("#### Il rituale mensile (5 minuti)")
    st.markdown(
        """
1. **Giorno dello stipendio**: apri questa app e leggi la ripartizione nel tab *Budget*.
2. **Su Satispay** sposta le cifre nei cassetti: prima il fondo emergenza, poi gli obiettivi, poi il PAC.
3. **Attiva gli arrotondamenti** dove l'app lo permette: piccoli importi automatici, nessuno sforzo decisionale.
4. **Registra** i movimenti nel *Diario* e guarda crescere la serie di mesi consecutivi.
5. **Una volta l'anno** rivedi entrate, obiettivi e profilo di rischio. Non durante i cali di mercato.
"""
    )

    st.markdown("#### Perché funziona: risparmiare è un'abilità che si allena")
    st.markdown(
        """
Costruire l'abitudine al risparmio somiglia all'**apprendimento motorio** più di quanto sembri:

- **Automatizzare per liberare la corteccia.** Come un gesto tecnico passa dal controllo
  consapevole agli automatismi dei gangli della base, un versamento fisso il giorno dello stipendio
  non consuma più forza di volontà. La decisione si prende una volta sola, poi la ripete il sistema.
- **Intenzioni di implementazione** (*se X, allora Y*): "*Quando arriva lo stipendio, allora sposto
  {rata} nel PAC*". Legare l'azione a un segnale preciso aumenta molto la probabilità di eseguirla.
- **Feedback immediato e progressione del carico.** Il diario e la serie 🔥 danno un rinforzo a breve
  termine a un comportamento il cui premio vero arriva tra anni. L'*aumento annuo del versamento*
  è il sovraccarico progressivo: +1-2% l'anno si sente appena, ma nel simulatore cambia molto la curva.
- **Ridurre l'attrito.** Gli arrotondamenti funzionano perché rendono l'azione invisibile:
  un'azione che non va decisa non può essere rimandata.
- **Non reagire al rumore.** Un PAC sfrutta i cali (compri più quote a prezzo minore). L'errore
  classico è interromperlo proprio lì, cioè la risposta di stress che sostituisce il piano.
""".replace("{rata}", euro(rip["PAC investimento"]))
    )

st.divider()
st.caption(
    "⚠️ Strumento educativo e di pianificazione personale, non consulenza finanziaria. I rendimenti sono "
    "ipotesi illustrative: i rendimenti passati non garantiscono quelli futuri e gli investimenti possono "
    "perdere valore. Tassazione semplificata al 26% sul guadagno (i titoli di Stato hanno aliquota 12,5%)."
)
