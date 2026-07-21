import pygame
import time
import random
from pyDatalog import pyDatalog
from src.minesweeper import MineSweeper

# =========================================================================
# Section 1: Define First-Order Logic Terms (FOL Terms)
# Students should define the required terms, facts, and rules for pyDatalog here.
# =========================================================================


pyDatalog.create_terms(
    'R, C, R2, C2, N, '
    'Neighbor, Revealed, Hidden, Flagged, Satisfied, Exhausted, Safe, Mine'
)

# Suggested constants for the agent's internal memory (Shadow Board)
AGENT_UNKNOWN = -1
AGENT_FLAGGED = -2

kb_status = {}              # current knowledge base
already_satisfied = set()   # keeps satisfied cells
already_exhausted = set()   # keeps exhausted cells
frontier = set()            # keeps cells that have at least one hidden neighbor


# =========================================================================
# Section 2: Generation of Logical Facts and Rules
# =========================================================================

def init_static_facts(rows, cols):
    # neighbor cells don't change + all cells are hidden at the beginning
    for r in range(rows):
        for c in range(cols):
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < rows and 0 <= nc < cols:
                        +Neighbor(r, c, nr, nc)
            +Hidden(r, c)
            kb_status[(r, c)] = 'hidden'


def init_rules():

    # safe rule
    Safe(R2, C2) <= Neighbor(R, C, R2, C2) & Hidden(R2, C2) & Satisfied(R, C)

    # danger rule
    Mine(R2, C2) <= Neighbor(R, C, R2, C2) & Hidden(R2, C2) & Exhausted(R, C)


def count_neighbor_states(r, c, rows, cols, agent_board):
    flagged = 0
    hidden = 0
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                state = agent_board[(nr, nc)]
                if state == AGENT_FLAGGED:
                    flagged += 1
                elif state == AGENT_UNKNOWN:
                    hidden += 1
    return flagged, hidden


def update_knowledge_base(agent_board, rows, cols):

    # Step A: sync cell status
    for (r, c), state in agent_board.items():
        kb = kb_status[(r, c)]

        if state >= 0 and kb != 'revealed':          # newly revealed
            if kb == 'hidden':
                -Hidden(r, c)
            elif kb == 'flagged':
                -Flagged(r, c)
            +Revealed(r, c, state)
            kb_status[(r, c)] = 'revealed'
            frontier.add((r, c))

        elif state == AGENT_FLAGGED and kb != 'flagged':   # newly flagged
            if kb == 'hidden':
                -Hidden(r, c)
            +Flagged(r, c)
            kb_status[(r, c)] = 'flagged'

        elif state == AGENT_UNKNOWN and kb == 'flagged':   # unflagged
            -Flagged(r, c)
            +Hidden(r, c)
            kb_status[(r, c)] = 'hidden'

    # Step B: refresh the frontier
    still_active = set()
    for (r, c) in frontier:
        clue = agent_board[(r, c)]
        flagged, hidden = count_neighbor_states(r, c, rows, cols, agent_board)

        if hidden == 0:
            continue  # fully resolved, remove from the frontier

        if flagged == clue and (r, c) not in already_satisfied:
            +Satisfied(r, c)
            already_satisfied.add((r, c))

        if flagged + hidden == clue and (r, c) not in already_exhausted:
            +Exhausted(r, c)
            already_exhausted.add((r, c))

        still_active.add((r, c))

    frontier.clear()
    frontier.update(still_active)


def query_solver():

    safe_moves = list(Safe(R, C).data)
    mine_moves = list(Mine(R, C).data)
    return safe_moves, mine_moves


# =========================================================================
# Section 3: Uncertainty Handling Strategy (Smart Guess) - Optional/Bonus
# =========================================================================

def get_safest_guess(agent_board, rows, cols):

    cell_p = {}  # keeps estimated mine probability

    for (r, c) in frontier:
        clue = agent_board[(r, c)]
        flagged, hidden = count_neighbor_states(r, c, rows, cols, agent_board)
        if hidden == 0:
            continue

        missing_flags = clue - flagged
        p = missing_flags / hidden

        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    if agent_board[(nr, nc)] == AGENT_UNKNOWN:
                        cell_p[(nr, nc)] = p

    if cell_p:
        # pick the hidden cell with the lowest mine probability
        return min(cell_p, key=cell_p.get)

    # no clue adjacent to any hidden cell so just guess randomly
    hidden_cells = [pos for pos, state in agent_board.items() if state == AGENT_UNKNOWN]
    if not hidden_cells:
        return None
    return random.choice(hidden_cells)


# =========================================================================
# Section 4: Main Agent Loop
# =========================================================================

def prolog_solver(game):

    # Initialize static facts and rules
    init_static_facts(game.rows, game.cols)
    init_rules()

    # Create agent's internal memory (Shadow Board) - initially all cells are unknown
    agent_board = {}
    for r in range(game.rows):
        for c in range(game.cols):
            agent_board[(r, c)] = AGENT_UNKNOWN

    # First move: Reveal the starting cell and record it in the agent's memory
    start_r, start_c = game.get_start_pos()
    print(f"Starting at guaranteed safe position: {start_r}, {start_c}")

    start_val = game.reveal(start_r, start_c)
    agent_board[(start_r, start_c)] = start_val if start_val is not None else 0

    running = True
    while running and not game.game_over:
        # Handle Pygame events to prevent the window from freezing/crashing
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # 1. Update the knowledge base with the latest agent memory
        update_knowledge_base(agent_board, game.rows, game.cols)

        # 2. Query the logic engine
        safe_moves, mine_moves = query_solver()
        move_made = False

        # 3. Apply logical moves: reveal safe cells first, then flag mines
        for (r, c) in safe_moves:
            if agent_board[(r, c)] == AGENT_UNKNOWN:
                val = game.reveal(r, c)
                agent_board[(r, c)] = val if val is not None else 0
                move_made = True
                if game.game_over:
                    break

        if not game.game_over:
            for (r, c) in mine_moves:
                if agent_board[(r, c)] == AGENT_UNKNOWN:
                    game.flag(r, c)
                    agent_board[(r, c)] = AGENT_FLAGGED
                    move_made = True

        # 4. Deadlock management: no deterministic move found -> guess
        if not move_made and not game.game_over:
            print("Logical deadlock! Guessing...")
            guess = get_safest_guess(agent_board, game.rows, game.cols)
            if guess is not None:
                r, c = guess
                val = game.reveal(r, c)
                agent_board[(r, c)] = val if val is not None else 0

        game.render()
        time.sleep(0.2)

    # Keep the window open after the game ends
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        game.render()


if __name__ == "__main__":
    # Default settings based on the first scenario (Simple level) in the evaluation table
    # Note: auto_flood_fill must be False to preserve the encapsulation of the agent's memory.
    ms = MineSweeper(rows=9, cols=9, mines=9, seed=9, auto_flood_fill=False)
    prolog_solver(ms)
