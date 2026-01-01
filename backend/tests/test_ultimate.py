from app.game_manager import UltimateGame
import pytest


def test_first_move_constraint():
    g = UltimateGame('alice', 'bob')
    assert g.next_turn == 'alice'
    # first move must have subgrid == cell
    with pytest.raises(ValueError):
        g.play_move('alice', subgrid=0, cell=1)
    # correct first move
    res = g.play_move('alice', subgrid=0, cell=0)
    assert g.move_count == 1
    assert g.next_subgrid == 0
    assert g.next_turn == 'bob'


def test_forced_next_subgrid_enforcement():
    g = UltimateGame('alice', 'bob')
    g.play_move('alice', 0, 0)  # forces subgrid 0
    # bob must play in subgrid 0
    with pytest.raises(ValueError):
        g.play_move('bob', 1, 0)
    # allowed
    g.play_move('bob', 0, 1)
    assert g.next_subgrid == 1


def test_play_into_won_subgrid_allowed_and_meta_win():
    g = UltimateGame('alice', 'bob')
    # set subgrid owners directly to simulate progress
    g.subgrid_owner[0] = 'X'
    g.subgrid_owner[1] = 'X'
    g.subgrid_owner[2] = 'X'
    # evaluate meta
    g._evaluate_meta()
    assert g.is_finished()
    assert g.result == 'x'


def test_play_in_owned_subgrid_allowed():
    g = UltimateGame('alice', 'bob')
    # make first move valid
    g.play_move('alice', 0, 0)
    # artificially set owner of subgrid 0
    g.subgrid_owner[0] = 'X'
    # bob is forced to play in subgrid 0
    # ensure there is an empty cell
    assert g.subgrids[0][5] is None
    g.play_move('bob', 0, 5)
    assert g.subgrids[0][5] == 'O'