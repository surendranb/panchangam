from panchangam import core

def test_daily_panchang_chennai():
    res = core.daily_panchang("2026-03-20", lat=13.0827, lon=80.2707, timezone="Asia/Kolkata")
    assert res["sunrise"] is not None and res["sunset"] is not None
    assert "tithi" in res["five_limbs"]
    assert "nakshatra" in res["five_limbs"]
    assert "rahu_kaal" in res["windows"]
    assert res["five_limbs"]["vara"].startswith("Friday")

def test_choghadiya_and_hora():
    res = core.choghadiya_and_hora("2026-03-20", lat=13.0827, lon=80.2707, timezone="Asia/Kolkata")
    assert len(res["choghadiyas"]) == 8
    assert len(res["horas"]) == 12
    assert res["horas"][0]["ruler"] == "Venus"  # Friday
