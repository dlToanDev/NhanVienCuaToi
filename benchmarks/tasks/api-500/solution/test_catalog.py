from catalog import handle


def test_all():
    assert handle({})[0] == 200


def test_product_without_category():
    assert [p["id"] for p in handle({"category": "food"})[1]] == [2]


def test_bad_price_is_a_client_error():
    assert handle({"max_price": "abc"})[0] == 400
