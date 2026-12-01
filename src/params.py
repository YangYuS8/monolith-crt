"""Layout 2A • millimetres. X right, Y rear, Z up. Origin at front-left foot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W, D, H = 96.0, 30.0, 56.0
SEAM, WALL, CLEARANCE = 42.0, 2.2, 0.35
CORNER, EDGE, BACK = 2.5, 0.8, 2.4
LIP, LIP_W = 1.6, 1.0
LIP_LENGTH, LIP_Y = 21.0, 14.0
FOOT_D, FOOT_DEPTH, RAIL_T = 8.0, 1.0, 1.8
FOOT_X, FOOT_Y = (8.0, W - 8), (8.0, D - 6)
SCREW_D, HEAD_D, BOSS_D, INSERT_D, INSERT_L = 2.4, 4.4, 6.0, 3.2, 4.0
BOSS_X, BOSS_Z = (4.4, W - 4.4), (4.4, H - 4.4)
ESP_W, ESP_H, PCB_T = 34.0, 26.0, 1.6
ESP_X, ESP_Y, ESP_Z = SEAM / 2 - 1, 10.0, H / 2
SHIELD, SHIELD_T, PITCH = 18.0, 3.2, 2.54
USB_W, USB_H, USB_Z = 12.5, 7.5, ESP_Z
USB_Y = ESP_Y - PCB_T / 2 - 1.6
USB_STEP_DEPTH, USB_STEP_MARGIN = 1.25, 1.1
VENT_W, VENT_H, VENT_PITCH = 0.95, 15.0, 2.45
VENT_COUNT, VENT_START = 4, 16.0
TFT_W, TFT_H, ACTIVE = 32.0, 44.0, 27.72
TFT_X, TFT_Y, TFT_Z = SEAM + 21.8, 5.4, H / 2
GLASS, GLASS_T, HOOD_DEPTH = 30.6, 1.3, 5.5
HOOD_W, HOOD_H, HOOD_R = 39.0, 42.0, 3.5
TFT_FIX_D, TFT_PEG_D = 2.4, 1.65
TFT_BOSS_D = 4.1
TFT_HOLES = tuple(
    (TFT_X + a * (TFT_W / 2 - 2.7), TFT_Z + b * (TFT_H / 2 - 2.8))
    for a in (-1, 1)
    for b in (-1, 1)
)
WHEEL_D, WHEEL_T, WHEEL_EXPOSURE = 24.0, 6.5, 4.0
WHEEL_X, WHEEL_Y, WHEEL_Z = W - 4.2, WHEEL_D / 2 - WHEEL_EXPOSURE, H / 2
TEETH, TOOTH_DEPTH, SHAFT_D, D_FLAT = 80, 0.48, 6.0, 4.5
ENC_W, ENC_D, ENC_H, ENC_TRAVEL = 4.2, 12.0, 13.0, 0.7
ENC_BUSH_D = 7.0
ENC_X = WHEEL_X - WHEEL_T / 2 - 2.9 - ENC_W / 2
TOGGLE_X, DECK_Y, TOGGLE_HOLE = SEAM + 14.0, D * 0.54, 6.3
SW_BODY = (12.5, 7.0, 10.0)
TOGGLE_PLATE_W, TOGGLE_PLATE_D, TOGGLE_POCKET_DEPTH = 12.1, 8.15, 0.5
TOGGLE_POCKET_W, TOGGLE_POCKET_D = 13.0, 9.0
HINGE_X, HINGE_Z, HINGE_D = TOGGLE_X - 7.6, H + 3.5, 1.6
GUARD_L, GUARD_W, GUARD_T, GUARD_ANGLE = 12.5, 8.4, 1.3, -113.0
GUARD_ROOF = 6.8
KEY_X = (SEAM + 29.8, SEAM + 41.8)
KEY_W, KEY_D, KEY_RISE, SKIRT = 9.7, 9.0, 1.4, 0.85
KEY_CORNER, KEY_GUIDE_RADIUS, KEY_SKIRT_RADIUS = 0.8, 0.75, 0.9
DECK_RADIUS, DECK_DEPTH = 1.35, 0.65
DOT_D, DOT_X, DOT_Y = 0.65, 1.48, 1.42
RIDGE_W, RIDGE_PITCH = 0.47, 1.08
TACT_W, TACT_H, STEM_D = 6.0, 5.0, 3.5
KEY_PLATE_Z = H - 7.8
LED_X, LED_Y, LED_Z = ESP_X + 7.0, 17.0, ESP_Z + 8.0
PRINTED = (
    "shell_left_smoked",
    "shell_right_main",
    "shell_back_plate",
    "thumbwheel",
    "toggle_guard_orange",
    "key_1_ridged",
    "key_2_dotted",
)
REFS = (
    "esp32s3_board",
    "st7789_display_1_54",
    "ec11_encoder",
    "mts102_toggle",
    "tact_switches_2x",
    "ws2812_backlight",
)
