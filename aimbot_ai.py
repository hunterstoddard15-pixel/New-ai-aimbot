"""
Aimbot AI System - For use in your own game only.
Provides target detection, prioritization, smoothing, and aim prediction.
"""

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Vector2:
    x: float = 0.0
    y: float = 0.0

    def __add__(self, other): return Vector2(self.x + other.x, self.y + other.y)
    def __sub__(self, other): return Vector2(self.x - other.x, self.y - other.y)
    def __mul__(self, scalar): return Vector2(self.x * scalar, self.y * scalar)
    def length(self): return math.sqrt(self.x ** 2 + self.y ** 2)
    def distance_to(self, other): return (self - other).length()
    def lerp(self, other, t):
        t = max(0.0, min(1.0, t))
        return Vector2(self.x + (other.x - self.x) * t, self.y + (other.y - self.y) * t)


@dataclass
class Vector3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, other): return Vector3(self.x + other.x, self.y + other.y, self.z + other.z)
    def __sub__(self, other): return Vector3(self.x - other.x, self.y - other.y, self.z - other.z)
    def __mul__(self, scalar): return Vector3(self.x * scalar, self.y * scalar, self.z * scalar)
    def length(self): return math.sqrt(self.x ** 2 + self.y ** 2 + self.z ** 2)
    def distance_to(self, other): return (self - other).length()


@dataclass
class Target:
    id: int
    position: Vector3
    velocity: Vector3
    health: float
    screen_position: Vector2
    is_visible: bool = True
    team_id: int = 1
    hitbox_head: object = None


@dataclass
class AimbotConfig:
    fov_radius: float = 200.0
    team_id: int = 0
    prefer_head: bool = True
    min_health_threshold: float = 1.0
    smoothing: float = 0.18
    enable_prediction: bool = True
    projectile_speed: float = 1000.0
    w_distance: float = 1.0
    w_health: float = 0.5
    w_fov: float = 2.0


def time_of_flight(distance, projectile_speed):
    if projectile_speed <= 0:
        return 0.0
    return distance / projectile_speed


def predict_position(target, tof):
    predicted = target.position + target.velocity * tof
    predicted.z += 0.5 * 9.8 * tof ** 2
    return predicted


class AimbotAI:
    def __init__(self, config=None):
        self.config = config or AimbotConfig()
        self._current_aim = None
        self._locked_target_id = None

    def update(self, player_world_pos, crosshair_screen, targets, delta_time):
        eligible = self._filter_targets(targets, crosshair_screen)
        if not eligible:
            self._locked_target_id = None
            self._current_aim = None
            return None
        best = self._select_target(eligible, crosshair_screen, player_world_pos)
        if best is None:
            self._locked_target_id = None
            self._current_aim = None
            return None
        self._locked_target_id = best.id
        desired_screen = self._compute_aim_screen(best, player_world_pos)
        smoothed = self._apply_smoothing(crosshair_screen, desired_screen, delta_time)
        self._current_aim = smoothed
        return smoothed

    def _filter_targets(self, targets, crosshair):
        cfg = self.config
        return [t for t in targets if t.team_id != cfg.team_id and t.is_visible
                and t.health >= cfg.min_health_threshold
                and t.screen_position.distance_to(crosshair) <= cfg.fov_radius]

    def _select_target(self, targets, crosshair, player_pos):
        cfg = self.config
        if self._locked_target_id is not None:
            for t in targets:
                if t.id == self._locked_target_id:
                    return t
        best_score = -math.inf
        best_target = None
        for t in targets:
            dist_3d = player_pos.distance_to(t.position)
            fov_dist = t.screen_position.distance_to(crosshair)
            score = (cfg.w_distance * (1.0 / max(dist_3d, 0.001))
                     + cfg.w_health * (1.0 / max(t.health, 0.001))
                     + cfg.w_fov * (1.0 / max(fov_dist, 0.001)))
            if score > best_score:
                best_score = score
                best_target = t
        return best_target

    def _compute_aim_screen(self, target, player_world_pos):
        cfg = self.config
        if cfg.enable_prediction and cfg.projectile_speed > 0:
            dist = player_world_pos.distance_to(target.position)
            tof = time_of_flight(dist, cfg.projectile_speed)
            screen_velocity = Vector2(target.velocity.x, target.velocity.y)
            return target.screen_position + screen_velocity * tof
        if cfg.prefer_head and target.hitbox_head is not None:
            return Vector2(target.screen_position.x, target.screen_position.y - 20)
        return target.screen_position

    def _apply_smoothing(self, current, desired, delta_time):
        t = 1.0 - (self.config.smoothing ** (delta_time * 60))
        if self._current_aim is None:
            return desired
        return self._current_aim.lerp(desired, t)


if __name__ == "__main__":
    import random
    random.seed(42)
    config = AimbotConfig(fov_radius=300.0, smoothing=0.12, projectile_speed=800.0)
    bot = AimbotAI(config)
    screen_center = Vector2(960, 540)
    player_pos = Vector3(0, 0, 0)
    targets = [
        Target(id=i, position=Vector3(random.uniform(10,200), random.uniform(10,200), 0),
               velocity=Vector3(random.uniform(-50,50), random.uniform(-50,50), 0),
               health=random.uniform(20,100),
               screen_position=Vector2(screen_center.x + random.uniform(-250,250),
                                       screen_center.y + random.uniform(-250,250)),
               team_id=1)
        for i in range(5)
    ]
    crosshair = Vector2(960, 540)
    for frame in range(5):
        result = bot.update(player_pos, crosshair, targets, 1/60)
        if result:
            crosshair = result
            print(f"Frame {frame+1}: aim -> ({result.x:.2f}, {result.y:.2f}) locked={bot._locked_target_id}")

.github/workflows/build.yml
name: Build Windows EXE

on:
  push:
    branches: [ main, master ]
  workflow_dispatch:

jobs:
  build:
    runs-on: windows-latest

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install PyInstaller
        run: pip install pyinstaller

      - name: Build EXE
        run: pyinstaller --onefile --name aimbot_ai aimbot_ai.py

      - name: Upload EXE as artifact
        uses: actions/upload-artifact@v4
        with:
          name: aimbot_ai_windows
          path: dist/aimbot_ai.exe
          retention-days: 30
