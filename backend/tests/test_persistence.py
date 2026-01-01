import pytest
from app.game_manager import Matchmaker


try:
    from app.db import SessionLocal
    from app.models import GameModel
    DB_AVAILABLE = (SessionLocal is not None) and (GameModel is not None)
except Exception:
    DB_AVAILABLE = False


@pytest.mark.skipif(not DB_AVAILABLE, reason='SQLAlchemy not available in this environment')
def test_create_and_persist_ultimate_game():
    mm = Matchmaker()
    g = mm.create_game('alice', variant='ultimate')
    # save
    mm.save_game(g)
    # check DB
    session = SessionLocal()
    row = session.query(GameModel).get(g.id)
    assert row is not None
    assert row.variant == 'ultimate'
    assert row.payload is not None
    session.close()


@pytest.mark.skipif(not DB_AVAILABLE, reason='SQLAlchemy not available in this environment')
def test_persist_after_move():
    mm = Matchmaker()
    g = mm.create_game('bob', variant='ultimate')
    mm.save_game(g)
    g.play_move('bob', 0, 0)
    mm.save_game(g)
    session = SessionLocal()
    row = session.query(GameModel).get(g.id)
    assert row is not None
    assert row.payload['move_count'] == 1
    session.close()