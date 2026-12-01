from datetime import date, time

import pytest

from tornei import motore as m

SQUADRE = [f"Squadra {i}" for i in range(1, 13)]
CAMPI = [m.Campo("Campo 1", apertura=time(9), chiusura=time(18)),
         m.Campo("Campo 2", apertura=time(9), chiusura=time(18))]


def imp(**kw):
    base = dict(data_inizio=date(2027, 5, 1), durata_gironi=20, durata_finali=25)
    base.update(kw)
    return m.Impostazioni(**base)


def test_serpentina_teste_di_serie_in_gironi_diversi():
    g = m.dividi_in_gironi(SQUADRE[:8], 4)
    assert [g[x][0] for x in "ABCD"] == SQUADRE[:4]
    assert all(len(v) == 2 for v in g.values())


@pytest.mark.parametrize("n", [3, 4, 5, 6])
def test_all_italiana_completa(n):
    sq = SQUADRE[:n]
    coppie = {frozenset(c) for turno in m.turni_all_italiana(sq) for c in turno}
    assert len(coppie) == n * (n - 1) // 2


def test_tabellone_quattro_gironi():
    _, partite = m.genera_torneo(SQUADRE[:16], imp(num_gironi=4, qualificate_per_girone=2))
    fasi = [p["fase"] for p in partite if not p["girone"]]
    assert fasi.count("Quarti di finale") == 4
    assert fasi.count("Semifinali") == 2
    assert "Finale" in fasi and "Finale 3°/4° posto" in fasi
    # nessun derby di girone ai quarti
    for p in partite:
        if p["fase"] == "Quarti di finale":
            assert p["casa"]["girone"] != p["ospite"]["girone"]


def test_bye_con_sei_qualificate():
    _, partite = m.genera_torneo(SQUADRE[:12], imp(num_gironi=3, qualificate_per_girone=2))
    quarti = [p for p in partite if p["fase"] == "Quarti di finale"]
    assert len(quarti) == 2  # 2 teste di serie passano direttamente
    for p in quarti:
        assert p["casa"]["girone"] != p["ospite"]["girone"]


def test_eliminazione_diretta_pura():
    _, partite = m.genera_torneo(SQUADRE[:8], imp(formato="eliminazione", finale_terzo_posto=False))
    assert len(partite) == 7


@pytest.mark.parametrize("kw", [dict(num_gironi=2), dict(num_gironi=3), dict(num_gironi=4),
                                dict(formato="girone_unico", qualificate_per_girone=4),
                                dict(formato="eliminazione")])
def test_calendario_rispetta_tutti_i_vincoli(kw):
    i = imp(**kw)
    _, partite = m.genera_torneo(SQUADRE, i)
    pianificate = m.pianifica(partite, CAMPI, i)
    assert all(p["inizio"] for p in pianificate)
    assert m.verifica(pianificate, i) == []


def test_pausa_minima_obbligatoria():
    with pytest.raises(ValueError):
        imp(pausa_campo=5).valida()


def test_campo_solo_finali():
    i = imp(num_gironi=2)
    campi = [m.Campo("A", finali=False), m.Campo("Centrale", gironi=False, finali=True)]
    _, partite = m.genera_torneo(SQUADRE[:8], i)
    for p in m.pianifica(partite, campi, i):
        assert (p["campo"] == "A") if p["girone"] else (p["campo"] == "Centrale")


def test_classifica_e_avanzamento():
    i = imp(num_gironi=2, qualificate_per_girone=2)
    gironi, partite = m.genera_torneo(SQUADRE[:8], i)
    ris = {}
    for p in partite:
        if p["girone"]:  # vince sempre la squadra con il numero più basso
            a, b = int(p["casa"]["nome"].split()[1]), int(p["ospite"]["nome"].split()[1])
            ris[p["id"]] = {"gc": 2 if a < b else 0, "go": 0 if a < b else 2}
    cl = m.classifica(gironi["A"], [p for p in partite if p["girone"] == "A"], ris)
    assert cl[0]["Squadra"] == "Squadra 1" and cl[0]["Pt"] == 9
    sf1 = next(p for p in partite if p["id"] == "SF1")
    assert m.risolvi(sf1["casa"], gironi, partite, ris) == "Squadra 1"
    ris["SF1"] = {"gc": 1, "go": 1, "rc": 3, "ro": 4}
    vincente = m.risolvi({"t": "vinc", "id": "SF1"}, gironi, partite, ris)
    assert vincente == m.risolvi(sf1["ospite"], gironi, partite, ris)


def test_scontro_diretto_decide_parita():
    coppie = [("X", "Y", 1, 0), ("X", "Z", 0, 1), ("X", "W", 1, 0),
              ("Y", "Z", 5, 0), ("Y", "W", 5, 0), ("Z", "W", 0, 0)]
    partite = [{"id": str(i), "casa": m.rif_squadra(a), "ospite": m.rif_squadra(b)}
               for i, (a, b, _, _) in enumerate(coppie)]
    ris = {str(i): {"gc": ga, "go": gb} for i, (_, _, ga, gb) in enumerate(coppie)}
    # X e Y a 6 punti: Y ha differenza reti molto migliore, ma X ha vinto lo scontro diretto
    cl = m.classifica(["X", "Y", "Z", "W"], partite, ris)
    assert [r["Squadra"] for r in cl] == ["X", "Y", "Z", "W"]


def test_finale_dopo_finale_terzo_posto():
    i = imp(num_gironi=2)
    _, partite = m.genera_torneo(SQUADRE[:8], i)
    per_id = {p["id"]: p for p in m.pianifica(partite, CAMPI, i)}
    assert per_id["F"]["inizio"] >= per_id["3P"]["fine"]
