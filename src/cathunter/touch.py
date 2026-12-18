"""Multi-touch virtual D-pad and action buttons for mobile/tablet browsers."""

from __future__ import annotations

import math
import pygame

from cathunter.constants import (
    COL_DASH_READY,
    COL_GOLD,
    COL_UI_TEXT,
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
)


DPAD_CENTER = (92, 174)
DPAD_RADIUS = 63
DPAD_ZONE_MAX_X = 236.0
DPAD_ZONE_MIN_Y = 24.0
DPAD_DEADZONE_X = 8.0
DPAD_DEADZONE_Y = 10.0
DPAD_KNOB_TRAVEL = 34.0
DPAD_MAX_LEASH = 34.0
DPAD_HOLD_HIDE_DELAY = 1.2
DPAD_FADE_OUT_SPEED = 2.8
DPAD_FADE_IN_SPEED = 5.0

BTN_JUMP = (426, 214, 24)   # cx, cy, visual radius
BTN_DASH = (372, 226, 21)
BTN_CLIMB = (426, 158, 19)

RECT_PAUSE = pygame.Rect(212, 2, 22, 16)
RECT_RESTART = pygame.Rect(238, 2, 22, 16)


class TouchController:
    """Tracks multi-touch pointers and renders translucent virtual controls."""

    def __init__(self) -> None:
        self.active_fingers: dict[int, tuple[float, float]] = {}
        self.dpad_finger_id: int | None = None
        self.dpad_anchor: tuple[float, float] | None = None
        self.touch_seen: bool = False
        self.dpad_knob: tuple[float, float] | None = None
        self.move_x: int = 0
        self.move_y: int = 0
        self.jump_held: bool = False
        self.dash_held: bool = False
        self.grab_held: bool = False
        self.dpad_hold_time: float = 0.0
        self.dpad_visibility: float = 1.0

    def should_show(self, touch_mode: str) -> bool:
        if touch_mode == "on":
            return True
        if touch_mode == "off":
            return False
        return self.touch_seen

    def handle_event(
        self,
        event: pygame.event.Event,
        screen_size: tuple[int, int],
    ) -> tuple[bool, tuple[float, float] | None]:
        """Process touch/mouse events. Returns `(is_tap_down, virtual_pos)`."""
        win_w = max(1, screen_size[0])
        win_h = max(1, screen_size[1])

        if event.type == pygame.FINGERDOWN:
            self.touch_seen = True
            pos = (float(event.x) * VIRTUAL_WIDTH, float(event.y) * VIRTUAL_HEIGHT)
            fid = int(event.finger_id)
            self.active_fingers[fid] = pos
            if self.dpad_finger_id is None and self._in_dpad_zone(pos):
                self._start_dpad(fid, pos)
            self._recompute_controls()
            return True, pos

        if event.type == pygame.FINGERMOTION:
            self.touch_seen = True
            pos = (float(event.x) * VIRTUAL_WIDTH, float(event.y) * VIRTUAL_HEIGHT)
            fid = int(event.finger_id)
            self.active_fingers[fid] = pos
            self._recompute_controls()
            return False, None

        if event.type == pygame.FINGERUP:
            fid = int(event.finger_id)
            self.active_fingers.pop(fid, None)
            if self.dpad_finger_id == fid:
                self._stop_dpad()
            self._recompute_controls()
            return False, None

        if event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) == 1:
            if not getattr(event, "touch", False):
                pos = (
                    (float(event.pos[0]) / win_w) * VIRTUAL_WIDTH,
                    (float(event.pos[1]) / win_h) * VIRTUAL_HEIGHT,
                )
                self.active_fingers[-1] = pos
                if self.dpad_finger_id is None and self._in_dpad_zone(pos):
                    self._start_dpad(-1, pos)
                self._recompute_controls()
                return True, pos

        if event.type == pygame.MOUSEBUTTONUP and getattr(event, "button", 1) == 1:
            if not getattr(event, "touch", False):
                self.active_fingers.pop(-1, None)
                if self.dpad_finger_id == -1:
                    self._stop_dpad()
                self._recompute_controls()
                return False, None

        return False, None

    @staticmethod
    def _in_dpad_zone(pos: tuple[float, float]) -> bool:
        px, py = pos
        return px <= DPAD_ZONE_MAX_X and py >= DPAD_ZONE_MIN_Y

    def _start_dpad(self, fid: int, pos: tuple[float, float]) -> None:
        self.dpad_finger_id = fid
        self.dpad_anchor = pos
        self.dpad_hold_time = 0.0
        self.dpad_visibility = 1.0

    def _stop_dpad(self) -> None:
        self.dpad_finger_id = None
        self.dpad_anchor = None
        self.dpad_hold_time = 0.0

    def clear(self) -> None:
        self.active_fingers.clear()
        self._stop_dpad()
        self.dpad_visibility = 1.0
        self._recompute_controls()

    def update(self, dt: float) -> None:
        """Fade the movement pad out after sustained hold, and bring it back on release."""
        if self.dpad_finger_id is not None:
            self.dpad_hold_time += dt
            if self.dpad_hold_time >= DPAD_HOLD_HIDE_DELAY:
                self.dpad_visibility = max(0.0, self.dpad_visibility - DPAD_FADE_OUT_SPEED * dt)
        else:
            self.dpad_hold_time = 0.0
            self.dpad_visibility = min(1.0, self.dpad_visibility + DPAD_FADE_IN_SPEED * dt)

    def _recompute_controls(self) -> None:
        self.move_x = 0
        self.move_y = 0
        self.jump_held = False
        self.dash_held = False
        self.grab_held = False
        self.dpad_knob = None

        if self.dpad_finger_id is not None and self.dpad_finger_id not in self.active_fingers:
            self._stop_dpad()

        for fid, (px, py) in self.active_fingers.items():
            if fid == self.dpad_finger_id and self.dpad_anchor is not None:
                cx, cy = self.dpad_anchor
                dx, dy = px - cx, py - cy
                dist = math.hypot(dx, dy)
                if dist > DPAD_MAX_LEASH and dist > 1e-3:
                    # Motion-track: pull the floating anchor behind the thumb so movement never cuts out
                    ux, uy = dx / dist, dy / dist
                    cx = max(0.0, min(float(VIRTUAL_WIDTH), px - ux * DPAD_MAX_LEASH))
                    cy = max(DPAD_ZONE_MIN_Y, min(float(VIRTUAL_HEIGHT), py - uy * DPAD_MAX_LEASH))
                    self.dpad_anchor = (cx, cy)
                    dx, dy = px - cx, py - cy
                    dist = math.hypot(dx, dy)

                if dx < -DPAD_DEADZONE_X:
                    self.move_x = -1
                elif dx > DPAD_DEADZONE_X:
                    self.move_x = 1
                if dy < -DPAD_DEADZONE_Y:
                    self.move_y = -1
                elif dy > DPAD_DEADZONE_Y:
                    self.move_y = 1
                scale = min(1.0, DPAD_KNOB_TRAVEL / dist) if dist > 1e-3 else 0.0
                self.dpad_knob = (cx + dx * scale, cy + dy * scale)
                continue

            if math.hypot(px - BTN_JUMP[0], py - BTN_JUMP[1]) <= BTN_JUMP[2] + 6:
                self.jump_held = True
            if math.hypot(px - BTN_DASH[0], py - BTN_DASH[1]) <= BTN_DASH[2] + 6:
                self.dash_held = True
            if math.hypot(px - BTN_CLIMB[0], py - BTN_CLIMB[1]) <= BTN_CLIMB[2] + 6:
                self.grab_held = True

    def draw(self, canvas: pygame.Surface, font_sm: pygame.font.Font, has_dash: bool) -> None:
        """Render translucent D-pad, Jump/Dash/Climb buttons, and quick Pause/Restart pills."""
        overlay = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)

        # Virtual floating 8-way D-Pad (spawns at thumb, auto-fades while held, reappears on release)
        vis = max(0.0, min(1.0, self.dpad_visibility))
        if vis > 0.01:
            anchor = self.dpad_anchor if self.dpad_anchor is not None else DPAD_CENTER
            cx, cy = int(round(anchor[0])), int(round(anchor[1]))
            pygame.draw.circle(overlay, (14, 18, 34, int(round(115 * vis))), (cx, cy), DPAD_RADIUS)
            pygame.draw.circle(overlay, (150, 190, 235, int(round(165 * vis))), (cx, cy), DPAD_RADIUS, 2)
            for ox, oy in ((-36, 0), (36, 0), (0, -36), (0, 36)):
                pygame.draw.circle(overlay, (190, 215, 245, int(round(115 * vis))), (cx + ox, cy + oy), 6)
            knob_pos = (
                (int(round(self.dpad_knob[0])), int(round(self.dpad_knob[1])))
                if self.dpad_knob is not None
                else (cx, cy)
            )
            knob_base = (*COL_DASH_READY, int(round(195 * vis))) if self.dpad_knob is not None else (210, 225, 245, int(round(135 * vis)))
            pygame.draw.circle(overlay, knob_base, knob_pos, 18)

        # Action Buttons: JUMP, DASH, CLIMB
        buttons = [
            (BTN_JUMP, "JMP", self.jump_held, COL_GOLD),
            (BTN_DASH, "DSH", self.dash_held, COL_DASH_READY if has_dash else (140, 150, 175)),
            (BTN_CLIMB, "CLM", self.grab_held, (145, 235, 165)),
        ]
        for (bx, by, br), label, active, accent in buttons:
            fill_a = 175 if active else 105
            pygame.draw.circle(overlay, (14, 18, 34, fill_a), (bx, by), br)
            pygame.draw.circle(overlay, (*accent, 215 if active else 160), (bx, by), br, 2)
            lbl_sh = font_sm.render(label, True, (6, 8, 16))
            lbl = font_sm.render(label, True, COL_UI_TEXT if active else accent)
            lx, ly = bx - lbl.get_width() // 2, by - lbl.get_height() // 2
            overlay.blit(lbl_sh, (lx + 1, ly + 1))
            overlay.blit(lbl, (lx, ly))

        # Top-bar Pause & Restart quick-tap pills
        for rect, txt in ((RECT_PAUSE, "||"), (RECT_RESTART, "R")):
            pygame.draw.rect(overlay, (14, 18, 36, 195), rect)
            pygame.draw.rect(overlay, (*COL_DASH_READY, 200), rect, 1)
            t_sh = font_sm.render(txt, True, (6, 8, 16))
            t = font_sm.render(txt, True, COL_UI_TEXT)
            tx, ty = rect.centerx - t.get_width() // 2, rect.centery - t.get_height() // 2
            overlay.blit(t_sh, (tx + 1, ty + 1))
            overlay.blit(t, (tx, ty))

        canvas.blit(overlay, (0, 0))
