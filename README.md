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

---

# ⚽ Generatore calendari tornei

Seconda app del repository: crea in pochi secondi il calendario di un torneo di calcio.

```
streamlit run tornei_app.py
```

1. **Programmazione**: squadre (l'ordine = teste di serie, oppure sorteggio), formula
   (gironi + fase finale, girone unico, eliminazione diretta), tempi di gioco, campi con
   caratteristiche, orari di disponibilità e uso (gironi / fasi finali).
2. **Calendario**: incroci con orari e campi, filtri per campo/fase/squadra, grafico di
   occupazione dei campi, export CSV e versione stampabile.
3. **Risultati e classifiche**: inserendo i gol si aggiornano classifiche
   (punti → scontri diretti → differenza reti → gol fatti) e tabellone.
4. **Tabellone fasi finali**: già pronto con orari ("1ª Girone A", "Vincente QF1"…), si
   riempie con i nomi man mano che arrivano i risultati. Bye automatici se le qualificate
   non sono una potenza di 2, niente derby di girone al primo turno.
5. **Salva / Carica**: file `.json` con calendario e risultati.

Vincoli sempre rispettati e verificati: almeno **10 minuti di pausa** tra due partite sullo
stesso campo e almeno 10 minuti di riposo per ogni squadra; le fasi finali partono solo
dopo la fine delle partite da cui dipendono.
