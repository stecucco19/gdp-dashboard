# 🌱 Piano di Risparmio & Accumulo

App Streamlit per pianificare il risparmio e un Piano di Accumulo (PAC) di piccoli importi,
pensata per essere eseguita con gli strumenti di **Satispay** (salvadanaio remunerato,
investimenti, arrotondamenti).

> Satispay non offre API pubbliche per i conti personali: l'app **pianifica e traccia**,
> i movimenti li esegui tu nell'app Satispay e poi li registri nel Diario.

## Cosa fa

| Tab | Funzione |
|---|---|
| 🧭 Budget | Capacità di risparmio, confronto 50/30/20, fondo emergenza e ripartizione del mese nei "cassetti" |
| 🎯 Obiettivi | Obiettivi con importo e scadenza → rata mensile necessaria |
| 📈 Simulatore PAC | Proiezione con costi, tasse (26%), inflazione e ventaglio Monte Carlo degli scenari |
| 📒 Diario versamenti | Registro dei versamenti, mesi consecutivi, grafico cumulato, backup CSV |
| 🟥 Satispay | Corrispondenza cassetti → strumenti Satispay, rituale mensile, psicologia dell'abitudine |

I dati personali stanno in `data/versamenti.csv` e `data/obiettivi.csv` (esclusi da git).

## Avvio

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Test del motore di calcolo: `pip install pytest && pytest`

⚠️ Strumento educativo, non consulenza finanziaria. I rendimenti sono ipotesi illustrative.
