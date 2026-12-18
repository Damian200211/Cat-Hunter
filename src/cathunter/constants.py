"""Game constants and Celeste-inspired physics tuning for CatHunter."""

# Virtual pixel-art resolution (16:9) scaled cleanly to window
VIRTUAL_WIDTH = 480
VIRTUAL_HEIGHT = 270
WINDOW_SCALE = 2
WINDOW_WIDTH = VIRTUAL_WIDTH * WINDOW_SCALE
WINDOW_HEIGHT = VIRTUAL_HEIGHT * WINDOW_SCALE
FPS = 60
TILE_SIZE = 16

# --- Celeste-inspired Player Physics (in pixels/sec and seconds) ---
PLAYER_WIDTH = 12
PLAYER_HEIGHT = 14

# Horizontal movement
MAX_RUN_SPEED = 118.0
GROUND_ACCEL = 1100.0
GROUND_DECEL = 1350.0
AIR_ACCEL = 780.0
AIR_DECEL = 620.0

# Jump & Gravity
GRAVITY = 960.0
FALL_GRAVITY_MULTIPLIER = 1.18  # Snappier downward arc (asymmetric gravity)
HALF_GRAVITY_APEX_THRESHOLD = 42.0  # Hang time near jump peak
MAX_FALL_SPEED = 195.0
FAST_FALL_SPEED = 255.0
JUMP_SPEED = -238.0
JUMP_CUT_MULTIPLIER = 0.45  # Variable jump height on button release

# Forgiveness timers
COYOTE_TIME = 0.105
JUMP_BUFFER_TIME = 0.125
DASH_BUFFER_TIME = 0.085

# Wall mechanics
WALL_SLIDE_SPEED = 48.0
WALL_JUMP_SPEED_X = 145.0
WALL_JUMP_SPEED_Y = -225.0
WALL_JUMP_LOCK_TIME = 0.12
CLIMB_UP_SPEED = -64.0
CLIMB_DOWN_SPEED = 86.0
MAX_STAMINA = 16.25
CLIMB_HOLD_COST = 14.0  # per second
CLIMB_UP_COST = 46.0    # per second
CLIMB_JUMP_COST = 13.0

# 8-Directional Air Dash
DASH_SPEED = 275.0
DASH_DURATION = 0.155
DASH_END_SPEED = 145.0
DASH_FREEZE_TIME = 0.045  # Hitstop feel at dash start
DASH_COOLDOWN = 0.08
SUPER_JUMP_SPEED_X = 240.0
SUPER_JUMP_SPEED_Y = -220.0

# Combat & Health
MAX_HEALTH = 3
INVULN_TIME = 1.05
BOUNCE_SPEED_Y = -215.0
DASH_KILL_BOUNCE_Y = -180.0
BITE_DURATION = 0.17
BITE_COOLDOWN = 0.24
BITE_BOUNCE_Y = -165.0
CRYSTAL_RESPAWN_TIME = 2.4

# Colors (Neon Sewer / Moonlit Rooftop palette)
COL_BG_TOP = (14, 16, 28)
COL_BG_BOTTOM = (24, 30, 48)
COL_MOON = (232, 238, 250)
COL_PARALLAX_FAR = (22, 26, 44)
COL_PARALLAX_MID = (32, 38, 60)

COL_TILE_DARK = (44, 48, 66)
COL_TILE_MID = (66, 72, 96)
COL_TILE_LIGHT = (96, 106, 134)
COL_MOSS = (68, 178, 108)
COL_TOXIC_DARK = (32, 130, 62)
COL_TOXIC_BRIGHT = (128, 255, 114)
COL_SPIKE = (210, 220, 235)
COL_SPIKE_TIP = (255, 90, 120)

COL_CAT_BLACK = (12, 12, 18)
COL_CAT_DARK_GRAY = (38, 42, 60)
COL_CAT_WHITE = (244, 246, 252)
COL_CAT_PINK = (255, 118, 132)
COL_CAT_PINK_LIGHT = (255, 174, 184)
COL_CAT_EYE = (255, 204, 24)
COL_CAT_EYE_SHADE = (232, 154, 12)
COL_CAT_COLLAR = (232, 42, 54)
COL_CAT_COLLAR_EMPTY = (138, 44, 54)
COL_DASH_READY = (72, 235, 255)
COL_DASH_EMPTY = (145, 155, 175)

COL_RAT_FUR = (102, 92, 118)
COL_RAT_DARK = (64, 56, 78)
COL_RAT_MUTANT = (138, 245, 96)
COL_RAT_SPINE = (235, 76, 152)
COL_RAT_EYE = (255, 68, 88)
COL_RAT_WING = (162, 92, 185)
COL_RAT_ELECTRIC = (92, 238, 255)
COL_RAT_STORM = (255, 224, 96)
COL_RAT_PLASMA = (255, 102, 224)

COL_GOLD = (255, 214, 70)
COL_UI_BG = (12, 14, 24)
COL_UI_TEXT = (240, 244, 255)

# Elevation Biome Palettes (Sewers -> Rooftops -> Towers -> Clouds -> Space)
BIOME_STYLES = {
    "sewer": {
        "label": "UNDERGROUND SEWERS",
        "bg_top": (12, 16, 24),
        "bg_bottom": (22, 34, 38),
        "tile_dark": (44, 48, 62),
        "tile_mid": (66, 72, 92),
        "tile_light": (96, 108, 130),
        "parallax_far": (20, 28, 36),
        "parallax_mid": (30, 44, 52),
        "spore": (95, 195, 115),
    },
    "city": {
        "label": "NEON ROOFTOPS",
        "bg_top": (18, 20, 42),
        "bg_bottom": (42, 36, 72),
        "tile_dark": (48, 44, 68),
        "tile_mid": (74, 70, 104),
        "tile_light": (118, 112, 158),
        "parallax_far": (26, 26, 54),
        "parallax_mid": (38, 38, 76),
        "spore": (140, 195, 255),
    },
    "tower": {
        "label": "HIGH STEEL TOWERS",
        "bg_top": (28, 24, 58),
        "bg_bottom": (72, 48, 92),
        "tile_dark": (54, 56, 74),
        "tile_mid": (86, 92, 116),
        "tile_light": (136, 146, 178),
        "parallax_far": (38, 34, 72),
        "parallax_mid": (58, 50, 94),
        "spore": (225, 175, 255),
    },
    "clouds": {
        "label": "SKY & CLOUDS",
        "bg_top": (48, 102, 178),
        "bg_bottom": (138, 192, 240),
        "tile_dark": (140, 166, 204),
        "tile_mid": (204, 224, 248),
        "tile_light": (246, 250, 255),
        "parallax_far": (175, 210, 245),
        "parallax_mid": (218, 236, 255),
        "spore": (255, 248, 210),
    },
    "space": {
        "label": "OUTER SPACE",
        "bg_top": (4, 5, 14),
        "bg_bottom": (14, 12, 34),
        "tile_dark": (46, 50, 74),
        "tile_mid": (78, 86, 122),
        "tile_light": (140, 162, 220),
        "parallax_far": (18, 20, 44),
        "parallax_mid": (32, 36, 72),
        "spore": (210, 225, 255),
    },
}
