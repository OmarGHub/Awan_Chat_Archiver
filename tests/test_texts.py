"""Translations complete, Arabic search normalization, filters and settings."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from awan_chat_archiver import arabic, config, engine, i18n  # noqa: E402


def test_every_text_has_arabic():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_po.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_po_round_trip():
    i18n.set_lang("ar")
    assert i18n.tr("New archive") == "\u200fأرشفة جديدة"
    assert i18n.tr("{n} / 64 digits · The key is never saved to a file and is cleared after every run.").startswith("\u200f{n}")
    i18n.set_lang("en")


def test_arabic_normalization():
    assert arabic.normalize("الإيجار") == arabic.normalize("الايجار") == arabic.normalize("الأيجار")
    assert arabic.normalize("مدرسة") == arabic.normalize("مدرسه")
    assert arabic.normalize("مُحَمَّـد") == "محمد"
    assert "ايجار" in arabic.index_text("عقد الإيجار")


def test_key_format():
    assert engine.key_is_well_formed("0123 4567 89ab cdef " * 4)
    assert not engine.key_is_well_formed("123")
    assert not engine.key_is_well_formed("g" * 64)


def test_filters_listed():
    s = dict(config.DEFAULTS)
    assert config.active_filters(s, True) == []
    s.update(date_filter=True, date_from="2024-01-01", exclude_numbers="+1 555 0100 002, 12")
    kinds = [k for k, _ in config.active_filters(s, False)]
    assert kinds == ["hidden", "dates", "exclude"]
    assert config.numbers("+1 555 0100 002, 1-555-0100-001; 12") == ["15550100002", "15550100001"]


def test_engine_args_carry_no_key_and_follow_settings():
    s = dict(config.DEFAULTS)
    s.update(split_mode="size", split_mb=5, out_txt=False, date_filter=True, date_from="2024-01-01",
             date_to="2024-12-31", include_numbers="15550100001")
    a = engine.build_args(s, has_wa=False, db_path="db", wa_path="wa", json_dir="j", include_hidden=False,
                          vcf="", country_code="")
    assert "-k" not in a and "-b" not in a
    assert a[a.index("--size") + 1] == "5MB" and "--txt" not in a
    assert "--dont-filter-empty" not in a
    assert a[a.index("--date") + 1] == "2024-01-01 00:00:00 - 2024-12-31 23:59:59"
    assert a[a.index("--include") + 1] == "15550100001"


def test_terms(tmp_path, monkeypatch):
    from awan_chat_archiver import terms
    monkeypatch.setenv("AWAN_TERMS_FILE", str(tmp_path / "terms_accepted.json"))
    assert not terms.is_accepted()
    assert terms.record(by="setup") and terms.is_accepted()
    for lang in ("ar", "en"):
        text = terms.license_text(lang)
        assert "\r\n" in text and "8. " in text and "GPL-3.0-or-later" in text
    assert len(terms.TEXT["ar"]["items"]) == len(terms.TEXT["en"]["items"])
