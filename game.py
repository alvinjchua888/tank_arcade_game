import pygame
import math
import random
import sys

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SCREEN_W, SCREEN_H = 1024, 768
FPS = 60

# Colors
BG_COLOR = (40, 40, 40)
GREEN = (50, 180, 50)
DARK_GREEN = (30, 120, 30)
RED = (200, 50, 50)
DARK_RED = (140, 30, 30)
YELLOW = (255, 220, 60)
WHITE = (255, 255, 255)
GRAY = (160, 160, 160)
DARK_GRAY = (80, 80, 80)
BLACK = (0, 0, 0)
HEALTH_GREEN = (80, 220, 80)
HEALTH_RED = (220, 60, 60)
TITLE_COLOR = (100, 255, 100)

# Player
PLAYER_SPEED = 3.5
PLAYER_SIZE = 36
PLAYER_MAX_HP = 100
PLAYER_SHOOT_COOLDOWN = 250  # ms
PLAYER_BULLET_SPEED = 8

# Enemy
ENEMY_SIZE = 32
ENEMY_SHOOT_COOLDOWN_BASE = 1800  # ms, decreases with waves
ENEMY_BULLET_SPEED = 5
ENEMY_SPEED_BASE = 1.2

# Bullets
BULLET_RADIUS = 4
BULLET_LIFETIME = 2500  # ms

# Waves
WAVE_BASE_COUNT = 3
WAVE_SPAWN_DELAY = 800  # ms between individual spawns within a wave
WAVE_PAUSE = 2500  # ms pause between waves


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def angle_to(ax, ay, bx, by):
    return math.atan2(by - ay, bx - ax)


def dist(ax, ay, bx, by):
    return math.hypot(bx - ax, by - ay)


def clamp(val, lo, hi):
    return max(lo, min(hi, val))


# ---------------------------------------------------------------------------
# Bullet
# ---------------------------------------------------------------------------
class Bullet:
    def __init__(self, x, y, angle, speed, friendly):
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.friendly = friendly
        self.alive = True
        self.spawn_time = pygame.time.get_ticks()

    def update(self):
        self.x += self.vx
        self.y += self.vy
        # Off-screen or expired
        if (
            self.x < -20
            or self.x > SCREEN_W + 20
            or self.y < -20
            or self.y > SCREEN_H + 20
            or pygame.time.get_ticks() - self.spawn_time > BULLET_LIFETIME
        ):
            self.alive = False

    def draw(self, surface):
        pygame.draw.circle(surface, YELLOW, (int(self.x), int(self.y)), BULLET_RADIUS)


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------
class Player:
    def __init__(self):
        self.x = SCREEN_W / 2
        self.y = SCREEN_H / 2
        self.hp = PLAYER_MAX_HP
        self.turret_angle = 0.0
        self.last_shot = 0
        self.size = PLAYER_SIZE

    @property
    def rect(self):
        half = self.size // 2
        return pygame.Rect(self.x - half, self.y - half, self.size, self.size)

    def handle_input(self, keys, mx, my):
        dx, dy = 0, 0
        if keys[pygame.K_w]:
            dy -= 1
        if keys[pygame.K_s]:
            dy += 1
        if keys[pygame.K_a]:
            dx -= 1
        if keys[pygame.K_d]:
            dx += 1
        # Normalize diagonal
        if dx and dy:
            factor = 1.0 / math.sqrt(2)
            dx *= factor
            dy *= factor
        self.x += dx * PLAYER_SPEED
        self.y += dy * PLAYER_SPEED
        # Keep on screen
        half = self.size // 2
        self.x = clamp(self.x, half, SCREEN_W - half)
        self.y = clamp(self.y, half, SCREEN_H - half)
        # Turret follows mouse
        self.turret_angle = angle_to(self.x, self.y, mx, my)

    def try_shoot(self, bullets):
        now = pygame.time.get_ticks()
        if now - self.last_shot < PLAYER_SHOOT_COOLDOWN:
            return
        self.last_shot = now
        # Spawn bullet from turret tip
        tip_dist = self.size * 0.7
        bx = self.x + math.cos(self.turret_angle) * tip_dist
        by = self.y + math.sin(self.turret_angle) * tip_dist
        bullets.append(Bullet(bx, by, self.turret_angle, PLAYER_BULLET_SPEED, True))

    def draw(self, surface):
        half = self.size // 2
        # Body
        body_rect = pygame.Rect(self.x - half, self.y - half, self.size, self.size)
        pygame.draw.rect(surface, GREEN, body_rect, border_radius=4)
        pygame.draw.rect(surface, DARK_GREEN, body_rect, 2, border_radius=4)
        # Turret
        turret_len = self.size * 0.7
        turret_w = 6
        end_x = self.x + math.cos(self.turret_angle) * turret_len
        end_y = self.y + math.sin(self.turret_angle) * turret_len
        pygame.draw.line(surface, DARK_GREEN, (self.x, self.y), (end_x, end_y), turret_w)
        # Turret hub
        pygame.draw.circle(surface, DARK_GREEN, (int(self.x), int(self.y)), 8)


# ---------------------------------------------------------------------------
# Enemy
# ---------------------------------------------------------------------------
class Enemy:
    def __init__(self, x, y, hp, speed, shoot_cooldown):
        self.x = x
        self.y = y
        self.hp = hp
        self.max_hp = hp
        self.speed = speed
        self.shoot_cooldown = shoot_cooldown
        self.last_shot = pygame.time.get_ticks() + random.randint(500, 1500)
        self.size = ENEMY_SIZE
        self.alive = True
        self.angle = 0.0

    @property
    def rect(self):
        half = self.size // 2
        return pygame.Rect(self.x - half, self.y - half, self.size, self.size)

    def update(self, player, bullets):
        # Move toward player
        self.angle = angle_to(self.x, self.y, player.x, player.y)
        self.x += math.cos(self.angle) * self.speed
        self.y += math.sin(self.angle) * self.speed
        # Shoot periodically
        now = pygame.time.get_ticks()
        if now - self.last_shot >= self.shoot_cooldown:
            self.last_shot = now
            tip_dist = self.size * 0.7
            bx = self.x + math.cos(self.angle) * tip_dist
            by = self.y + math.sin(self.angle) * tip_dist
            bullets.append(Bullet(bx, by, self.angle, ENEMY_BULLET_SPEED, False))

    def draw(self, surface):
        half = self.size // 2
        body_rect = pygame.Rect(self.x - half, self.y - half, self.size, self.size)
        pygame.draw.rect(surface, RED, body_rect, border_radius=4)
        pygame.draw.rect(surface, DARK_RED, body_rect, 2, border_radius=4)
        # Turret
        turret_len = self.size * 0.7
        end_x = self.x + math.cos(self.angle) * turret_len
        end_y = self.y + math.sin(self.angle) * turret_len
        pygame.draw.line(surface, DARK_RED, (self.x, self.y), (end_x, end_y), 5)
        pygame.draw.circle(surface, DARK_RED, (int(self.x), int(self.y)), 7)
        # Health bar (only if damaged)
        if self.hp < self.max_hp:
            bar_w = self.size
            bar_h = 4
            bx = self.x - bar_w // 2
            by = self.y - half - 8
            pygame.draw.rect(surface, HEALTH_RED, (bx, by, bar_w, bar_h))
            fill = int(bar_w * self.hp / self.max_hp)
            pygame.draw.rect(surface, HEALTH_GREEN, (bx, by, fill, bar_h))


# ---------------------------------------------------------------------------
# Spawn helpers
# ---------------------------------------------------------------------------
def spawn_enemy(wave):
    """Create an enemy at a random screen edge with wave-scaled stats."""
    side = random.choice(["top", "bottom", "left", "right"])
    margin = 40
    if side == "top":
        x, y = random.randint(0, SCREEN_W), -margin
    elif side == "bottom":
        x, y = random.randint(0, SCREEN_W), SCREEN_H + margin
    elif side == "left":
        x, y = -margin, random.randint(0, SCREEN_H)
    else:
        x, y = SCREEN_W + margin, random.randint(0, SCREEN_H)

    hp = 1 if wave < 3 else 2
    speed = ENEMY_SPEED_BASE + wave * 0.08
    cooldown = max(600, ENEMY_SHOOT_COOLDOWN_BASE - wave * 120)
    return Enemy(x, y, hp, speed, cooldown)


def enemies_for_wave(wave):
    return WAVE_BASE_COUNT + wave


# ---------------------------------------------------------------------------
# HUD drawing
# ---------------------------------------------------------------------------
def draw_hud(surface, font, player, score, wave):
    # Score — top-left
    score_surf = font.render(f"Score: {score}", True, WHITE)
    surface.blit(score_surf, (16, 12))

    # Health bar — top-center
    bar_w, bar_h = 200, 20
    bx = SCREEN_W // 2 - bar_w // 2
    by = 12
    pygame.draw.rect(surface, DARK_GRAY, (bx - 2, by - 2, bar_w + 4, bar_h + 4))
    pygame.draw.rect(surface, HEALTH_RED, (bx, by, bar_w, bar_h))
    fill = int(bar_w * max(player.hp, 0) / PLAYER_MAX_HP)
    pygame.draw.rect(surface, HEALTH_GREEN, (bx, by, fill, bar_h))
    hp_text = font.render(f"HP {max(player.hp, 0)}/{PLAYER_MAX_HP}", True, WHITE)
    surface.blit(hp_text, (bx + bar_w // 2 - hp_text.get_width() // 2, by))

    # Wave — top-right
    wave_surf = font.render(f"Wave {wave}", True, WHITE)
    surface.blit(wave_surf, (SCREEN_W - wave_surf.get_width() - 16, 12))


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------
def draw_title(surface, font_big, font_sm):
    surface.fill(BG_COLOR)
    title = font_big.render("TANK BATTLE", True, TITLE_COLOR)
    sub = font_sm.render("Click to Start", True, GRAY)
    controls = font_sm.render("WASD: Move | Mouse: Aim | Click: Shoot | ESC: Quit", True, GRAY)
    surface.blit(title, (SCREEN_W // 2 - title.get_width() // 2, SCREEN_H // 3))
    surface.blit(sub, (SCREEN_W // 2 - sub.get_width() // 2, SCREEN_H // 2))
    surface.blit(controls, (SCREEN_W // 2 - controls.get_width() // 2, SCREEN_H // 2 + 50))


def draw_game_over(surface, font_big, font_sm, score, wave):
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 160))
    surface.blit(overlay, (0, 0))
    go = font_big.render("GAME OVER", True, HEALTH_RED)
    info = font_sm.render(f"Score: {score}  |  Wave: {wave}", True, WHITE)
    restart = font_sm.render("Press R to Restart  |  ESC to Quit", True, GRAY)
    surface.blit(go, (SCREEN_W // 2 - go.get_width() // 2, SCREEN_H // 3))
    surface.blit(info, (SCREEN_W // 2 - info.get_width() // 2, SCREEN_H // 2))
    surface.blit(restart, (SCREEN_W // 2 - restart.get_width() // 2, SCREEN_H // 2 + 50))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Tank Battle")
    clock = pygame.time.Clock()

    font_big = pygame.font.SysFont(None, 72)
    font_sm = pygame.font.SysFont(None, 28)
    font_hud = pygame.font.SysFont(None, 24)

    # State
    STATE_TITLE = 0
    STATE_PLAY = 1
    STATE_OVER = 2
    state = STATE_TITLE

    # Game variables (initialized/reset when entering play)
    player = None
    bullets = []
    enemies = []
    score = 0
    wave = 0
    enemies_remaining = 0  # how many left to spawn this wave
    last_spawn_time = 0
    wave_clear_time = 0

    def reset_game():
        nonlocal player, bullets, enemies, score, wave
        nonlocal enemies_remaining, last_spawn_time, wave_clear_time
        player = Player()
        bullets = []
        enemies = []
        score = 0
        wave = 0
        enemies_remaining = 0
        last_spawn_time = 0
        wave_clear_time = 0

    running = True
    while running:
        dt = clock.tick(FPS)
        now = pygame.time.get_ticks()
        mx, my = pygame.mouse.get_pos()

        # ---- Events ----
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if state == STATE_OVER and event.key == pygame.K_r:
                    reset_game()
                    state = STATE_PLAY
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if state == STATE_TITLE:
                    reset_game()
                    state = STATE_PLAY
                elif state == STATE_PLAY:
                    player.try_shoot(bullets)

        # ---- Update ----
        if state == STATE_PLAY:
            keys = pygame.key.get_pressed()
            player.handle_input(keys, mx, my)

            # Continuous shooting while mouse held
            if pygame.mouse.get_pressed()[0]:
                player.try_shoot(bullets)

            # Bullets
            for b in bullets:
                b.update()
            bullets = [b for b in bullets if b.alive]

            # Enemies
            for e in enemies:
                e.update(player, bullets)

            # --- Collisions ---
            # Player bullets → enemies
            for b in bullets:
                if not b.friendly:
                    continue
                for e in enemies:
                    if not e.alive:
                        continue
                    if dist(b.x, b.y, e.x, e.y) < e.size / 2 + BULLET_RADIUS:
                        b.alive = False
                        e.hp -= 1
                        if e.hp <= 0:
                            e.alive = False
                            score += 10 * wave
                        break

            # Enemy bullets → player
            for b in bullets:
                if b.friendly:
                    continue
                if dist(b.x, b.y, player.x, player.y) < player.size / 2 + BULLET_RADIUS:
                    b.alive = False
                    player.hp -= 10

            # Enemy body → player (contact damage)
            for e in enemies:
                if e.alive and dist(e.x, e.y, player.x, player.y) < (e.size + player.size) / 2:
                    player.hp -= 0.3  # gradual contact damage

            # Remove dead
            enemies = [e for e in enemies if e.alive]
            bullets = [b for b in bullets if b.alive]

            # Check player death
            if player.hp <= 0:
                state = STATE_OVER

            # --- Wave logic ---
            if enemies_remaining <= 0 and len(enemies) == 0:
                # Start next wave after a pause
                if wave_clear_time == 0:
                    wave_clear_time = now
                elif now - wave_clear_time >= WAVE_PAUSE:
                    wave += 1
                    enemies_remaining = enemies_for_wave(wave)
                    wave_clear_time = 0
                    last_spawn_time = now

            # Spawn enemies one by one
            if enemies_remaining > 0 and now - last_spawn_time >= WAVE_SPAWN_DELAY:
                enemies.append(spawn_enemy(wave))
                enemies_remaining -= 1
                last_spawn_time = now

        # ---- Draw ----
        if state == STATE_TITLE:
            draw_title(screen, font_big, font_sm)

        elif state == STATE_PLAY:
            screen.fill(BG_COLOR)
            # Draw grid for visual reference
            for gx in range(0, SCREEN_W, 80):
                pygame.draw.line(screen, (50, 50, 50), (gx, 0), (gx, SCREEN_H))
            for gy in range(0, SCREEN_H, 80):
                pygame.draw.line(screen, (50, 50, 50), (0, gy), (SCREEN_W, gy))

            for e in enemies:
                e.draw(screen)
            player.draw(screen)
            for b in bullets:
                b.draw(screen)
            draw_hud(screen, font_hud, player, score, wave)

        elif state == STATE_OVER:
            # Keep last frame visible under overlay
            draw_game_over(screen, font_big, font_sm, score, wave)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
