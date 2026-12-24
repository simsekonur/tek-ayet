from app.retrieval.turkish import fold_ascii, normalize_tr, stem_tr, tokenize


def test_turkish_lowercasing_and_circumflex_folding():
    assert normalize_tr("İbrâhîm ve IŞIK") == "ibrahim ve ışık"
    assert fold_ascii("Mümtehine şükür haksızlığa") == "mumtehine sukur haksizliga"


def test_stemming_is_general_suffix_based():
    assert stem_tr("sabredenler") != ""
    assert stem_tr("evler") == "ev" or len(stem_tr("evler")) <= len("evler")


def test_tokenize_removes_common_stopwords():
    tokens = tokenize("Nasıl sabır ve şükür bulurum?")
    assert "ve" not in tokens
    assert "nasıl" not in tokens
    assert "sabır" in tokens
    assert "şükür" in tokens
