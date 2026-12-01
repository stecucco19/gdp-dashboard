"""Motore di calcolo per il piano di risparmio e accumulo.

Tutte le funzioni sono pure (nessuno stato, nessun I/O) così possono essere
testate e riusate. Le percentuali sono espresse come frazioni (0.05 = 5%).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# Aliquota italiana sui redditi di natura finanziaria (capital gain su fondi/ETF).
ALIQUOTA_CAPITAL_GAIN = 0.26


@dataclass(frozen=True)
class Profilo:
    nome: str
    rendimento_atteso: float  # annuo, lordo dei costi
    volatilita: float  # deviazione standard annua
    ter: float  # costo annuo del prodotto
    descrizione: str


# Ipotesi ILLUSTRATIVE di lungo periodo, modificabili nell'app.
# Non sono i rendimenti di alcun prodotto specifico.
PROFILI: dict[str, Profilo] = {
    "Liquidità remunerata": Profilo(
        "Liquidità remunerata", 0.020, 0.005, 0.003,
        "Tipo fondo monetario / salvadanaio remunerato: segue i tassi BCE, quasi nessuna oscillazione.",
    ),
    "Prudente": Profilo(
        "Prudente", 0.030, 0.050, 0.006,
        "Prevalenza obbligazionaria. Oscillazioni contenute, crescita lenta.",
    ),
    "Bilanciato": Profilo(
        "Bilanciato", 0.045, 0.090, 0.006,
        "Mix azioni/obbligazioni. Equilibrio tra crescita e stabilità.",
    ),
    "Dinamico": Profilo(
        "Dinamico", 0.065, 0.150, 0.004,
        "Prevalenza azionaria globale. Crescita attesa più alta, cali anche del 30-40%.",
    ),
}


def tasso_mensile(tasso_annuo: float) -> float:
    """Converte un tasso annuo composto nell'equivalente mensile."""
    return (1 + tasso_annuo) ** (1 / 12) - 1


def rendimento_netto_costi(rendimento: float, ter: float) -> float:
    return (1 + rendimento) * (1 - ter) - 1


def proiezione_pac(
    versamento_mensile: float,
    anni: int,
    rendimento_annuo: float,
    capitale_iniziale: float = 0.0,
    ter: float = 0.0,
    aumento_annuo_versamento: float = 0.0,
    inflazione: float = 0.0,
) -> pd.DataFrame:
    """Proiezione deterministica mese per mese di un Piano di Accumulo.

    Il versamento avviene a inizio mese; ogni 12 mesi cresce di
    `aumento_annuo_versamento` (es. 0.02 = +2% l'anno, per seguire lo stipendio).
    """
    r = tasso_mensile(rendimento_netto_costi(rendimento_annuo, ter))
    mesi = anni * 12
    valore, versato, rata = capitale_iniziale, capitale_iniziale, versamento_mensile
    righe = [(0, valore, versato)]
    for m in range(1, mesi + 1):
        if m > 1 and (m - 1) % 12 == 0:
            rata *= 1 + aumento_annuo_versamento
        valore = (valore + rata) * (1 + r)
        versato += rata
        righe.append((m, valore, versato))

    df = pd.DataFrame(righe, columns=["mese", "valore", "versato"])
    df["anno"] = df["mese"] / 12
    df["guadagno"] = df["valore"] - df["versato"]
    df["valore_netto_tasse"] = df["valore"] - df["guadagno"].clip(lower=0) * ALIQUOTA_CAPITAL_GAIN
    df["valore_reale"] = df["valore_netto_tasse"] / (1 + inflazione) ** df["anno"]
    return df


def simulazione_monte_carlo(
    versamento_mensile: float,
    anni: int,
    rendimento_annuo: float,
    volatilita: float,
    capitale_iniziale: float = 0.0,
    ter: float = 0.0,
    n_scenari: int = 2000,
    seme: int | None = 42,
) -> pd.DataFrame:
    """Simula `n_scenari` percorsi possibili con rendimenti mensili log-normali.

    Restituisce, per ogni mese, i percentili 10/25/50/75/90 del valore lordo.
    Serve a rendere visibile l'incertezza: lo stesso piano può finire in
    posti molto diversi a seconda della sequenza dei rendimenti.
    """
    rng = np.random.default_rng(seme)
    mesi = anni * 12
    rend_netto = rendimento_netto_costi(rendimento_annuo, ter)
    sigma_m = volatilita / np.sqrt(12)
    # media log scelta in modo che il rendimento atteso aritmetico sia quello indicato
    mu_m = np.log(1 + tasso_mensile(rend_netto)) - 0.5 * sigma_m**2
    fattori = np.exp(rng.normal(mu_m, sigma_m, size=(n_scenari, mesi)))

    valori = np.empty((n_scenari, mesi + 1))
    valori[:, 0] = capitale_iniziale
    for m in range(mesi):
        valori[:, m + 1] = (valori[:, m] + versamento_mensile) * fattori[:, m]

    pct = np.percentile(valori, [10, 25, 50, 75, 90], axis=0)
    df = pd.DataFrame(pct.T, columns=["p10", "p25", "p50", "p75", "p90"])
    df["mese"] = np.arange(mesi + 1)
    df["anno"] = df["mese"] / 12
    df["versato"] = capitale_iniziale + versamento_mensile * df["mese"]
    return df


def probabilita_sotto_versato(
    versamento_mensile: float,
    anni: int,
    rendimento_annuo: float,
    volatilita: float,
    ter: float = 0.0,
    n_scenari: int = 2000,
    seme: int | None = 7,
) -> float:
    """Probabilità stimata che a fine periodo il valore sia sotto il totale versato."""
    rng = np.random.default_rng(seme)
    mesi = anni * 12
    sigma_m = volatilita / np.sqrt(12)
    mu_m = np.log(1 + tasso_mensile(rendimento_netto_costi(rendimento_annuo, ter))) - 0.5 * sigma_m**2
    fattori = np.exp(rng.normal(mu_m, sigma_m, size=(n_scenari, mesi)))
    valore = np.zeros(n_scenari)
    for m in range(mesi):
        valore = (valore + versamento_mensile) * fattori[:, m]
    return float((valore < versamento_mensile * mesi).mean())


def rata_per_obiettivo(
    obiettivo: float, mesi: int, rendimento_annuo: float = 0.0, gia_accantonato: float = 0.0
) -> float:
    """Versamento mensile (a inizio mese) necessario per raggiungere `obiettivo` in `mesi`."""
    if mesi <= 0:
        return max(obiettivo - gia_accantonato, 0.0)
    r = tasso_mensile(rendimento_annuo)
    crescita_iniziale = gia_accantonato * (1 + r) ** mesi
    mancante = obiettivo - crescita_iniziale
    if mancante <= 0:
        return 0.0
    if r == 0:
        return mancante / mesi
    fattore = ((1 + r) ** mesi - 1) / r * (1 + r)
    return mancante / fattore


def mesi_per_obiettivo(
    obiettivo: float, versamento_mensile: float, rendimento_annuo: float = 0.0,
    gia_accantonato: float = 0.0, massimo: int = 1200,
) -> int | None:
    """Mesi necessari per raggiungere l'obiettivo; None se non raggiungibile entro `massimo`."""
    r = tasso_mensile(rendimento_annuo)
    valore = gia_accantonato
    for m in range(massimo + 1):
        if valore >= obiettivo:
            return m
        valore = (valore + versamento_mensile) * (1 + r)
    return None


def fondo_emergenza(spese_mensili_essenziali: float, mesi_copertura: int = 6) -> float:
    return spese_mensili_essenziali * mesi_copertura


def stima_arrotondamenti(pagamenti_al_mese: int, arrotondamento_medio: float = 0.5) -> float:
    """Stima di quanto si accumula al mese arrotondando ogni pagamento all'euro.

    Con importi casuali l'arrotondamento medio all'euro superiore è circa 0,50 €.
    """
    return pagamenti_al_mese * arrotondamento_medio


def capacita_di_risparmio(entrate: float, spese_fisse: float, spese_variabili: float) -> float:
    return entrate - spese_fisse - spese_variabili


def ripartizione_mensile(
    risparmio_mensile: float,
    fondo_emergenza_attuale: float,
    fondo_emergenza_obiettivo: float,
    quota_investimento_dopo_emergenza: float = 0.7,
) -> dict[str, float]:
    """Suggerisce come dividere il risparmio del mese tra i "cassetti".

    Logica a priorità (non consulenza, è una regola di buon senso):
    1. finché il fondo di emergenza non è completo, l'80% va lì e il 20% si
       inizia a investire, così l'abitudine al PAC parte subito;
    2. completato il fondo, `quota_investimento_dopo_emergenza` va al PAC e il
       resto a liquidità remunerata per obiettivi a breve termine.
    """
    if risparmio_mensile <= 0:
        return {"Fondo emergenza": 0.0, "Liquidità per obiettivi": 0.0, "PAC investimento": 0.0}

    mancante = max(fondo_emergenza_obiettivo - fondo_emergenza_attuale, 0.0)
    if mancante > 0:
        a_emergenza = min(risparmio_mensile * 0.8, mancante)
        resto = risparmio_mensile - a_emergenza
        return {"Fondo emergenza": a_emergenza, "Liquidità per obiettivi": 0.0, "PAC investimento": resto}

    pac = risparmio_mensile * quota_investimento_dopo_emergenza
    return {
        "Fondo emergenza": 0.0,
        "Liquidità per obiettivi": risparmio_mensile - pac,
        "PAC investimento": pac,
    }


def serie_consecutiva(mesi_con_versamento: list[pd.Period]) -> int:
    """Numero di mesi consecutivi (fino al più recente) con almeno un versamento."""
    if not mesi_con_versamento:
        return 0
    mesi = sorted(set(mesi_con_versamento), reverse=True)
    serie = 1
    for prec, succ in zip(mesi, mesi[1:]):
        if (prec - succ).n == 1:
            serie += 1
        else:
            break
    return serie
