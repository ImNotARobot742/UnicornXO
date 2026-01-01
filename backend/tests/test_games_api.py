from app.main import matchmaker


def test_create_game_via_matchmaker():
    g = matchmaker.create_game('alice')
    assert g.player_x == 'alice'
    assert g.player_o is None
    assert isinstance(g.state, list)
    assert matchmaker.get_game(g.id) is g

