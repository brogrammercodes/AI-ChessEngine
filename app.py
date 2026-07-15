"""
Streamlit frontend for the AI-ChessEngine.

This app reuses the SAME engine logic that powers the pygame desktop game
(chessEngine.py + smartMoveFinder.py) but renders everything in the browser
and adds data-visualisations of how the AI "thinks":

  * an interactive board where you play White against the negamax AI,
  * a live evaluation bar + material count,
  * a heat-map of every square's contribution to the current evaluation,
  * the raw piece-square tables the evaluation function is built on.

No pygame required - only streamlit, matplotlib, numpy, pandas.
"""

import os
import base64
from queue import Queue

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st

import smartMoveFinder as smf
from chessEngine import GameState, Move
from smartMoveFinder import (
    findBestMove, scoreBoard, isEndgame,
    pieceScore, piecePositionScores,
    knightScores, bishopScores, rookScores, queenScores, pawnScores,
)

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(HERE, "images")

LIGHT = "#ffe5cc"   # matches the pygame board colour (255,229,204)
DARK = "#a06c58"    # matches the pygame board colour (160,108,88)
SELECT = "#c8c864"  # selected-square highlight
UNICODE = {
    "wK": "♔", "wQ": "♕", "wR": "♖", "wB": "♗", "wN": "♘", "wp": "♙",
    "bK": "♚", "bQ": "♛", "bR": "♜", "bB": "♝", "bN": "♞", "bp": "♟",
}

st.set_page_config(page_title="AI Chess Engine", page_icon="♞", layout="wide")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def piece_data_uri(piece):
    """Return a base64 data-URI for a piece image, cached across reruns."""
    path = os.path.join(IMG_DIR, piece + ".png")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode("ascii")
    return "data:image/png;base64," + b64


def square_name(r, c):
    return "abcdefgh"[c] + str(8 - r)


def new_game():
    st.session_state.gs = GameState()
    st.session_state.valid = st.session_state.gs.getValidMoves()
    st.session_state.selected = None
    st.session_state.status = "New game - you are White. Select a piece to move."


def ensure_state():
    if "gs" not in st.session_state:
        new_game()


def legal_targets(gs, valid, r, c):
    """End squares (as (row,col)) reachable from (r,c) given current valid moves."""
    return {(m.endRow, m.endCol) for m in valid if m.startRow == r and m.startCol == c}


def make_player_move(start, end):
    """Find the matching validated Move (keeps castle/enpassant/promotion flags) and play it."""
    gs, valid = st.session_state.gs, st.session_state.valid
    for m in valid:
        if (m.startRow, m.startCol) == start and (m.endRow, m.endCol) == end:
            gs.makeMove(m)
            st.session_state.valid = gs.getValidMoves()
            st.session_state.selected = None
            st.session_state.status = "You played " + m.getChessNotation() + ". AI is thinking..."
            return True
    return False


def ai_move(depth):
    gs = st.session_state.gs
    valid = st.session_state.valid
    if gs.checkmate or gs.stalemate or not valid:
        return
    smf.DEPTH = depth            # let the UI control search depth
    smf.cache.clear()            # avoid stale/unbounded transposition entries
    q = Queue()
    findBestMove(gs, valid, q)
    move = q.get()
    if move is None:
        from smartMoveFinder import findRandomMove
        move = findRandomMove(valid)
    gs.makeMove(move)
    st.session_state.valid = gs.getValidMoves()
    st.session_state.status = "AI played " + move.getChessNotation() + ". Your move."


# --------------------------------------------------------------------------- #
# Board rendering (HTML) + click handling (buttons)
# --------------------------------------------------------------------------- #
def render_board_html(gs, selected, targets):
    cells = []
    html = ['<div style="display:inline-block;border:6px solid #5a3d30;border-radius:6px;">']
    for r in range(8):
        html.append('<div style="display:flex;">')
        for c in range(8):
            base = LIGHT if (r + c) % 2 == 0 else DARK
            bg = SELECT if selected == (r, c) else base
            piece = gs.board[r][c]
            inner = ""
            uri = piece_data_uri(piece) if piece != "--" else None
            if uri:
                inner = '<img src="{}" style="width:56px;height:56px;">'.format(uri)
            elif piece != "--":
                inner = '<span style="font-size:44px;">{}</span>'.format(UNICODE.get(piece, ""))
            dot = ""
            if (r, c) in targets:
                ring = "rgba(40,40,40,0.55)"
                dot = ('<div style="position:absolute;top:50%;left:50%;'
                       'width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;'
                       'background:{};"></div>').format(ring)
            html.append(
                '<div style="position:relative;width:60px;height:60px;background:{};'
                'display:flex;align-items:center;justify-content:center;">{}{}</div>'.format(bg, inner, dot)
            )
        html.append('</div>')
    html.append('</div>')
    return "".join(html)


# --------------------------------------------------------------------------- #
# Visualisations
# --------------------------------------------------------------------------- #
def eval_contribution_grid(gs):
    """8x8 signed array: each square's (material + position) contribution to White."""
    grid = np.zeros((8, 8))
    for r in range(8):
        for c in range(8):
            piece = gs.board[r][c]
            if piece == "--":
                continue
            pos = 0.0
            if piece[1] != "K":
                pos = piecePositionScores[piece][r][c]
            val = pieceScore[piece[1]] + pos
            grid[r][c] = val if piece[0] == "w" else -val
    return grid


def heatmap_fig(matrix, title, cmap, diverging=False, fmt="{:.2f}"):
    fig, ax = plt.subplots(figsize=(4.2, 4.2))
    arr = np.array(matrix, dtype=float)
    if diverging:
        lim = max(abs(arr.min()), abs(arr.max()), 1e-9)
        im = ax.imshow(arr, cmap=cmap, vmin=-lim, vmax=lim)
    else:
        im = ax.imshow(arr, cmap=cmap)
    for r in range(arr.shape[0]):
        for c in range(arr.shape[1]):
            v = arr[r][c]
            if abs(v) > 1e-9:
                ax.text(c, r, fmt.format(v), ha="center", va="center",
                        fontsize=7, color="#111")
    ax.set_xticks(range(8)); ax.set_xticklabels(list("abcdefgh"))
    ax.set_yticks(range(8)); ax.set_yticklabels([str(8 - i) for i in range(8)])
    ax.set_title(title, fontsize=11)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    return fig


# --------------------------------------------------------------------------- #
# App
# --------------------------------------------------------------------------- #
ensure_state()
gs = st.session_state.gs

st.title("♞ AI Chess Engine — Interactive Dashboard")
st.caption("Play White against a negamax + alpha-beta AI, and watch how it evaluates the board.")

with st.sidebar:
    st.header("Controls")
    depth = st.slider("AI search depth", 1, 4, 3,
                      help="Higher = stronger but slower. The desktop game uses 4.")
    if st.button("New game", use_container_width=True):
        new_game()
        st.rerun()
    st.divider()
    st.subheader("How to play")
    st.markdown(
        "1. Click one of **your** pieces (White).\n"
        "2. Click a highlighted square to move there.\n"
        "3. The AI (Black) replies automatically.\n\n"
        "Pawns auto-promote to a Queen, just like the engine."
    )

tab_play, tab_eval, tab_tables, tab_about = st.tabs(
    ["♟ Play", "\U0001F4CA Live evaluation", "\U0001F9E9 Piece-square tables", "ℹ About"]
)

# ---------------------------------------------------------------- Play tab -- #
with tab_play:
    left, right = st.columns([3, 2], gap="large")

    selected = st.session_state.selected
    targets = legal_targets(gs, st.session_state.valid, *selected) if selected else set()

    with left:
        st.markdown(render_board_html(gs, selected, targets), unsafe_allow_html=True)
        st.info(st.session_state.status)

        if gs.checkmate:
            winner = "Black" if gs.whiteToMove else "White"
            st.error("Checkmate — {} wins!".format(winner))
        elif gs.stalemate:
            st.warning("Stalemate — it's a draw.")

    with right:
        st.subheader("Make a move")
        human_turn = gs.whiteToMove and not (gs.checkmate or gs.stalemate)
        if not human_turn:
            st.write("Waiting for the game / AI...")
        else:
            # squares that have at least one legal move
            movable = sorted({(m.startRow, m.startCol) for m in st.session_state.valid},
                             key=lambda rc: (rc[0], rc[1]))
            labels = ["{}  {}".format(UNICODE.get(gs.board[r][c], "?"), square_name(r, c))
                      for (r, c) in movable]
            if selected is None:
                st.write("**Step 1 - pick a piece:**")
                cols = st.columns(4)
                for i, (rc, lab) in enumerate(zip(movable, labels)):
                    if cols[i % 4].button(lab, key="src_%d_%d" % rc, use_container_width=True):
                        st.session_state.selected = rc
                        st.session_state.status = "Selected {}. Now pick a destination.".format(square_name(*rc))
                        st.rerun()
            else:
                st.write("**Step 2 - pick a destination** (or reselect below):")
                tlist = sorted(targets, key=lambda rc: (rc[0], rc[1]))
                cols = st.columns(4)
                for i, rc in enumerate(tlist):
                    cap = " x" if gs.board[rc[0]][rc[1]] != "--" else ""
                    if cols[i % 4].button(square_name(*rc) + cap, key="dst_%d_%d" % rc,
                                          use_container_width=True):
                        make_player_move(selected, rc)
                        with st.spinner("AI is thinking (depth %d)..." % depth):
                            ai_move(depth)
                        st.rerun()
                if st.button("Cancel selection", use_container_width=True):
                    st.session_state.selected = None
                    st.rerun()

        st.divider()
        st.subheader("Move log")
        log = st.session_state.gs.moveLog
        if log:
            rows = []
            for i in range(0, len(log), 2):
                w = log[i].getChessNotation()
                b = log[i + 1].getChessNotation() if i + 1 < len(log) else ""
                rows.append({"#": i // 2 + 1, "White": w, "Black": b})
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=260)
        else:
            st.write("No moves yet.")

# ------------------------------------------------------------ Evaluation --- #
with tab_eval:
    score = scoreBoard(gs)
    wp = sum(pieceScore[p[1]] for row in gs.board for p in row if p != "--" and p[0] == "w")
    bp = sum(pieceScore[p[1]] for row in gs.board for p in row if p != "--" and p[0] == "b")
    white_n, black_n, endgame = isEndgame(gs)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Evaluation (White +)", "{:+.2f}".format(score))
    c2.metric("White material", wp)
    c3.metric("Black material", bp)
    c4.metric("Phase", "Endgame" if endgame else "Middlegame")

    # evaluation bar (clamped for display)
    clamped = max(-10.0, min(10.0, float(score)))
    pct = (clamped + 10.0) / 20.0
    st.progress(pct, text="White advantage" if score >= 0 else "Black advantage")

    st.subheader("Per-square contribution to the evaluation")
    st.caption("Red = helps White, Blue = helps Black. This is exactly what "
               "`scoreBoard()` sums up (material value + piece-square bonus).")
    fig = heatmap_fig(eval_contribution_grid(gs), "Current position", "RdBu_r", diverging=True)
    st.pyplot(fig, use_container_width=False)
    plt.close(fig)

# -------------------------------------------------------- Piece tables ---- #
with tab_tables:
    st.subheader("Piece-square tables (White's perspective)")
    st.caption("These constants live in smartMoveFinder.py. The AI adds the value of "
               "the square a piece stands on to its base material value, nudging it to "
               "develop pieces toward strong squares.")
    tables = [
        ("Pawn", pawnScores, "YlGn"),
        ("Knight", knightScores, "YlOrBr"),
        ("Bishop", bishopScores, "PuBuGn"),
        ("Rook", rookScores, "BuPu"),
        ("Queen", queenScores, "OrRd"),
    ]
    cols = st.columns(3)
    for i, (name, tbl, cmap) in enumerate(tables):
        with cols[i % 3]:
            fig = heatmap_fig(tbl, name, cmap)
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

# --------------------------------------------------------------- About ---- #
with tab_about:
    st.markdown(
        """
### About this project
This dashboard is a browser frontend for **AI-ChessEngine**, a from-scratch chess
engine written in pure Python.

**Two layers of logic power it (unchanged from the desktop game):**
- `chessEngine.py` - the rules: board state, full legal-move generation
  (pins, checks, castling, en-passant, promotion), and make/undo with a move log.
- `smartMoveFinder.py` - the brain: a **negamax** search with **alpha-beta
  pruning** (depth 4 by default) over an evaluation function that combines
  **material values** with **piece-square tables** and a small **endgame**
  king-to-the-edge heuristic.

The original game renders with **pygame**; this app swaps that for Streamlit so
you can *see the numbers* the AI is optimising.

See **DOCUMENTATION.md** in the project folder for a full write-up of how the
engine is built, the motivation, and the algorithms involved.
        """
    )
