import sys
import asyncio
import inspect
# Compatibility shim: replace asyncio.iscoroutinefunction with inspect.iscoroutinefunction
# to avoid DeprecationWarning coming from third-party libs (e.g., starlette) on Python 3.14+
try:
    if sys.version_info >= (3, 14):
        asyncio.iscoroutinefunction = inspect.iscoroutinefunction
except Exception:
    pass

from typing import Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from .game_manager import Matchmaker, GameMessage
import uvicorn

app = FastAPI(title="XO - TicTacToe Backend (FastAPI)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

matchmaker = Matchmaker()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post('/games')
async def create_game(payload: Dict[str, str]):
    """Create a new game. Returns game id and variant."""
    creator = payload.get('creator') or 'anon'
    variant = payload.get('variant') or 'classic'
    game = matchmaker.create_game(creator, variant=variant)
    # persist immediately
    try:
        matchmaker.save_game(game)
    except Exception:
        pass
    return {'game_id': game.id, 'variant': variant}


@app.get('/games/{game_id}')
async def get_game(game_id: str):
    gm = matchmaker.get_game(game_id)
    if not gm:
        raise HTTPException(status_code=404, detail='game not found')
    # classic game
    if hasattr(gm, 'state'):
        return {'game_id': gm.id, 'player_x': gm.player_x, 'player_o': gm.player_o, 'state': gm.state, 'result': gm.result, 'variant': 'classic'}
    # ultimate game
    return {
        'game_id': gm.id,
        'player_x': gm.player_x,
        'player_o': gm.player_o,
        'subgrids': getattr(gm, 'subgrids', None),
        'subgrid_owner': getattr(gm, 'subgrid_owner', None),
        'next_subgrid': getattr(gm, 'next_subgrid', None),
        'result': getattr(gm, 'result', None),
        'variant': 'ultimate'
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket entry point.
    Protocol (simple JSON messages):
      - {"type":"join","user":"alice", "game_id": "g..."}
      - {"type":"move","game_id":...,"cell":0}
    Server sends GameMessage objects as dicts.
    """
    await websocket.accept()
    player_id = None
    ws_id = id(websocket)
    try:
        # Expect a join message first
        data = await websocket.receive_json()
        if data.get("type") != "join":
            await websocket.close(code=4001)
            return
        player_id = data.get("user") or f"p{ws_id}"
        requested_game = data.get("game_id")
        game = None
        if requested_game:
            # try to join or reattach to specific game
            game = matchmaker.add_waiting_player(player_id, websocket, game_id=requested_game)
            if not game:
                # inform client that game not found or full, then close
                await websocket.send_json({"type": "error", "message": "game not found or full"})
                await websocket.close(code=4004)
                return
        else:
            # normal matchmaking (join queue)
            game = matchmaker.add_waiting_player(player_id, websocket)
        # If game is returned, it means two players matched immediately or reattached
        if game:
            # send initial state to both players (handle classic and ultimate)
            if hasattr(game, 'state'):
                await game.broadcast({"type": "start", "game_id": game.id, "state": game.state, "you": player_id, "variant": "classic"})
            else:
                await game.broadcast({"type": "start", "game_id": game.id, "subgrids": game.subgrids, "subgrid_owner": game.subgrid_owner, "next_subgrid": game.next_subgrid, "you": player_id, "variant": "ultimate"})

        # Main receive loop
        while True:
            msg = await websocket.receive_json()
            if msg.get("type") == "move":
                game_id = msg.get("game_id")
                gm = matchmaker.get_game(game_id)
                if not gm:
                    await websocket.send_json({"type": "error", "message": "game not found"})
                    continue
                try:
                    # handle ultimate vs classic
                    if hasattr(gm, 'subgrids'):
                        subgrid = msg.get('subgrid')
                        cell = msg.get('cell')
                        if subgrid is None or cell is None:
                            raise ValueError('subgrid and cell required for ultimate variant')
                        update = gm.play_move(player_id, int(subgrid), int(cell))
                        # persist
                        try: matchmaker.save_game(gm)
                        except Exception: pass
                        # broadcast updated ultimate state
                        await gm.broadcast({"type": "update", "game_id": gm.id, "subgrids": gm.subgrids, "subgrid_owner": gm.subgrid_owner, "next_subgrid": gm.next_subgrid, "last_move": {"subgrid": subgrid, "cell": cell}, "variant": "ultimate"})
                    else:
                        cell = msg.get("cell")
                        update = gm.play_move(player_id, int(cell))
                        try: matchmaker.save_game(gm)
                        except Exception: pass
                        await gm.broadcast({"type": "update", "game_id": gm.id, "state": gm.state, "last_move": cell})
                except ValueError as e:
                    await websocket.send_json({"type": "error", "message": str(e)})
                    continue

                if gm.is_finished():
                    await gm.broadcast({"type": "finished", "game_id": gm.id, "result": gm.result})
                    # keep finished games persisted for now
                    pass
            else:
                await websocket.send_json({"type": "error", "message": "unknown message type"})

    except WebSocketDisconnect:
        # remove player from any waiting queue or mark disconnected
        matchmaker.handle_disconnect(player_id, websocket)
    except Exception as e:
        # log and close
        print("ws error:", e)
        try:
            await websocket.close()
        except Exception:
            pass


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
