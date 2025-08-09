# Spinning Hexagon Bounce (Pygame)

A simple 2D simulation of a ball bouncing inside a rotating hexagon. The ball is affected by gravity and friction, and it bounces realistically off rotating walls by accounting for the walls' instantaneous velocity due to rotation.

## Requirements

- Python 3.9+
- Pygame 2.5+

Install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

## Run

```bash
python spinning_hexagon_bounce.py
```

Controls:
- A / D: Decrease / Increase angular velocity (deg/s)
- R: Reset ball position and velocity
- ESC: Quit

## Notes
- Physics includes gravity, air drag, restitution, and collision friction.
- Collisions use inward edge normals of the rotating hexagon. Wall motion is included using v = ω × r at the contact point for more realistic bounces.
