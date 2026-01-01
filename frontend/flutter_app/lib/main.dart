import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
// Web-only helper import; uses conditional import to provide a stub on non-web platforms
import 'web_html_stub.dart' if (dart.library.html) 'dart:html' as html;

void main() => runApp(const MyApp());

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return const MaterialApp(
      home: HomePage(),
    );
  }
}

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  _HomePageState createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  // Networked game state
  String wsUrl = 'ws://localhost:8000/ws';
  WebSocketChannel? channel;
  String user = 'u${DateTime.now().millisecondsSinceEpoch % 1000}';
  String? gameId;

  // Game variant: 'classic' or 'ultimate'
  String variant = 'classic';

  // Classic board state
  List<String?> displayElement = List.filled(9, null);

  // Ultimate board state
  List<List<String?>> subgrids = List.generate(9, (_) => List<String?>.filled(9, null));
  List<String?> subgridOwner = List<String?>.filled(9, null);
  int? nextSubgrid;

  String status = 'Disconnected';

  int oScore = 0;
  int xScore = 0;

  @override
  void dispose() {
    channel?.sink.close();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _loadSavedName();
    // If running on web, check for game_id in URL and auto-join
    if (kIsWeb) {
      final qid = Uri.base.queryParameters['game_id'];
      if (qid != null && qid.isNotEmpty) {
        // schedule to run after first frame so dialogs can use Navigator
        WidgetsBinding.instance.addPostFrameCallback((_) { _maybeJoinFromUrl(qid); });
      }
    }
  }

  Future<void> _maybeJoinFromUrl(String qid) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final saved = prefs.getString('player_name');
      if (saved != null && saved.isNotEmpty) {
        setState(() => user = saved);
        // auto connect
        connect(gameId: qid);
      } else {
        // ask for name, then connect
        final nameController = TextEditingController(text: user);
        final result = await showDialog<String>(
          context: context,
          builder: (context) {
            return AlertDialog(
              title: const Text('Enter your name to join'),
              content: TextField(
                controller: nameController,
                autofocus: true,
                decoration: const InputDecoration(hintText: 'Player name'),
                textCapitalization: TextCapitalization.words,
              ),
              actions: [
                TextButton(onPressed: () => Navigator.of(context).pop(null), child: const Text('Cancel')),
                TextButton(onPressed: () => Navigator.of(context).pop(nameController.text.trim()), child: const Text('OK')),
              ],
            );
          },
        );
        if (result != null && result.isNotEmpty) {
          setState(() => user = result);
          try {
            await prefs.setString('player_name', result);
          } catch (_) {}
          connect(gameId: qid);
        }
      }
    } catch (e) {
      // ignore
    }
  }

  Future<void> _loadSavedName() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final saved = prefs.getString('player_name');
      if (saved != null && saved.isNotEmpty) {
        setState(() => user = saved);
      }
    } catch (e) {
      // ignore
    }
  }

  void connect({String? gameId}) {
    try {
      if (gameId != null) {
        this.gameId = gameId;
      }
      // close existing connection if any
      try { channel?.sink.close(); } catch (_) {}
      channel = WebSocketChannel.connect(Uri.parse(wsUrl));
      channel!.stream.listen((data) {
        final msg = jsonDecode(data as String) as Map<String, dynamic>;
        if (msg['type'] == 'start') {
          if (!mounted) return;
          _handleStartMessage(msg);
        } else if (msg['type'] == 'update') {
          if (!mounted) return;
          setState(() {
            status = 'Updated';
            if ((msg['variant'] ?? variant) == 'ultimate') {
              if (msg['subgrids'] != null) {
                subgrids = List<List<String?>>.from((msg['subgrids'] as List).map((g) => List<String?>.from((g as List).map((e) => e?.toString()))));
              }
              if (msg['subgrid_owner'] != null) {
                subgridOwner = List<String?>.from((msg['subgrid_owner'] as List).map((e) => e?.toString()));
              }
              nextSubgrid = msg['next_subgrid'] is int ? msg['next_subgrid'] as int : nextSubgrid;
            } else {
              displayElement = List<String?>.from((msg['state'] as List).map((e) => e?.toString()));
            }
          });
        } else if (msg['type'] == 'finished') {
          if (!mounted) return;
          setState(() {
            status = 'Finished: ${msg['result']}';
          });
          // show dialog
          if (mounted) {
            showDialog(context: context, builder: (_) {
              return AlertDialog(title: Text('Game finished: ${msg['result']}'), actions: [TextButton(onPressed: () { Navigator.of(context).pop(); }, child: const Text('OK'))]);
            });
          }
        } else if (msg['type'] == 'error') {
          if (!mounted) return;
          setState(() { status = 'Error: ${msg['message']}'; });
        }
      }, onError: (e) {
        if (!mounted) return;
        setState(() => status = 'Socket error: $e');
      }, onDone: () {
        if (!mounted) return;
        setState(() => status = 'Disconnected');
      });
      channel!.sink.add(jsonEncode({'type': 'join', 'user': user, if (this.gameId != null) 'game_id': this.gameId}));
      if (!mounted) return;
      setState(() { status = 'Connected as $user'; });
      // update URL on web if we have a game id
      if (kIsWeb && this.gameId != null) {
        try { html.window.history.replaceState(null, '', '?game_id=${this.gameId}'); } catch (_) {}
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => status = 'Connection failed: $e');
    }
  }

  void _handleStartMessage(Map<String, dynamic> msg) {
    // common
    setState(() {
      this.gameId = msg['game_id'] as String?;
      status = 'Joined game ${this.gameId}';
      variant = msg['variant'] ?? 'classic';
    });
    if (variant == 'classic') {
      setState(() { displayElement = List<String?>.from((msg['state'] as List).map((e) => e?.toString())); });
    } else {
      setState(() {
        subgrids = List<List<String?>>.from((msg['subgrids'] as List).map((g) => List<String?>.from((g as List).map((e) => e?.toString()))));
        subgridOwner = List<String?>.from((msg['subgrid_owner'] as List).map((e) => e?.toString()));
        nextSubgrid = msg['next_subgrid'] is int ? msg['next_subgrid'] as int : null;
      });
      // update URL on web
      if (kIsWeb && this.gameId != null) {
        try { html.window.history.replaceState(null, '', '?game_id=${this.gameId}'); } catch (_) {}
      }
    }
  }

  Future<void> _createGame() async {
    try {
      final uri = Uri.parse('http://127.0.0.1:8000/games');
      final res = await http.post(uri, headers: {'Content-Type': 'application/json'}, body: jsonEncode({'creator': user, 'variant': variant}));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body) as Map<String, dynamic>;
        final gid = data['game_id'] as String?;
        if (gid != null) {
          final link = 'http://127.0.0.1:5000/?game_id=$gid';

          // update browser URL (web only) and auto-join the creator
          if (kIsWeb) {
            try {
              html.window.history.replaceState(null, '', '?game_id=$gid');
            } catch (_) {}
          }
          // set local game id and connect immediately
          this.gameId = gid;
          connect(gameId: gid);

          // show invite dialog
          await showDialog(context: context, builder: (ctx) {
            return AlertDialog(
              title: const Text('Game created'),
              content: SelectableText('Game ID: $gid\nInvite link: $link'),
              actions: [
                TextButton(onPressed: () { Clipboard.setData(ClipboardData(text: link)); Navigator.of(ctx).pop(); ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Link copied to clipboard'))); }, child: const Text('Copy link')),
                TextButton(onPressed: () {
                  Navigator.of(ctx).pop();
                  if (kIsWeb) {
                    try { html.window.open(link, '_blank'); } catch (_) {}
                  } else {
                    // fallback: connect again
                    connect(gameId: gid);
                  }
                }, child: const Text('Open link')),
              ],
            );
          });
        }
      } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Failed to create game: ${res.statusCode}')));
      }
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error creating game: $e')));
    }
  }

  void disconnect() {
    try { channel?.sink.close(); } catch (_) {}
    setState(() {
      status = 'Disconnected';
      gameId = null;
      displayElement = List.filled(9, null);
      // reset ultimate state
      subgrids = List.generate(9, (_) => List<String?>.filled(9, null));
      subgridOwner = List<String?>.filled(9, null);
      nextSubgrid = null;
      // keep selected variant
    });
    // clear URL on web
    if (kIsWeb) {
      try { html.window.history.replaceState(null, '', html.window.location.pathname); } catch (_) {}
    }
  }

  Future<void> _askNameAndConnect() async {
    final nameController = TextEditingController(text: user);
    final result = await showDialog<String>(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('Enter your name'),
          content: TextField(
            controller: nameController,
            autofocus: true,
            decoration: const InputDecoration(hintText: 'Player name'),
            textCapitalization: TextCapitalization.words,
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(context).pop(null), child: const Text('Cancel')),
            TextButton(onPressed: () => Navigator.of(context).pop(nameController.text.trim()), child: const Text('OK')),
          ],
        );
      },
    );

    if (result != null && result.isNotEmpty) {
      setState(() => user = result);
      // persist
      try {
        final prefs = await SharedPreferences.getInstance();
        await prefs.setString('player_name', result);
      } catch (e) {
        // ignore
      }
    }

    connect();
  }

  void _tappedClassic(int index) {
    // send move to server (server will validate and broadcast updates)
    if (gameId == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Not in a game')));
      return;
    }
    if (displayElement[index] != null) {
      // cell taken
      return;
    }
    channel?.sink.add(jsonEncode({'type': 'move', 'game_id': gameId, 'cell': index}));
  }

  void _tappedUltimate(int subgrid, int cell) {
    if (gameId == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Not in a game')));
      return;
    }
    // enforce forced subgrid if set
    if (nextSubgrid != null && subgrid != nextSubgrid) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Must play in the forced subgrid')));
      return;
    }
    if (subgrids[subgrid][cell] != null) {
      return;
    }
    // first move constraint is enforced server-side; optional client check:
    if (subgrids.every((g) => g.every((c) => c == null)) && subgrid != cell) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('First move must have subgrid == cell')));
      return;
    }

    channel?.sink.add(jsonEncode({'type': 'move', 'game_id': gameId, 'subgrid': subgrid, 'cell': cell}));
  }

  Widget _buildBoardCell(int index) {
    return GestureDetector(
      onTap: () => _tappedClassic(index),
      child: Container(
        decoration: BoxDecoration(border: Border.all(color: Colors.white)),
        child: Center(
          child: FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(displayElement[index] ?? '', style: const TextStyle(color: Colors.white, fontSize: 64)),
          ),
        ),
      ),
    );
  }

  Widget _buildUltimateCell(int subgrid, int idx) {
    final val = subgrids[subgrid][idx];
    final disabled = nextSubgrid != null && subgrid != nextSubgrid;
    return GestureDetector(
      onTap: disabled ? null : () => _tappedUltimate(subgrid, idx),
      child: Container(
        decoration: BoxDecoration(border: Border.all(color: Colors.white24)),
        child: Center(
          child: AnimatedSwitcher(
            duration: const Duration(milliseconds: 180),
            transitionBuilder: (child, anim) => ScaleTransition(scale: anim, child: child),
            child: Text(val ?? '', key: ValueKey(val ?? ''), style: TextStyle(color: disabled ? Colors.white30 : Colors.white, fontSize: 24)),
          ),
        ),
      ),
    );
  }

  Widget _buildMiniBoard(int sidx) {
    final owned = subgridOwner[sidx];
    final forced = nextSubgrid != null && nextSubgrid == sidx;
    final disabled = nextSubgrid != null && nextSubgrid != sidx;

    return AbsorbPointer(
      absorbing: disabled,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 250),
        decoration: BoxDecoration(
          border: Border.all(color: forced ? Colors.yellow : Colors.white24, width: forced ? 3 : 1),
          color: owned != null ? Colors.white.withOpacity(0.04) : Colors.transparent,
        ),
        child: Stack(
          children: [
            GridView.count(
              crossAxisCount: 3,
              physics: const NeverScrollableScrollPhysics(),
              shrinkWrap: true,
              children: List.generate(9, (i) => _buildUltimateCell(sidx, i)),
            ),
            if (owned != null)
              Center(
                child: AnimatedOpacity(
                  duration: const Duration(milliseconds: 250),
                  opacity: 1.0,
                  child: Text(owned, style: const TextStyle(fontSize: 48, color: Colors.white, fontWeight: FontWeight.bold)),
                ),
              ),
            if (disabled)
              Positioned.fill(child: Container(color: Colors.black.withOpacity(0.35))),
          ],
        ),
      ),
    );
  }

  Widget _buildUltimateBoard() {
    return GridView.count(
      crossAxisCount: 3,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      children: List.generate(9, (i) {
        return Padding(padding: const EdgeInsets.all(4), child: AspectRatio(aspectRatio: 1, child: _buildMiniBoard(i)));
      }),
    );
  }

  void _clearScoreBoard() {
    setState(() {
      xScore = 0;
      oScore = 0;
      displayElement = List.filled(9, null);
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.indigo[900],
      body: SingleChildScrollView(
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 12),
      child: Column(
        children: <Widget>[
          // Scoreboard
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                Padding(
                  padding: const EdgeInsets.all(12.0),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: <Widget>[
                      const Text(
                        'Player X',
                        style: TextStyle(fontSize: 20,
                            fontWeight: FontWeight.bold,
                            color: Colors.white),
                      ),
                      Text(
                        xScore.toString(),
                        style: const TextStyle(fontSize: 20,color: Colors.white),
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.all(12.0),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: <Widget>[
                      const Text('Player O', style: TextStyle(fontSize: 20,
                          fontWeight: FontWeight.bold,
                          color: Colors.white)
                      ),
                      Text(
                        oScore.toString(),
                        style: const TextStyle(fontSize: 20,color: Colors.white),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),

          // Controls
          Padding(
            padding: const EdgeInsets.all(8.0),
            child: Wrap(alignment: WrapAlignment.center, spacing: 8, runSpacing: 6, children: [
              IconButton(icon: const Icon(Icons.info_outline, color: Colors.white), onPressed: () {
                showDialog(context: context, builder: (_) {
                  return AlertDialog(
                    title: const Text('Game rules'),
                    content: const Text('Ultimate Tic-Tac-Toe rules (placeholder).\n\n- The board is 9x9, composed of nine 3x3 subgrids.\n- A move in subgrid S at cell C forces the next player to play in subgrid C.\n- First move must have subgrid == cell.\n(Full rules to be refined.)'),
                    actions: [TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('OK'))],
                  );
                });
              }),
              const SizedBox(width: 6),
              Text('User: $user', style: const TextStyle(color: Colors.white)),
              const SizedBox(width: 8),
              DropdownButton<String>(value: variant, dropdownColor: Colors.black87, style: const TextStyle(color: Colors.white), items: const [DropdownMenuItem(value: 'classic', child: Text('Classic')), DropdownMenuItem(value: 'ultimate', child: Text('Ultimate'))], onChanged: (v) { if (v != null) setState(() => variant = v); }),
              const SizedBox(width: 8),
              ElevatedButton(onPressed: _askNameAndConnect, child: const Text('Connect')),
              const SizedBox(width: 8),
              ElevatedButton(onPressed: _createGame, child: const Text('Create Game')),
              const SizedBox(width: 8),
              ElevatedButton(onPressed: disconnect, child: const Text('Reset')),
              const SizedBox(width: 8),
              Text('Status: $status', style: const TextStyle(color: Colors.white)),
            ]),
          ),

          // Board: constrained to a centered square that scales to screen size
          LayoutBuilder(builder: (context, constraints) {
            final double maxWidth = constraints.maxWidth;
            // Use up to 90% of width on small screens, capped at 540px
            final double size = (maxWidth * 0.9).clamp(0, 540);
            final double boardSize = size;
            return Center(
              child: SizedBox(
                width: boardSize,
                height: boardSize,
                child: variant == 'classic'
                  ? GridView.count(
                      crossAxisCount: 3,
                      childAspectRatio: 1.0,
                      physics: const NeverScrollableScrollPhysics(),
                      children: List.generate(9, (i) => _buildBoardCell(i)),
                    )
                  : _buildUltimateBoard(),
              ),
            );
          }),

          if (variant == 'ultimate')
            Padding(padding: const EdgeInsets.symmetric(vertical: 8), child: Text('Forced subgrid: ${nextSubgrid != null ? nextSubgrid : "Any"}', style: const TextStyle(color: Colors.white70))),

          // Footer button
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    foregroundColor: Colors.white, backgroundColor: Colors.red, // foreground
                  ),
                  onPressed: () { _clearScoreBoard(); },
                  child: const Text("Clear Score Board"),
                )
              ],
            ),
          ),
        ],
      ),
    ),
  ),
    );
  }
}
