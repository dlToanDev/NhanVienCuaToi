from catalog import handle


def test_all():
    assert handle({})[0] == 200
