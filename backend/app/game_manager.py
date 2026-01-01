from typing import Dict, List, Optional, Any
import asyncio
import json
import time


class Game:
    def __init__(self, player_x: str, player_o: Optional[str] = None):
        # use time.time() for ID generation to avoid relying on an event loop
        self.id = f"g{int(time.time()*1000)}"
        self.player_x = player_x
        self.player_o = player_o
        self.state = [None] * 9
        self.next_turn = player_x
        self.winner = None
        self.result = None  # 'x'|'o'|'draw'
        self.sockets: Dict[str, Any] = {}

    def attach_socket(self, player_id: str, websocket):
        self.sockets[player_id] = websocket

    def add_player(self, player_id: str) -> bool:
        """Add a second player to the game if available. Returns True if added."""
        if self.player_o is None and player_id != self.player_x:
            self.player_o = player_id
            return True
        return False

    def is_joinable(self) -> bool:
        return self.player_o is None

    def to_dict(self):
        return {"id": self.id, "player_x": self.player_x, "player_o": self.player_o, "state": self.state, "next_turn": self.next_turn, "result": self.result}

    def play_move(self, player: str, cell: int):
        if self.result is not None:
            raise ValueError("game already finished")
        if player != self.next_turn:
            raise ValueError("not your turn")
        if not (0 <= cell < 9):
            raise ValueError("cell out of range")
        if self.state[cell] is not None:
            raise ValueError("cell already taken")
        mark = 'X' if player == self.player_x else 'O'
        self.state[cell] = mark
        # swap turn
        self.next_turn = self.player_o if self.next_turn == self.player_x else self.player_x
        # check winner
        self._evaluate()
        return self.to_dict()

    def _evaluate(self):
        lines = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for a,b,c in lines:
            if self.state[a] and self.state[a] == self.state[b] == self.state[c]:
                self.winner = self.state[a]
                self.result = 'x' if self.winner == 'X' else 'o'
                return
        if all(cell is not None for cell in self.state):
            self.result = 'draw'

    def is_finished(self):
        return self.result is not None

    async def broadcast(self, payload: Dict):
        # send payload to all connected sockets
        for ws in list(self.sockets.values()):
            try:
                await ws.send_json(payload)
            except Exception:
                pass


class Matchmaker:
    def __init__(self):
        from .db import engine, Base
        from .models import GameModel
        # ensure DB tables exist
        try:
            if engine is not None and Base is not None:
                Base.metadata.create_all(bind=engine)
        except Exception:
            pass
        self.waiting: List[tuple] = []  # list of (player_id, websocket)
        self.games: Dict[str, Game] = {}
        # load persisted games if DB available
        try:
            from .db import SessionLocal
            if SessionLocal is not None:
                session = SessionLocal()
                for row in session.query(GameModel).all():
                    payload = row.payload or {}
                    variant = row.variant or 'classic'
                    if variant == 'ultimate':
                        g = UltimateGame(player_x=payload.get('player_x', 'anon'))
                        # hydrate fields
                        g.id = row.id
                        g.player_o = payload.get('player_o')
                        g.subgrids = payload.get('subgrids', [[None]*9 for _ in range(9)])
                        g.subgrid_owner = payload.get('subgrid_owner', [None]*9)
                        g.next_subgrid = payload.get('next_subgrid')
                        g.next_turn = payload.get('next_turn', g.player_x)
                        g.move_count = payload.get('move_count', 0)
                        g.result = payload.get('result')
                        self.games[g.id] = g
                    else:
                        g = Game(player_x=payload.get('player_x', 'anon'))
                        g.id = row.id
                        g.player_o = payload.get('player_o')
                        g.state = payload.get('state', [None]*9)
                        g.next_turn = payload.get('next_turn', g.player_x)
                        g.result = payload.get('result')
                        self.games[g.id] = g
                session.close()
        except Exception:
            # ignore DB load errors during startup
            pass

    def save_game(self, game):
        try:
            from .db import SessionLocal
            from .models import GameModel
            session = SessionLocal()
            payload = {}
            variant = 'classic'
            if hasattr(game, 'subgrids'):
                variant = 'ultimate'
                payload = {
                    'player_x': game.player_x,
                    'player_o': game.player_o,
                    'subgrids': game.subgrids,
                    'subgrid_owner': game.subgrid_owner,
                    'next_subgrid': game.next_subgrid,
                    'next_turn': game.next_turn,
                    'move_count': game.move_count,
                    'result': game.result,
                }
            else:
                payload = {
                    'player_x': game.player_x,
                    'player_o': game.player_o,
                    'state': game.state,
                    'next_turn': game.next_turn,
                    'result': game.result,
                }
            gm = session.query(GameModel).get(game.id)
            if gm is None:
                gm = GameModel(id=game.id, variant=variant, creator=game.player_x, payload=payload, result=game.result)
                session.add(gm)
            else:
                gm.payload = payload
                gm.result = game.result
                gm.variant = variant
            session.commit()
            session.close()
        except Exception:
            pass

    def add_waiting_player(self, player_id: str, websocket, game_id: Optional[str] = None) -> Optional[Game]:
        """
        If game_id is provided, try to join that game (or reattach if same player).
        Otherwise, use queue-based matchmaking.
        Returns the Game if a match is made or reattached, otherwise None.
        """
        # If attempting to join specific game
        if game_id:
            gm = self.games.get(game_id)
            if not gm:
                return None
            # Reattach if same player
            if player_id == gm.player_x or player_id == gm.player_o:
                gm.attach_socket(player_id, websocket)
                return gm
            # If slot available, add player as player_o
            if gm.is_joinable():
                added = gm.add_player(player_id)
                gm.attach_socket(player_id, websocket)
                self.games[gm.id] = gm
                return gm
            # otherwise game full
            return None

        # Ensure player not already waiting
        for p, ws in self.waiting:
            if p == player_id:
                # replace socket
                return None
        if self.waiting:
            opponent, ows = self.waiting.pop(0)
            game = Game(player_x=opponent, player_o=player_id)
            game.attach_socket(opponent, ows)
            game.attach_socket(player_id, websocket)
            self.games[game.id] = game
            return game
        else:
            self.waiting.append((player_id, websocket))
            return None

    def get_game(self, game_id: str) -> Optional[Game]:
        return self.games.get(game_id)

    def remove_game(self, game_id: str):
        if game_id in self.games:
            del self.games[game_id]

    def create_game(self, creator_id: str, variant: str = 'classic'):
        """Create a game. If variant=='ultimate' create an UltimateGame, else classic Game."""
        if variant == 'ultimate':
            game = UltimateGame(player_x=creator_id)
        else:
            game = Game(player_x=creator_id)
        self.games[game.id] = game
        return game
    def handle_disconnect(self, player_id: Optional[str], websocket):
        # remove from waiting queue if present
        self.waiting = [pair for pair in self.waiting if pair[1] is not websocket]
        # detach socket from any games but do NOT delete the game; allow rejoin later
        for gid, g in list(self.games.items()):
            for pid, ws in list(g.sockets.items()):
                if ws is websocket:
                    del g.sockets[pid]
            # keep the game in self.games so it persists across connections


class UltimateGame:
    """Ultimate Tic-Tac-Toe: 9 subgrids of 3x3 each. A move specifies subgrid and cell.

    Rules implemented:
      - First move must have subgrid == cell (Option A)
      - After a move in (s, c), the next player must play in subgrid c.
      - Subgrids can be won (owner 'X' or 'O') or drawn ('D'), but moves into a won
        subgrid are still allowed (design choice per spec).
      - The game is won when a player owns three subgrids in a row on the 3x3 meta-board.
    """
    def __init__(self, player_x: str, player_o: Optional[str] = None):
        self.id = f"g{int(time.time()*1000)}"
        self.player_x = player_x
        self.player_o = player_o
        # nine subgrids, each 9 cells
        self.subgrids: List[List[Optional[str]]] = [[None] * 9 for _ in range(9)]
        # owner per subgrid: 'X'|'O'|'D'|None
        self.subgrid_owner: List[Optional[str]] = [None] * 9
        self.next_turn = player_x
        self.next_subgrid: Optional[int] = None
        self.winner = None
        self.result = None
        self.sockets: Dict[str, Any] = {}
        self.move_count = 0

    def attach_socket(self, player_id: str, websocket):
        self.sockets[player_id] = websocket

    def add_player(self, player_id: str) -> bool:
        if self.player_o is None and player_id != self.player_x:
            self.player_o = player_id
            return True
        return False

    def is_joinable(self) -> bool:
        return self.player_o is None

    def to_dict(self):
        return {
            "id": self.id,
            "player_x": self.player_x,
            "player_o": self.player_o,
            "subgrids": self.subgrids,
            "subgrid_owner": self.subgrid_owner,
            "next_turn": self.next_turn,
            "next_subgrid": self.next_subgrid,
            "result": self.result,
        }

    def play_move(self, player: str, subgrid: int, cell: int):
        if self.result is not None:
            raise ValueError("game already finished")
        if player != self.next_turn:
            raise ValueError("not your turn")
        if not (0 <= subgrid < 9) or not (0 <= cell < 9):
            raise ValueError("subgrid/cell out of range")
        # first move constraint
        if self.move_count == 0 and subgrid != cell:
            raise ValueError("first move must have subgrid == cell")
        # enforced next_subgrid if set
        if self.move_count > 0 and self.next_subgrid is not None and subgrid != self.next_subgrid:
            raise ValueError("must play in the forced subgrid")
        if self.subgrids[subgrid][cell] is not None:
            raise ValueError("cell already taken")
        mark = 'X' if player == self.player_x else 'O'
        self.subgrids[subgrid][cell] = mark
        self.move_count += 1

        # Evaluate local subgrid (only set owner if not already owned)
        if self.subgrid_owner[subgrid] is None:
            self._evaluate_subgrid_owner(subgrid)

        # set next forced subgrid (per rules, even if that subgrid is owned or full, it remains forced)
        self.next_subgrid = cell

        # swap turn
        self.next_turn = self.player_o if self.next_turn == self.player_x else self.player_x

        # evaluate meta-board for overall winner
        self._evaluate_meta()
        return self.to_dict()

    def _evaluate_subgrid_owner(self, sidx: int):
        grid = self.subgrids[sidx]
        lines = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for a,b,c in lines:
            if grid[a] and grid[a] == grid[b] == grid[c]:
                self.subgrid_owner[sidx] = grid[a]
                return
        if all(cell is not None for cell in grid):
            self.subgrid_owner[sidx] = 'D'

    def _evaluate_meta(self):
        lines = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for a,b,c in lines:
            if self.subgrid_owner[a] and self.subgrid_owner[a] == self.subgrid_owner[b] == self.subgrid_owner[c] and self.subgrid_owner[a] in ('X','O'):
                self.winner = self.subgrid_owner[a]
                self.result = 'x' if self.winner == 'X' else 'o'
                return
        # if all subgrids assigned and no winner, it's a draw
        if all(owner is not None for owner in self.subgrid_owner):
            self.result = 'draw'

    def is_finished(self):
        return self.result is not None

    async def broadcast(self, payload: Dict):
        for ws in list(self.sockets.values()):
            try:
                await ws.send_json(payload)
            except Exception:
                pass


class GameMessage:
    def __init__(self, t: str, payload: Dict):
        self.type = t
        self.payload = payload

    def to_dict(self):
        return {"type": self.type, **self.payload}
