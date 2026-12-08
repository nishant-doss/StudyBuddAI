import os
import tempfile
import pytest
from studybudd.docs import DocStore, build_passages, extract_pages, verify_quote, tokens

fitz = pytest.importorskip("fitz")


def _pdf(pages):
    d = fitz.open()
    for t in pages:
        d.new_page().insert_text((72, 72), t, fontsize=11)
    return d.tobytes()


def _store():
    return DocStore(os.path.join(tempfile.mkdtemp(), "t.db"))


def test_animation_builds_are_merged_keep_fullest():
    data = _pdf(["The Dijkstra Algorithm\nPick the smallest D\n1 / 3",
                 "The Dijkstra Algorithm\nPick the smallest D\nUpdate D(v) = min(old, D(x)+c)\n1 / 3",
                 "Forwarding tables\nnext hop per destination\n2 / 3"])
    ps = build_passages(extract_pages(data, "lec.pdf"))
    assert [p["label"] for p in ps] == ["slide 1", "slide 2"]
    assert "Update D(v)" in ps[0]["text"] and "1 / 3" not in ps[0]["text"]


def test_search_ranks_and_cites():
    s = _store()
    s.add_document("C", "lec13.pdf", _pdf(["The Dijkstra Algorithm\nPick the node outside N' with smallest D then update neighbours\n1 / 2",
                                           "Bit stuffing in framing\nsender inserts a zero after five ones\n2 / 2"]))
    hits = s.search("dijkstra pick smallest D update", "C")
    assert hits and hits[0]["label"] == "slide 1" and hits[0]["doc"] == "lec13.pdf"
    assert verify_quote(hits[0]["text"], hits[0]["excerpt"])


def test_no_unrelated_hit_is_returned():
    s = _store()
    s.add_document("C", "a.txt", b"TCP slow start doubles the window every round trip.")
    assert s.search("BGP local preference attribute", "C") == []


def test_courses_are_separate_and_delete_works():
    s = _store()
    s.add_document("A", "a.txt", b"Dijkstra picks the smallest distance first.")
    s.add_document("B", "b.txt", b"Photosynthesis happens in chloroplasts.")
    assert s.search("dijkstra smallest distance", "B") == []
    assert s.list_documents("A")[0]["passages"] == 1
    s.delete_document("A", "a.txt")
    assert s.search("dijkstra smallest distance", "A") == []


def test_reupload_replaces_not_duplicates():
    s = _store()
    s.add_document("A", "a.txt", b"first version about routing tables")
    s.add_document("A", "a.txt", b"second version about routing tables")
    assert len(s.list_documents("A")) == 1 and "second" in s.search("routing tables", "A")[0]["text"]


def test_verify_quote_rejects_made_up_text():
    assert verify_quote("Each router decrements TTL by one.", "decrements ttl by one")
    assert not verify_quote("Each router decrements TTL by one.", "routers never decrement TTL")


def test_tokens_drop_stopwords():
    assert "the" not in tokens("the Dijkstra algorithm") and "dijkstra" in tokens("the Dijkstra algorithm")
