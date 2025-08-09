import math
import sys
import random
import pygame


# Simulation parameters
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 900
CENTER = pygame.math.Vector2(WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2)

HEX_RADIUS = 320.0
HEX_SIDES = 6
INITIAL_OMEGA_DEG_PER_SEC = 45.0  # positive is CCW
MAX_OMEGA_DEG_PER_SEC = 180.0

BALL_RADIUS = 14.0
BALL_RESTITUTION = 0.88  # bounciness [0-1]
CONTACT_FRICTION = 0.18  # tangential damping upon impact [0-1]
AIR_DRAG = 0.02          # linear velocity damping per second
GRAVITY_PX_PER_S2 = 1400.0

BACKGROUND_COLOR = (15, 18, 26)
HEX_COLOR = (200, 220, 255)
BALL_COLOR = (255, 105, 97)
INFO_COLOR = (180, 190, 210)
EDGE_THICKNESS = 3

MAX_DT = 1.0 / 60.0
TARGET_FPS = 120


def clamp(value: float, min_value: float, max_value: float) -> float:
    return max(min_value, min(value, max_value))


def left_normal(vec: pygame.math.Vector2) -> pygame.math.Vector2:
    return pygame.math.Vector2(-vec.y, vec.x)


def rotate_point(point: pygame.math.Vector2, angle_rad: float, origin: pygame.math.Vector2) -> pygame.math.Vector2:
    s = math.sin(angle_rad)
    c = math.cos(angle_rad)
    px = point.x - origin.x
    py = point.y - origin.y
    rx = px * c - py * s
    ry = px * s + py * c
    return pygame.math.Vector2(rx + origin.x, ry + origin.y)


def angular_velocity_vector(omega_rad_s: float, r: pygame.math.Vector2) -> pygame.math.Vector2:
    # v = omega x r; in 2D, with omega along +z, v = omega * (-r_y, r_x)
    return pygame.math.Vector2(-omega_rad_s * r.y, omega_rad_s * r.x)


class Hexagon:
    def __init__(self, center: pygame.math.Vector2, radius: float, sides: int = 6):
        self.center = center
        self.radius = radius
        self.sides = sides
        self.angle_rad = 0.0
        self.omega_rad_s = math.radians(INITIAL_OMEGA_DEG_PER_SEC)

    def update(self, dt: float):
        self.angle_rad += self.omega_rad_s * dt

    def vertices(self):
        verts = []
        for i in range(self.sides):
            a = self.angle_rad + (i * 2.0 * math.pi / self.sides)
            x = self.center.x + self.radius * math.cos(a)
            y = self.center.y + self.radius * math.sin(a)
            verts.append(pygame.math.Vector2(x, y))
        return verts

    def edges_with_normals(self):
        verts = self.vertices()
        edges = []
        for i in range(len(verts)):
            a = verts[i]
            b = verts[(i + 1) % len(verts)]
            edge_vec = b - a
            n = left_normal(edge_vec)
            if n.length_squared() > 0:
                n = n.normalize()  # inward normal for CCW ordering
            else:
                n = pygame.math.Vector2(0, 0)
            edges.append((a, b, n))
        return edges

    def wall_velocity_at_point(self, point: pygame.math.Vector2) -> pygame.math.Vector2:
        r = point - self.center
        return angular_velocity_vector(self.omega_rad_s, r)


class Ball:
    def __init__(self, position: pygame.math.Vector2, radius: float):
        self.position = position
        self.velocity = pygame.math.Vector2(0.0, 0.0)
        self.radius = radius

    def apply_forces(self, dt: float):
        self.velocity.y += GRAVITY_PX_PER_S2 * dt
        drag_factor = max(0.0, 1.0 - AIR_DRAG * dt)
        self.velocity *= drag_factor

    def integrate(self, dt: float):
        self.position += self.velocity * dt

    def collide_with_hexagon(self, hexagon: Hexagon):
        # Resolve collisions against each edge, accounting for moving wall velocities
        corrected = False
        edges = hexagon.edges_with_normals()
        for a, b, n in edges:
            if n.length_squared() == 0:
                continue
            to_point = self.position - a
            distance = n.dot(to_point)  # positive when inside
            if distance < self.radius:
                penetration = self.radius - distance
                # Positional correction along inward normal
                self.position += n * penetration
                corrected = True

                # Contact point on wall after correction
                contact_point = self.position - n * self.radius
                wall_vel = hexagon.wall_velocity_at_point(contact_point)

                # Relative velocity at contact
                rel_vel = self.velocity - wall_vel
                rel_normal_speed = rel_vel.dot(n)

                # Only resolve if moving into the wall (towards negative relative normal)
                if rel_normal_speed < 0.0:
                    # Reflect normal component with restitution
                    new_rel_normal_speed = -BALL_RESTITUTION * rel_normal_speed
                    rel_vel += (new_rel_normal_speed - rel_normal_speed) * n

                    # Apply tangential friction (kinetic-like)
                    tangential = rel_vel - rel_vel.dot(n) * n
                    tangential_mag = tangential.length()
                    if tangential_mag > 1e-8:
                        tangential *= max(0.0, 1.0 - CONTACT_FRICTION)

                    rel_vel = rel_vel.dot(n) * n + tangential

                    # Convert back to world velocity
                    self.velocity = wall_vel + rel_vel

        return corrected


def draw_hexagon(surface, hexagon: Hexagon):
    verts = hexagon.vertices()
    # Draw edges
    for i in range(len(verts)):
        a = verts[i]
        b = verts[(i + 1) % len(verts)]
        pygame.draw.line(surface, HEX_COLOR, a, b, EDGE_THICKNESS)


def draw_ball(surface, ball: Ball):
    pygame.draw.circle(surface, BALL_COLOR, (int(ball.position.x), int(ball.position.y)), int(ball.radius))


def draw_info(surface, clock, hexagon: Hexagon):
    font = pygame.font.SysFont("consolas", 18)
    fps_text = f"FPS: {clock.get_fps():5.1f}"
    omega_deg = math.degrees(hexagon.omega_rad_s)
    info_lines = [
        fps_text,
        f"omega: {omega_deg:5.1f} deg/s (A/D to change)",
        f"gravity: {GRAVITY_PX_PER_S2:.0f} px/s^2",
        f"restitution: {BALL_RESTITUTION:.2f}, friction: {CONTACT_FRICTION:.2f}",
        "ESC to quit, R to reset",
    ]
    y = 10
    for line in info_lines:
        surf = font.render(line, True, INFO_COLOR)
        surface.blit(surf, (10, y))
        y += 22


def reset_simulation(ball: Ball):
    ball.position.update(CENTER.x, CENTER.y - HEX_RADIUS * 0.2)
    angle = random.uniform(0, 2 * math.pi)
    speed = random.uniform(50, 150)
    ball.velocity.update(speed * math.cos(angle), speed * math.sin(angle))


def main():
    pygame.init()
    pygame.display.set_caption("Ball in a Spinning Hexagon – Gravity & Friction")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    clock = pygame.time.Clock()

    hexagon = Hexagon(CENTER, HEX_RADIUS, HEX_SIDES)
    ball = Ball(CENTER.copy(), BALL_RADIUS)
    reset_simulation(ball)

    running = True
    while running:
        raw_dt = clock.tick(TARGET_FPS) / 1000.0
        dt = clamp(raw_dt, 0.0, MAX_DT)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_r:
                    reset_simulation(ball)

        keys = pygame.key.get_pressed()
        if keys[pygame.K_a]:
            hexagon.omega_rad_s = clamp(
                hexagon.omega_rad_s - math.radians(60.0) * dt,
                -math.radians(MAX_OMEGA_DEG_PER_SEC),
                math.radians(MAX_OMEGA_DEG_PER_SEC),
            )
        if keys[pygame.K_d]:
            hexagon.omega_rad_s = clamp(
                hexagon.omega_rad_s + math.radians(60.0) * dt,
                -math.radians(MAX_OMEGA_DEG_PER_SEC),
                math.radians(MAX_OMEGA_DEG_PER_SEC),
            )

        # Update simulation
        hexagon.update(dt)
        ball.apply_forces(dt)
        ball.integrate(dt)
        ball.collide_with_hexagon(hexagon)

        # Rendering
        screen.fill(BACKGROUND_COLOR)
        draw_hexagon(screen, hexagon)
        draw_ball(screen, ball)
        draw_info(screen, clock, hexagon)
        pygame.display.flip()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()