from app.game_manager import Game


def test_play_sequence_x_wins():
    g = Game('alice', 'bob')
    assert g.next_turn == 'alice'
    g.play_move('alice', 0)
    g.play_move('bob', 3)
    g.play_move('alice', 1)
    g.play_move('bob', 4)
    g.play_move('alice', 2)
    assert g.is_finished()
    assert g.result == 'x'
