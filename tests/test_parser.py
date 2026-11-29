from custom_components.parfumo.parser import bottle_image, parse_classification, parse_perfume, parse_search, path_of

from .pages import CHART, PERFUME, SEARCH, SPARSE


def test_path_of_accepts_perfume_pages_only():
    assert path_of("https://www.parfumo.com/Perfumes/dossier/fougere-oud?x=1") == "/Perfumes/dossier/fougere-oud"
    assert path_of("/Perfumes/Jack_Black/black-reserve/") == "/Perfumes/Jack_Black/black-reserve"
    assert path_of("https://parfumo.de/Perfumes/A/b") == "/Perfumes/A/b"
    for bad in ("", "https://example.com/Perfumes/A/b", "/Perfumes/Tops/men", "/Perfumes/A", "not a url"):
        assert path_of(bad) == ""


def test_bottle_image_square_and_placeholder():
    social = "https://media.parfumo.com/perfume_social/aa/aa1_x_1200.jpg?v=2"
    assert bottle_image(social, 240) == "https://media.parfumo.com/perfumes/aa/aa1_x_1200.jpg?width=240&aspect_ratio=1:1"
    assert bottle_image("https://www.parfumo.com/assets/images/perfume_bottle/m.png") == ""
    assert bottle_image("https://elsewhere.com/a.jpg") == ""
    assert bottle_image("") == ""


def test_parse_search():
    hits = parse_search(SEARCH)
    assert [h.name for h in hits] == ["Test One (Eau de Parfum)", "Test Two"]
    assert hits[0].url == "https://www.parfumo.com/Perfumes/Test_House/test-one"
    assert hits[0].brand == "Test House" and hits[0].year == "2024"
    assert hits[0].image.endswith("aa1111_test-one_1200.jpg?width=480&aspect_ratio=1:1")
    assert hits[1].image == ""
    assert len(parse_search(SEARCH, 1)) == 1


def test_parse_perfume():
    p = parse_perfume(PERFUME, "/Perfumes/Test_House/test-one")
    assert (p.name, p.brand, p.year, p.concentration) == ("Test One", "Test House", "2024", "Eau de Parfum")
    assert p.url == "https://www.parfumo.com/Perfumes/Test_House/test-one"
    assert p.image == "https://media.parfumo.com/perfumes/aa/aa1111_test-one_1200.jpg?width=480&aspect_ratio=1:1"
    assert p.accords == ["Woody", "Spicy"]
    assert p.notes_top == ["Bergamot", "Cardamom"] and p.notes_base == ["Sandalwood", "Bergamot"]
    assert p.notes == ["Bergamot", "Cardamom", "Iris", "Sandalwood"]
    assert (p.rating, p.longevity, p.sillage, p.bottle) == (7.9, 6.5, 6.1, 8.0)
    assert (p.class_p, p.class_h, p.csrf) == ("12345", "0123456789abcdef0123456789abcdef", "tok123")
    assert "csrf" not in p.as_dict() and "class_p" not in p.as_dict()


def test_parse_sparse_page_falls_back():
    p = parse_perfume(SPARSE, "https://www.parfumo.com/Perfumes/New_Brand/fresh-release")
    assert p.name == "Fresh Release" and p.brand == "New Brand"
    assert p.accords == [] and p.notes == [] and p.image == "" and p.rating is None


def test_parse_classification():
    assert parse_classification(CHART) == {
        "Season": "Fall 40%, Winter 35%, Spring 15%, Summer 10%",
        "Occasion": "Evening 50%, Daily 50%",
        "Type": "Woody 60%, Spicy 40%",
    }
