# AI Chess Engine — In-Depth Documentation

A complete, from-scratch chess engine written in pure Python. It enforces the
full rules of chess, generates only legal moves, and plays against you using a
classic game-tree search (negamax + alpha-beta pruning) guided by a hand-crafted
evaluation function. The original front-end is a `pygame` desktop window; this
repository now also ships a **Streamlit dashboard** that visualises how the AI
"thinks".

---

## 1. Motivation — why this project exists

Chess is the classic proving ground for game-AI because it sits in a sweet spot:
the rules are strict and finite, yet the game tree is astronomically large
(~10^120 possible games). That forces you to learn and combine several core
computer-science ideas in one place:

- **State modelling** — representing a board, pieces, turns and special rules.
- **Legal-move generation** — the surprisingly hard part: pins, checks,
  castling, en-passant and promotion all interact.
- **Adversarial search** — looking ahead through moves and counter-moves.
- **Pruning & optimisation** — alpha-beta and caching to search deeper, faster.
- **Heuristic evaluation** — turning a position into a single number.

The goal here is educational: build every layer yourself (no `python-chess`
library doing the hard work) so the mechanics are fully visible and hackable.

---

## 2. High-level architecture

```
                 ┌────────────────────────┐        ┌────────────────────────┐
   User input →  │  chessMain.py (pygame) │   or   │  app.py (Streamlit)    │  ← browser
                 │  - draws board/pieces  │        │  - HTML board          │
                 │  - mouse/keyboard      │        │  - heatmaps & charts   │
                 └───────────┬────────────┘        └───────────┬────────────┘
                             │  calls the SAME engine          │
                             ▼                                  ▼
                 ┌─────────────────────────────────────────────────────────┐
                 │  chessEngine.py                                          │
                 │  - GameState: board, turn, make/undo, move log          │
                 │  - legal move generation (pins, checks, castling, ...)  │
                 │  - Move / CastleRights helper classes                    │
                 └───────────────────────────┬─────────────────────────────┘
                                             ▼
                 ┌─────────────────────────────────────────────────────────┐
                 │  smartMoveFinder.py  (the "AI brain")                    │
                 │  - scoreBoard(): material + piece-square + endgame       │
                 │  - findMoveNegaMaxAlphaBeta(): the search                │
                 │  - transposition cache                                   │
                 └─────────────────────────────────────────────────────────┘
```

The important design decision: **the UI is separated from the engine**. Both the
pygame game and the Streamlit dashboard import the exact same `GameState`,
`Move` and `findBestMove` — they only differ in how they draw the board and read
input.

---

## 3. File-by-file walkthrough

### `chessEngine.py` — the rules

The heart of the project. Nothing here knows about pixels or the AI; it only
knows chess.

- **Board representation.** An 8×8 list of 2-character strings. `"wp"` is a white
  pawn, `"bK"` a black king, `"--"` an empty square. Row 0 is Black's back rank
  (top of the board), row 7 is White's.

- **`GameState`** holds everything about a position:
  - `board`, `whiteToMove`
  - king locations (kept up to date so check-detection is fast)
  - `moveLog` (enables undo and animation)
  - `enPassantPossible` and a log of it (so undo restores it correctly)
  - `currentCastlingRight` + a `castleRightsLog` of `CastleRights` objects
  - `checkmate` / `stalemate` flags

- **`makeMove(move)` / `undoMove()`** apply and reverse a move, including the
  fiddly special cases: en-passant removes the captured pawn from a *different*
  square; promotion swaps a pawn for a queen; castling moves the rook too. Every
  make pushes onto the logs; every undo pops them — this symmetry is what lets
  the search explore millions of positions and cleanly rewind.

- **Legal-move generation** is done in two stages:
  1. `getAllPossibleMoves()` asks each piece for its pseudo-legal moves via a
     dispatch table `moveFunctions = {'p': getPawnMoves, 'R': getRookMoves, ...}`.
  2. `getValidMoves()` filters those down to *legal* moves using
     **`checkForPinsAndChecks()`**, which scans outward from the king in all 8
     directions (plus knight jumps) to find:
     - **checks** — pieces currently attacking the king, and
     - **pins** — friendly pieces that may not move off the line to the king.

     If the king is in check, only moves that block, capture the checker, or move
     the king are kept. A double-check forces a king move. If no legal moves
     remain, it's **checkmate** (if in check) or **stalemate** (if not).

- **`Move`** encapsulates a single move: start/end squares, the moved and
  captured pieces, and flags (`isPawnPromotion`, `isenPassantMove`,
  `isCastleMove`). It builds a `moveID` used by `__eq__` so a UI-constructed move
  can be matched against the engine's validated move list. `getChessNotation()`
  converts coordinates to algebraic-ish notation (e.g. `e2e4`).

### `smartMoveFinder.py` — the AI brain

- **Evaluation — `scoreBoard(gs)`.** Returns a single number; **positive = White
  is better, negative = Black is better**. It sums:
  - **Material**: `{K:0, Q:9, R:5, B:3, N:3, p:1}`.
  - **Piece-square tables**: per-square bonuses (the `knightScores`,
    `bishopScores`, … 8×8 grids). These encode chess wisdom like "knights are
    strong in the centre, poor in the corners" and "advanced pawns are worth
    more". Black's tables are the White tables flipped (`[::-1]`).
  - **Endgame heuristic** (`isEndgame`): when few pieces remain, it rewards
    driving the enemy king toward the edge — the standard way to force mate.
  - Terminal positions short-circuit to ±`CHECKMATE (1000)` or `STALEMATE (0)`.

- **Search — `findMoveNegaMaxAlphaBeta(...)`.** A **negamax** formulation of
  minimax: instead of separate min/max code, it negates the score each ply
  (`score = -findMove(...)`) and always maximises, using a `turnMultiplier`
  (+1 for White, −1 for Black) so the same code serves both sides.
  - **Alpha-beta pruning** carries a `[alpha, beta]` window; when
    `alpha >= beta` the branch can't affect the result and is cut off, often
    eliminating huge swaths of the tree.
  - **`DEPTH = 4`** — it looks four plies (half-moves) ahead by default.
  - **Transposition cache** — a dict remembering scores for positions already
    evaluated, so identical positions reached by different move orders aren't
    recomputed. *(See "Bug fixes" below — the cache key was corrected to include
    search depth.)*
  - The chosen move is stored in a module-level `nextMove` and returned to the
    caller via a queue.

- **`findBestMove(gs, validMoves, returnQueue)`** shuffles the moves (so equal
  positions vary), runs the search, and puts the best move on the queue. In the
  desktop game this runs in a **separate `multiprocessing.Process`** so the UI
  stays responsive while the AI thinks (and can be terminated on undo/reset).

### `chessMain.py` — the pygame front-end

The desktop driver loop:

- Loads piece PNGs, sets a 512×512 window, plays a move sound.
- Translates mouse clicks into board coordinates, collects a
  from-square + to-square, builds a `Move`, and validates it against
  `getValidMoves()`.
- Highlights the selected square and legal destinations, draws a red border on a
  king in check, and **animates** the sliding piece.
- Keyboard: **`Z`** undoes, **`R`** resets.
- Runs the AI in a background process and applies its move when ready.
- Shows "checkmate"/"stalemate" text when the game ends.

### `app.py` — the Streamlit dashboard (added in this repo copy)

A browser front-end over the identical engine. It exists to make the AI's
*numbers* visible:

- **Play tab** — an HTML/CSS board (using the same piece images and colours as
  the pygame game). You click a piece, then a highlighted destination; the AI
  replies. A move log and status line are shown alongside.
- **Live evaluation tab** — the current `scoreBoard()` value as a metric and a
  White-vs-Black advantage bar, plus material counts, game phase, and a
  **per-square contribution heatmap** (red helps White, blue helps Black) — a
  direct visualisation of what the evaluation function is summing.
- **Piece-square tables tab** — heatmaps of the five piece tables the AI uses.
- **About tab** — a short recap.

The sidebar lets you pick the **AI search depth (1–4)**, trading strength for
speed, and start a new game.

---

## 4. Algorithms in one paragraph each

**Minimax / Negamax.** Chess is a zero-sum, perfect-information game. Minimax
assumes both sides play optimally: you pick the move that maximises your score
assuming the opponent then minimises it, recursively, down to a fixed depth.
Negamax is the same algorithm written compactly by exploiting
`max(a, b) = -min(-a, -b)` — one code path, flipped signs each ply.

**Alpha-beta pruning.** An exact optimisation of minimax. `alpha` is the best
score the maximiser can already guarantee; `beta` the best the minimiser can.
Once a node proves it can't beat what the parent already has (`alpha >= beta`),
its remaining children are irrelevant and are skipped. With good move ordering
this can roughly *square* the search depth reachable in the same time.

**Piece-square tables.** A cheap, static way to inject positional knowledge: for
each piece type, a table gives a bonus for standing on each square. It costs one
array lookup per piece but meaningfully improves play (development, centre
control, pawn advancement) without any extra search.

---

## 5. How to run

### Option A — Desktop game (pygame)
Double-click **`AI Chess Engine.lnk`** (or **`Play-Chess.bat`**). The launcher
checks for Python, installs `pygame` only if it's missing, then starts the game.
Play White with the mouse; press **Z** to undo, **R** to reset.

Manual equivalent:
```bat
pip install -r requirements.txt
python chessMain.py
```

### Option B — Streamlit dashboard (browser)
Double-click **`AI Chess Dashboard.lnk`** (or **`Run-Dashboard.bat`**). It
installs the web dependencies only if missing, then opens the dashboard at
`http://localhost:8501`.

Manual equivalent:
```bat
pip install -r requirements-dashboard.txt
streamlit run app.py
```

**Requirements:** Python 3.x on your PATH. The desktop game needs `pygame`; the
dashboard needs `streamlit`, `matplotlib`, `numpy`, `pandas`. Both launchers
handle installation automatically.

---

## 6. Controls & rules notes

- You always play **White**; the AI plays **Black** (`playerOne=True`,
  `playerTwo=False` in `chessMain.py`).
- Pawns **auto-promote to a Queen** (the engine doesn't offer under-promotion).
- Castling, en-passant, checks, pins, checkmate and stalemate are all fully
  implemented.

---

## 7. Bug fixes applied in this copy

- **Transposition-cache key.** `findMoveNegaMaxAlphaBeta` cached scores keyed on
  `board + side-to-move` only. Because a stored score is valid *only for the
  depth it was computed at*, a shallow-depth score could be wrongly reused for a
  deeper node, degrading the AI's move quality. The key now also includes the
  remaining search `depth`, so cache hits are sound. (In `smartMoveFinder.py`.)

---

## 8. Ideas for extending it

- **Iterative deepening + move ordering** (search captures/checks first) to make
  alpha-beta prune far more.
- **Quiescence search** to avoid the "horizon effect" (stopping mid-capture).
- A real **transposition table** with Zobrist hashing and exact/lower/upper
  bound flags.
- **Opening book** and under-promotion.
- **Difficulty selector** in the desktop UI (the dashboard already exposes depth).

---

## 9. Credits & licence

The engine design follows the well-known educational chess-engine approach
(negamax + alpha-beta + piece-square tables). Original repository:
<https://github.com/theinit01/AI-ChessEngine>. Licensed under **Apache 2.0** —
see [`LICENSE`](LICENSE).
