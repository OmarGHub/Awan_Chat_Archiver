"""The demo backup (tools/make_demo_backup.py) archives cleanly: every chat verified, nothing missing
or orphaned, its picture, document and contact card in place, and its search answers in both
languages. It is what the README's screenshots are made from."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

from awan_chat_archiver import config, pipeline, search  # noqa: E402
from make_fake_backup import KEY  # noqa: E402
import make_demo_backup  # noqa: E402


def test_demo_backup_archives_cleanly(tmp_path):
    zpath = make_demo_backup.make(str(tmp_path / "Backup"))
    assert os.path.basename(zpath) == make_demo_backup.ZIP_NAME
    out = str(tmp_path / "Archive")
    o = pipeline.Pipeline(pipeline.Options(zpath, KEY, out, "", "", True, True, True, dict(config.DEFAULTS)),
                          lambda k, **d: None).run()
    assert o.ok, o.error
    assert o.chats == 5 and o.vcards == 1 and o.orphans == 0 and o.index_added == 0
    assert o.verify.counts["VERIFIED"] + o.verify.counts["FOUND_BY_CONTENT"] == 5
    media = os.path.join(out, "WhatsApp", "Media")
    assert len(os.listdir(os.path.join(media, "WhatsApp Images"))) == 3
    with open(os.path.join(media, "WhatsApp Documents", "Project plan.pdf"), "rb") as fh:
        assert fh.read(5) == b"%PDF-"
    for query, chat in (("البحر", "سارة أحمد"), ("project plan", "Daniel Brooks"), ("سباك", "العائلة")):
        rows, _ = search.search([("Demo", out)], query)
        assert rows and rows[0]["chat_name"] == chat, query
    # nothing of the test backup's odd cases
    pages = "".join(open(os.path.join(out, f), encoding="utf-8").read() for f in os.listdir(out) if f.endswith(".html"))
    assert "alert(" not in pages and "AWANTEST" not in pages
