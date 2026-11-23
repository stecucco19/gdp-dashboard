import pandas as pd
import pytest

from risparmio import calcoli as c


def test_pac_senza_rendimento_e_somma_dei_versamenti():
    df = c.proiezione_pac(100, 2, 0.0)
    assert df["valore"].iloc[-1] == pytest.approx(2400)
    assert df["guadagno"].iloc[-1] == pytest.approx(0)


def test_pac_con_rendimento_cresce_piu_del_versato():
    df = c.proiezione_pac(100, 10, 0.05)
    finale = df.iloc[-1]
    assert finale["valore"] > finale["versato"] == pytest.approx(12000)
    # le tasse si applicano solo sul guadagno
    attese = finale["valore"] - finale["guadagno"] * c.ALIQUOTA_CAPITAL_GAIN
    assert finale["valore_netto_tasse"] == pytest.approx(attese)


def test_aumento_annuo_versamento():
    df = c.proiezione_pac(100, 2, 0.0, aumento_annuo_versamento=0.10)
    assert df["versato"].iloc[-1] == pytest.approx(1200 + 1320)


def test_rata_e_mesi_per_obiettivo_sono_coerenti():
    rata = c.rata_per_obiettivo(10_000, 36, 0.03)
    assert c.mesi_per_obiettivo(10_000, rata + 0.01, 0.03) == 36
    assert c.rata_per_obiettivo(1200, 12) == pytest.approx(100)
    assert c.rata_per_obiettivo(1000, 12, gia_accantonato=2000) == 0


def test_ripartizione_prima_e_dopo_fondo_emergenza():
    prima = c.ripartizione_mensile(200, 0, 6000)
    assert prima["Fondo emergenza"] == pytest.approx(160)
    assert sum(prima.values()) == pytest.approx(200)
    dopo = c.ripartizione_mensile(200, 6000, 6000)
    assert dopo["Fondo emergenza"] == 0
    assert dopo["PAC investimento"] == pytest.approx(140)


def test_monte_carlo_mediana_vicina_al_deterministico():
    mc = c.simulazione_monte_carlo(100, 10, 0.05, 0.10, n_scenari=4000)
    det = c.proiezione_pac(100, 10, 0.05)
    assert mc["p10"].iloc[-1] < mc["p50"].iloc[-1] < mc["p90"].iloc[-1]
    assert mc["p50"].iloc[-1] == pytest.approx(det["valore"].iloc[-1], rel=0.08)


def test_serie_consecutiva():
    mesi = [pd.Period("2026-11"), pd.Period("2026-10"), pd.Period("2026-08")]
    assert c.serie_consecutiva(mesi) == 2
    assert c.serie_consecutiva([]) == 0
