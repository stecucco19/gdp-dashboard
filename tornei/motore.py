"""Motore del generatore di tornei: gironi, tabellone, orari e classifiche.

Concetti chiave
---------------
* Una **partita** è un dizionario serializzabile in JSON.
* Le due squadre di una partita sono **riferimenti** (rif), non sempre nomi:
    {"t": "squadra", "nome": "Leoni"}         squadra nota
    {"t": "pos", "girone": "A", "pos": 1}     1ª classificata del girone A
    {"t": "vinc", "id": "SF1"}                vincente della partita SF1
    {"t": "perd", "id": "SF1"}                perdente della partita SF1
  Così il calendario delle fasi finali è pronto (con orari e campi) prima
  che si giochi, e si riempie di nomi man mano che arrivano i risultati.
* Ogni partita dichiara da quali partite **dipende**: lo scheduler non la
  colloca prima che quelle siano finite più il riposo minimo.
"""

from __future__ import annotations

import math
import random
import string
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

PAUSA_MINIMA = 10  # minuti, vincolo non negoziabile


# ----------------------------------------------------------------- strutture
@dataclass
class Campo:
    nome: str
    tipo: str = ""
    apertura: time = time(9, 0)
    chiusura: time = time(19, 0)
    gironi: bool = True  # usabile per le partite dei gironi
    finali: bool = True  # usabile per le fasi finali


@dataclass
class Impostazioni:
    data_inizio: date
    formato: str = "gironi"  # "gironi" | "girone_unico" | "eliminazione"
    num_gironi: int = 2
    qualificate_per_girone: int = 2
    finale_terzo_posto: bool = True
    finale_per_ultima: bool = True  # la finale si gioca dopo la finale 3°/4° posto
    durata_gironi: int = 20  # minuti di slot (tempi + intervallo)
    durata_finali: int = 20
    pausa_campo: int = PAUSA_MINIMA  # tra una partita e la successiva sullo stesso campo
    riposo_squadra: int = PAUSA_MINIMA  # tra due partite della stessa squadra
    mescola: bool = False
    seme: int = 1

    def valida(self) -> None:
        if self.pausa_campo < PAUSA_MINIMA or self.riposo_squadra < PAUSA_MINIMA:
            raise ValueError(f"Pausa e riposo devono essere di almeno {PAUSA_MINIMA} minuti.")
        if self.durata_gironi <= 0 or self.durata_finali <= 0:
            raise ValueError("La durata delle partite deve essere positiva.")


# --------------------------------------------------------------- riferimenti
def rif_squadra(nome: str) -> dict:
    return {"t": "squadra", "nome": nome}


def etichetta(rif: dict | None) -> str:
    if rif is None:
        return "—"
    t = rif["t"]
    if t == "squadra":
        return rif["nome"]
    if t == "pos":
        return f"{rif['pos']}ª Girone {rif['girone']}"
    if t == "vinc":
        return f"Vincente {rif['id']}"
    if t == "perd":
        return f"Perdente {rif['id']}"
    return "?"


# ------------------------------------------------------------------ gironi
def dividi_in_gironi(squadre: list[str], n: int, mescola: bool = False, seme: int = 1) -> dict[str, list[str]]:
    """Distribuisce le squadre "a serpentina" (A B C C B A …).

    L'ordine dell'elenco fa da graduatoria: le prime n squadre (teste di serie)
    finiscono in gironi diversi.
    """
    if n < 1:
        raise ValueError("Serve almeno un girone.")
    if len(squadre) < 2 * n:
        raise ValueError("Servono almeno 2 squadre per girone.")
    elenco = list(squadre)
    if mescola:
        random.Random(seme).shuffle(elenco)
    nomi = list(string.ascii_uppercase[:n])
    gironi = {g: [] for g in nomi}
    for i, sq in enumerate(elenco):
        giro, pos = divmod(i, n)
        g = nomi[pos] if giro % 2 == 0 else nomi[n - 1 - pos]
        gironi[g].append(sq)
    return gironi


def turni_all_italiana(squadre: list[str]) -> list[list[tuple[str, str]]]:
    """Metodo del cerchio: ogni squadra incontra tutte le altre una volta."""
    elenco = list(squadre)
    if len(elenco) % 2:
        elenco.append(None)  # riposo
    n = len(elenco)
    turni = []
    for r in range(n - 1):
        turno = []
        for i in range(n // 2):
            a, b = elenco[i], elenco[n - 1 - i]
            if a is not None and b is not None:
                turno.append((a, b) if (r + i) % 2 == 0 else (b, a))
        turni.append(turno)
        elenco = [elenco[0], elenco[-1], *elenco[1:-1]]
    return turni


# --------------------------------------------------------------- tabellone
NOMI_TURNO = {2: ("Finale", "F"), 4: ("Semifinali", "SF"), 8: ("Quarti di finale", "QF"),
              16: ("Ottavi di finale", "OF"), 32: ("Sedicesimi di finale", "SD")}


def _nome_turno(n: int) -> tuple[str, str]:
    return NOMI_TURNO.get(n, (f"Turno a {n}", f"T{n}-"))


def _ordine_tabellone(n: int) -> list[int]:
    """Posizioni standard delle teste di serie: per 8 → 1,8,4,5,2,7,3,6."""
    ordine = [1]
    while len(ordine) < n:
        m = len(ordine) * 2
        ordine = [x for s in ordine for x in (s, m + 1 - s)]
    return ordine


def _stesso_girone(a: dict | None, b: dict | None) -> bool:
    return bool(a and b and a.get("girone") and a.get("girone") == b.get("girone"))


def genera_tabellone(teste_di_serie: list[dict], durata: int, terzo_posto: bool) -> list[dict]:
    """Eliminazione diretta a partire da una lista ordinata di riferimenti.

    Se le partecipanti non sono una potenza di 2, le migliori passano il primo
    turno senza giocare (bye). Al primo turno si evitano, se possibile, sfide
    tra squadre dello stesso girone.
    """
    q = len(teste_di_serie)
    if q < 2:
        return []
    n = 2 ** math.ceil(math.log2(q))
    slot = [teste_di_serie[s - 1] if s <= q else None for s in _ordine_tabellone(n)]
    coppie = [[slot[i], slot[i + 1]] for i in range(0, n, 2)]

    for i, (a, b) in enumerate(coppie):  # evita derby di girone al primo turno
        if not _stesso_girone(a, b):
            continue
        for j, (c, d) in enumerate(coppie):
            if j != i and d is not None and not _stesso_girone(a, d) and not _stesso_girone(c, b):
                coppie[i][1], coppie[j][1] = d, b
                break

    partite, dimensione, livello = [], n, 1
    while True:
        nome, prefisso = _nome_turno(dimensione)
        avanzano, k = [], 0
        for a, b in coppie:
            if a is None or b is None:
                avanzano.append(a or b)
                continue
            k += 1
            pid = prefisso if dimensione == 2 else f"{prefisso}{k}"
            partite.append(_partita(pid, nome, livello * 10, None, 0, a, b, durata))
            avanzano.append({"t": "vinc", "id": pid})
        if len(avanzano) == 1:
            break
        coppie = [[avanzano[i], avanzano[i + 1]] for i in range(0, len(avanzano), 2)]
        dimensione //= 2
        livello += 1

    semifinali = [p for p in partite if p["fase"] == "Semifinali"]
    if terzo_posto and len(semifinali) == 2:
        finale = next(p for p in partite if p["id"] == "F")
        partite.append(_partita("3P", "Finale 3°/4° posto", finale["ordine_fase"] - 5, None, 0,
                                {"t": "perd", "id": "SF1"}, {"t": "perd", "id": "SF2"}, durata))
    return partite


def _partita(pid, fase, ordine, girone, turno, casa, ospite, durata) -> dict:
    return {"id": pid, "fase": fase, "ordine_fase": ordine, "girone": girone, "turno": turno,
            "casa": casa, "ospite": ospite, "durata": durata, "dipende": [],
            "inizio": None, "fine": None, "campo": None}


# ------------------------------------------------------------- generazione
def genera_torneo(squadre: list[str], imp: Impostazioni) -> tuple[dict[str, list[str]], list[dict]]:
    """Restituisce (gironi, partite) senza orari."""
    imp.valida()
    squadre = [s.strip() for s in squadre if s and s.strip()]
    if len(set(squadre)) != len(squadre):
        raise ValueError("Ci sono squadre con lo stesso nome.")
    if len(squadre) < 2:
        raise ValueError("Servono almeno 2 squadre.")

    gironi: dict[str, list[str]] = {}
    partite: list[dict] = []

    if imp.formato == "eliminazione":
        elenco = list(squadre)
        if imp.mescola:
            random.Random(imp.seme).shuffle(elenco)
        partite = genera_tabellone([rif_squadra(s) for s in elenco], imp.durata_finali, imp.finale_terzo_posto)
    else:
        n = 1 if imp.formato == "girone_unico" else imp.num_gironi
        gironi = dividi_in_gironi(squadre, n, imp.mescola, imp.seme)
        turni_per_girone = {g: turni_all_italiana(sq) for g, sq in gironi.items()}
        max_turni = max(len(t) for t in turni_per_girone.values())
        contatori = {g: 0 for g in gironi}
        # alterna i gironi turno per turno, così avanzano in parallelo
        for r in range(max_turni):
            for g, turni in turni_per_girone.items():
                if r >= len(turni):
                    continue
                for a, b in turni[r]:
                    contatori[g] += 1
                    partite.append(_partita(f"{g}{contatori[g]:02d}", f"Girone {g}", 0, g, r + 1,
                                            rif_squadra(a), rif_squadra(b), imp.durata_gironi))
        q = imp.qualificate_per_girone
        if q > 0:
            if any(q > len(sq) for sq in gironi.values()):
                raise ValueError("Le qualificate per girone superano le squadre di un girone.")
            teste = [{"t": "pos", "girone": g, "pos": pos} for pos in range(1, q + 1) for g in gironi]
            partite += genera_tabellone(teste, imp.durata_finali, imp.finale_terzo_posto)

    _calcola_dipendenze(partite)
    ids = {p["id"] for p in partite}
    if imp.finale_per_ultima and {"F", "3P"} <= ids:
        next(p for p in partite if p["id"] == "F")["dipende"].append("3P")
    return gironi, partite


def _calcola_dipendenze(partite: list[dict]) -> None:
    per_girone: dict[str, list[str]] = {}
    for p in partite:
        if p["girone"]:
            per_girone.setdefault(p["girone"], []).append(p["id"])
    for p in partite:
        dip = []
        for r in (p["casa"], p["ospite"]):
            if r["t"] == "pos":
                dip += per_girone.get(r["girone"], [])
            elif r["t"] in ("vinc", "perd"):
                dip.append(r["id"])
        p["dipende"] = sorted(set(dip))


# --------------------------------------------------------------- scheduler
def _arrotonda_5(t: datetime) -> datetime:
    resto = (t.minute % 5) * 60 + t.second
    return t if resto == 0 and t.microsecond == 0 else t.replace(second=0, microsecond=0) + timedelta(
        minutes=5 - t.minute % 5)


def _dentro_orario(t: datetime, durata: int, campo: Campo) -> datetime:
    """Primo istante ≥ t in cui la partita sta interamente nell'orario del campo."""
    if datetime.combine(date.min, campo.apertura) + timedelta(minutes=durata) > datetime.combine(
            date.min, campo.chiusura):
        raise ValueError(f"Il campo '{campo.nome}' è aperto meno della durata di una partita.")
    for _ in range(366):
        apre = datetime.combine(t.date(), campo.apertura)
        chiude = datetime.combine(t.date(), campo.chiusura)
        t = max(t, apre)
        if t + timedelta(minutes=durata) <= chiude:
            return t
        t = datetime.combine(t.date() + timedelta(days=1), campo.apertura)
    raise ValueError("Impossibile collocare la partita entro un anno.")


def pianifica(partite: list[dict], campi: list[Campo], imp: Impostazioni) -> list[dict]:
    """Assegna orario e campo a ogni partita (list scheduling greedy).

    A ogni passo, tra le partite le cui dipendenze sono già collocate, sceglie
    quella che può iniziare prima, rispettando:
      * pausa minima tra due partite sullo stesso campo;
      * riposo minimo per ogni squadra tra due partite;
      * fine delle partite da cui dipende (+ riposo) per le fasi finali;
      * orari di apertura dei campi e loro destinazione (gironi / finali).
    """
    imp.valida()
    if not campi:
        raise ValueError("Inserisci almeno un campo.")
    pausa = timedelta(minutes=imp.pausa_campo)
    riposo = timedelta(minutes=imp.riposo_squadra)
    inizio_torneo = datetime.combine(imp.data_inizio, time.min)
    libero = {c.nome: datetime.combine(imp.data_inizio, c.apertura) for c in campi}
    pronta: dict[str, datetime] = {}
    fine: dict[str, datetime] = {}
    ordine = {p["id"]: i for i, p in enumerate(partite)}

    for p in partite:
        p["inizio"] = p["fine"] = p["campo"] = None
        idonei = [c for c in campi if (c.gironi if p["girone"] else c.finali)]
        if not idonei:
            tipo = "gironi" if p["girone"] else "fasi finali"
            raise ValueError(f"Nessun campo abilitato per le {tipo}.")

    da_fare = list(partite)
    while da_fare:
        migliore = None
        for p in da_fare:
            if any(d not in fine for d in p["dipende"]):
                continue
            presto = inizio_torneo
            for d in p["dipende"]:
                presto = max(presto, fine[d] + riposo)
            for r in (p["casa"], p["ospite"]):
                if r["t"] == "squadra" and r["nome"] in pronta:
                    presto = max(presto, pronta[r["nome"]])
            for ci, c in enumerate(campi):
                if not (c.gironi if p["girone"] else c.finali):
                    continue
                t = _dentro_orario(_arrotonda_5(max(presto, libero[c.nome])), p["durata"], c)
                chiave = (t, p["ordine_fase"], ordine[p["id"]], ci)
                if migliore is None or chiave < migliore[0]:
                    migliore = (chiave, p, c, t)
        if migliore is None:
            raise ValueError("Dipendenze circolari tra le partite.")
        _, p, c, t = migliore
        f = t + timedelta(minutes=p["durata"])
        p["inizio"], p["fine"], p["campo"] = t, f, c.nome
        fine[p["id"]] = f
        libero[c.nome] = f + pausa
        for r in (p["casa"], p["ospite"]):
            if r["t"] == "squadra":
                pronta[r["nome"]] = f + riposo
        da_fare.remove(p)
    return sorted(partite, key=lambda p: (p["inizio"], p["campo"]))


def verifica(partite: list[dict], imp: Impostazioni) -> list[str]:
    """Controlla il calendario e restituisce l'elenco delle violazioni (vuoto = ok)."""
    problemi = []
    pausa = timedelta(minutes=imp.pausa_campo)
    riposo = timedelta(minutes=imp.riposo_squadra)
    per_campo: dict[str, list[dict]] = {}
    per_squadra: dict[str, list[dict]] = {}
    for p in partite:
        per_campo.setdefault(p["campo"], []).append(p)
        for r in (p["casa"], p["ospite"]):
            if r["t"] == "squadra":
                per_squadra.setdefault(r["nome"], []).append(p)
    for campo, lista in per_campo.items():
        lista.sort(key=lambda p: p["inizio"])
        for a, b in zip(lista, lista[1:]):
            if b["inizio"] < a["fine"] + pausa:
                problemi.append(f"{campo}: pausa insufficiente tra {a['id']} e {b['id']}")
    for sq, lista in per_squadra.items():
        lista.sort(key=lambda p: p["inizio"])
        for a, b in zip(lista, lista[1:]):
            if b["inizio"] < a["fine"] + riposo:
                problemi.append(f"{sq}: riposo insufficiente tra {a['id']} e {b['id']}")
    per_id = {p["id"]: p for p in partite}
    for p in partite:
        for d in p["dipende"]:
            if p["inizio"] < per_id[d]["fine"] + riposo:
                problemi.append(f"{p['id']} inizia prima che {d} sia finita (+ riposo)")
    return problemi


# -------------------------------------------------------------- classifiche
def _risultato(risultati: dict, pid: str) -> tuple[int, int] | None:
    r = risultati.get(pid) or {}
    gc, go = r.get("gc"), r.get("go")
    if gc is None or go is None or _nan(gc) or _nan(go):
        return None
    return int(gc), int(go)


def _nan(x) -> bool:
    return isinstance(x, float) and math.isnan(x)


def classifica(squadre: list[str], partite: list[dict], risultati: dict,
               punti: tuple[int, int, int] = (3, 1, 0)) -> list[dict]:
    """Classifica di un girone.

    Criteri in ordine: punti, scontri diretti tra le squadre a pari punti,
    differenza reti, gol fatti, ordine alfabetico (in pratica: sorteggio).
    """
    righe = {s: {"Squadra": s, "G": 0, "V": 0, "N": 0, "P": 0, "GF": 0, "GS": 0, "DR": 0, "Pt": 0}
             for s in squadre}
    giocate = []
    for p in partite:
        ris = _risultato(risultati, p["id"])
        if ris is None:
            continue
        a, b = p["casa"]["nome"], p["ospite"]["nome"]
        giocate.append((a, b, *ris))
        for sq, fatti, subiti in ((a, ris[0], ris[1]), (b, ris[1], ris[0])):
            r = righe[sq]
            r["G"] += 1
            r["GF"] += fatti
            r["GS"] += subiti
            esito = "V" if fatti > subiti else "N" if fatti == subiti else "P"
            r[esito] += 1
            r["Pt"] += punti[{"V": 0, "N": 1, "P": 2}[esito]]
    for r in righe.values():
        r["DR"] = r["GF"] - r["GS"]

    def punti_diretti(sq: str, gruppo: set[str]) -> int:
        tot = 0
        for a, b, ga, gb in giocate:
            if a in gruppo and b in gruppo and sq in (a, b):
                f, s = (ga, gb) if sq == a else (gb, ga)
                tot += punti[0] if f > s else punti[1] if f == s else punti[2]
        return tot

    pari: dict[int, set[str]] = {}
    for r in righe.values():
        pari.setdefault(r["Pt"], set()).add(r["Squadra"])
    ordinata = sorted(
        righe.values(),
        key=lambda r: (-r["Pt"], -punti_diretti(r["Squadra"], pari[r["Pt"]]), -r["DR"], -r["GF"], r["Squadra"]),
    )
    for i, r in enumerate(ordinata, 1):
        r["Pos"] = i
    return ordinata


def girone_concluso(girone: str, partite: list[dict], risultati: dict) -> bool:
    lista = [p for p in partite if p["girone"] == girone]
    return bool(lista) and all(_risultato(risultati, p["id"]) is not None for p in lista)


def risolvi(rif: dict, gironi: dict, partite: list[dict], risultati: dict) -> str | None:
    """Nome della squadra dietro un riferimento, se già determinabile."""
    t = rif["t"]
    if t == "squadra":
        return rif["nome"]
    if t == "pos":
        g = rif["girone"]
        if not girone_concluso(g, partite, risultati):
            return None
        cl = classifica(gironi[g], [p for p in partite if p["girone"] == g], risultati)
        return cl[rif["pos"] - 1]["Squadra"] if rif["pos"] <= len(cl) else None
    per_id = {p["id"]: p for p in partite}
    p = per_id.get(rif["id"])
    if p is None:
        return None
    casa = risolvi(p["casa"], gironi, partite, risultati)
    ospite = risolvi(p["ospite"], gironi, partite, risultati)
    vince = vincitore(p["id"], risultati)
    if casa is None or ospite is None or vince is None:
        return None
    if t == "vinc":
        return casa if vince == "casa" else ospite
    return ospite if vince == "casa" else casa


def vincitore(pid: str, risultati: dict) -> str | None:
    """'casa', 'ospite' o None. In caso di pareggio decidono i rigori."""
    ris = _risultato(risultati, pid)
    if ris is None:
        return None
    if ris[0] != ris[1]:
        return "casa" if ris[0] > ris[1] else "ospite"
    r = risultati.get(pid) or {}
    rc, ro = r.get("rc"), r.get("ro")
    if rc is None or ro is None or _nan(rc) or _nan(ro) or rc == ro:
        return None
    return "casa" if rc > ro else "ospite"


# ------------------------------------------------------------ serializzazione
def a_json(dati: dict) -> dict:
    """Converte date/orari in stringhe per il salvataggio."""
    def conv(x):
        if isinstance(x, (datetime, date, time)):
            return x.isoformat()
        if isinstance(x, dict):
            return {k: conv(v) for k, v in x.items()}
        if isinstance(x, list):
            return [conv(v) for v in x]
        return x
    return conv(dati)


def partite_da_json(partite: list[dict]) -> list[dict]:
    for p in partite:
        for k in ("inizio", "fine"):
            if isinstance(p.get(k), str):
                p[k] = datetime.fromisoformat(p[k])
    return partite
