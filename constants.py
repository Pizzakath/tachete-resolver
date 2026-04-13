"""Constants for the Dofus Tacheté tactical puzzle solver."""

# --- Grid rendering ---
TILE_W = 86       # Full width of an isometric tile in pixels
TILE_H = 43       # Full height of an isometric tile in pixels
TILE_HALF_W = TILE_W // 2  # 43
TILE_HALF_H = TILE_H // 2  # 21

# --- Window ---
SCREEN_W = 1280
SCREEN_H = 800
FPS = 60

# --- Colors (RGB) ---
BG_COLOR = (30, 30, 40)
GRID_LINE_COLOR = (80, 80, 100)
GRID_FILL_COLOR = (50, 50, 65)
OBSTACLE_COLOR = (120, 115, 110)  # Raised blocks (lighter, like stone)
VALID_CELL_HOVER = (70, 70, 90)

SOUFFLE_BLACK = (20, 20, 25)         # Wukin (noir)
SOUFFLE_BLACK_OUTLINE = (60, 60, 70)
SOUFFLE_WHITE = (240, 235, 220)      # Wukang (blanc)
SOUFFLE_WHITE_OUTLINE = (180, 170, 150)

PLAYER_COLOR = (80, 180, 255)
PLAYER_OUTLINE = (40, 120, 200)

HIGHLIGHT_TARGET = (255, 220, 50, 160)
HIGHLIGHT_CASCADE = (255, 100, 50, 120)
HIGHLIGHT_VALID = (100, 255, 100, 80)

TEXT_COLOR = (220, 220, 230)
TEXT_DIM = (140, 140, 160)
BUTTON_COLOR = (60, 60, 80)
BUTTON_HOVER = (80, 80, 110)
BUTTON_TEXT = (220, 220, 230)

# --- Spell costs ---
VP_PA_COST = 1
VP_HP_COST = 1
VP_MAX_USES_PER_TURN = 10

RECIPROCITE_PA_COST = 2
RECIPROCITE_HP_COST = 3
RECIPROCITE_MIN_RANGE = 2
RECIPROCITE_MAX_RANGE = 5
RECIPROCITE_COOLDOWN = 2  # Turns before reuse (after use turn)

LATENCE_PA_COST = 3
LATENCE_HP_COST = 5
LATENCE_PM_BONUS = 3
LATENCE_DURATION = 2
LATENCE_COOLDOWN = 4

SUMMON_PA_COST = 5
SUMMON_HP_HEAL = 2
SUMMON_COOLDOWN = 5
SUMMON_MAX_RANGE = 10

# --- Player stats ---
INITIAL_HP = 50
INITIAL_PA = 10
INITIAL_PM = 1
TURN_START_HP_LOSS = 1

# --- Solver ---
SOLVER_MAX_NODES = 2_000_000
SOLVER_TIMEOUT_S = 120.0
SOLVER_BEAM_WIDTH = 6        # Max children explored per state
SOLVER_MAX_RESTARTS = 5      # Random restarts if first attempt fails
