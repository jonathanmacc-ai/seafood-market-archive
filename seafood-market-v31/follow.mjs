// The view may turn during a held stride. Keep the player's steering frame
// independent of that correction so a held direction stays a straight line.
export class Follow {
  offset = 0;
  axis = null;
  time = 0;
  wait = 0;

  interrupt() {
    this.wait = 1.45;
    this.time = 0;
  }

  basis(yaw, right, forward) {
    if (!right && !forward) {
      this.axis = null;
      this.offset = 0;
      return yaw;
    }
    const direction = Math.atan2(right, forward);
    // Ignore thumb jitter, but use the visible view for a new direction.
    if (this.axis === null || Math.cos(direction-this.axis) < .978 ||
        (direction === 0 && this.axis !== 0)) {
      this.offset = 0;
      this.axis = direction;
    }
    return yaw - this.offset;
  }

  advance(dt, yaw, facing, travelling, looking) {
    if (looking) this.interrupt();
    this.wait = Math.max(0, this.wait - dt);
    if (!travelling || this.wait > 0) {
      this.time = 0;
      return yaw;
    }
    this.time += dt;
    const t = Math.min(1, Math.max(0, (this.time - .55) / .8));
    const ease = t*t*(3-2*t);
    const error = Math.atan2(Math.sin(facing-yaw), Math.cos(facing-yaw));
    const turn = Math.max(-.38*dt, Math.min(.38*dt, error*(1-Math.exp(-1.1*dt)))) * ease;
    if (this.axis !== null) this.offset += turn;
    return yaw + turn;
  }
}
