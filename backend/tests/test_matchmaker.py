from app.game_manager import Matchmaker


def test_create_join_and_reattach():
    mm = Matchmaker()
    # creator creates a game
    g = mm.create_game('alice')
    assert g.player_x == 'alice'
    assert g.player_o is None

    # another player joins using game id
    dummy_ws1 = object()
    joined = mm.add_waiting_player('bob', dummy_ws1, game_id=g.id)
    assert joined is not None
    assert joined.player_o == 'bob'

    # simulate reconnect (reattach) by alice with a new websocket
    dummy_ws2 = object()
    reatt = mm.add_waiting_player('alice', dummy_ws2, game_id=g.id)
    assert reatt is not None
    assert 'alice' in reatt.sockets
    assert reatt.sockets['alice'] is dummy_ws2
