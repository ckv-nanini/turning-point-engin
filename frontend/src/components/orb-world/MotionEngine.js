/**
 * MotionEngine - Deterministic Orbital Motion Calculator
 * 
 * Owns theta/r/omega for each orb and drives requestAnimationFrame.
 * Implements soft angular separation within rings.
 * 
 * Architecture:
 * - Each orb has: { id, theta, r, omega, ring }
 * - Position = center + r * [cos(theta), sin(theta)]
 * - Ring-based angular velocity with ≤ ±3% per-orb micro-variation
 */

// Orbital ring configuration
export const RING_CONFIG = {
  core: { radius: 80, baseOmega: 0.0008, color: '#10b981' },      // emerald-500
  primary: { radius: 140, baseOmega: 0.0006, color: '#06b6d4' },   // cyan-500
  secondary: { radius: 200, baseOmega: 0.0004, color: '#8b5cf6' }, // violet-500
  edge: { radius: 260, baseOmega: 0.0002, color: '#6b7280' }       // gray-500
};

// Map centrality_band to ring
export const CENTRALITY_TO_RING = {
  core: 'core',
  primary: 'primary',
  secondary: 'secondary',
  edge: 'edge'
};

/**
 * Generate deterministic micro-variation for angular velocity
 * Uses orb ID hash to ensure same orb always gets same variation
 */
function hashCode(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = ((hash << 5) - hash) + char;
    hash = hash & hash;
  }
  return hash;
}

function getOmegaVariation(orbId) {
  // Generate ±3% variation deterministically based on ID
  const hash = hashCode(orbId);
  const normalized = (hash % 1000) / 1000; // 0 to 1
  return 0.97 + (normalized * 0.06); // 0.97 to 1.03
}

/**
 * Generate initial theta for an orb deterministically
 */
function getInitialTheta(orbId, index, totalInRing) {
  // Distribute evenly around the ring, with small deterministic offset
  const baseAngle = (2 * Math.PI * index) / Math.max(totalInRing, 1);
  const hash = hashCode(orbId);
  const offset = ((hash % 100) / 100) * 0.2 - 0.1; // ±0.1 radians
  return baseAngle + offset;
}

/**
 * Soft angular separation - push orbs apart if too close
 * Deterministic, bounded iterations, theta-only adjustment
 */
function applySoftSeparation(orbs, ring, minAngularDistance = 0.3) {
  const ringOrbs = orbs.filter(o => o.ring === ring);
  if (ringOrbs.length <= 1) return;
  
  const maxIterations = 5;
  const pushStrength = 0.1;
  
  for (let iter = 0; iter < maxIterations; iter++) {
    let anyPush = false;
    
    for (let i = 0; i < ringOrbs.length; i++) {
      for (let j = i + 1; j < ringOrbs.length; j++) {
        const orb1 = ringOrbs[i];
        const orb2 = ringOrbs[j];
        
        // Calculate angular distance (wrapped)
        let diff = orb2.theta - orb1.theta;
        while (diff > Math.PI) diff -= 2 * Math.PI;
        while (diff < -Math.PI) diff += 2 * Math.PI;
        
        const absDiff = Math.abs(diff);
        
        if (absDiff < minAngularDistance) {
          // Push apart
          const push = (minAngularDistance - absDiff) * pushStrength;
          if (diff > 0) {
            orb1.theta -= push;
            orb2.theta += push;
          } else {
            orb1.theta += push;
            orb2.theta -= push;
          }
          anyPush = true;
        }
      }
    }
    
    if (!anyPush) break;
  }
  
  // Normalize theta to [0, 2π]
  ringOrbs.forEach(orb => {
    while (orb.theta < 0) orb.theta += 2 * Math.PI;
    while (orb.theta >= 2 * Math.PI) orb.theta -= 2 * Math.PI;
  });
}

/**
 * MotionEngine class
 */
export class MotionEngine {
  constructor() {
    this.orbs = [];
    this.animationId = null;
    this.lastTime = 0;
    this.onUpdate = null;
    this.center = { x: 0, y: 0 };
  }
  
  /**
   * Initialize orbs from turning points
   */
  initialize(turningPoints, centerX, centerY) {
    this.center = { x: centerX, y: centerY };
    
    // Group TPs by ring
    const ringGroups = { core: [], primary: [], secondary: [], edge: [] };
    
    turningPoints.forEach(tp => {
      const ring = CENTRALITY_TO_RING[tp.centrality_band] || 'edge';
      ringGroups[ring].push(tp);
    });
    
    // Create orb state for each TP
    this.orbs = [];
    
    Object.entries(ringGroups).forEach(([ring, tps]) => {
      const config = RING_CONFIG[ring];
      
      tps.forEach((tp, index) => {
        const orb = {
          id: tp.id,
          tp: tp,
          ring: ring,
          theta: getInitialTheta(tp.id, index, tps.length),
          r: config.radius,
          omega: config.baseOmega * getOmegaVariation(tp.id),
          color: config.color
        };
        this.orbs.push(orb);
      });
    });
    
    // Apply initial soft separation for each ring
    Object.keys(ringGroups).forEach(ring => {
      applySoftSeparation(this.orbs, ring);
    });
    
    return this.orbs;
  }
  
  /**
   * Calculate position from theta and r
   */
  getPosition(orb) {
    return {
      x: this.center.x + orb.r * Math.cos(orb.theta),
      y: this.center.y + orb.r * Math.sin(orb.theta)
    };
  }
  
  /**
   * Update all orbs for a given delta time
   */
  update(deltaTime) {
    // Update theta based on omega
    this.orbs.forEach(orb => {
      orb.theta += orb.omega * deltaTime;
      // Normalize theta
      while (orb.theta >= 2 * Math.PI) orb.theta -= 2 * Math.PI;
      while (orb.theta < 0) orb.theta += 2 * Math.PI;
    });
    
    // Apply soft separation periodically (every ~500ms worth of updates)
    Object.keys(RING_CONFIG).forEach(ring => {
      applySoftSeparation(this.orbs, ring, 0.25);
    });
    
    return this.orbs.map(orb => ({
      ...orb,
      position: this.getPosition(orb)
    }));
  }
  
  /**
   * Animation loop
   */
  animate(timestamp) {
    if (!this.lastTime) this.lastTime = timestamp;
    const deltaTime = timestamp - this.lastTime;
    this.lastTime = timestamp;
    
    const updatedOrbs = this.update(deltaTime);
    
    if (this.onUpdate) {
      this.onUpdate(updatedOrbs);
    }
    
    this.animationId = requestAnimationFrame(this.animate.bind(this));
  }
  
  /**
   * Start the animation loop
   */
  start(onUpdate) {
    this.onUpdate = onUpdate;
    this.lastTime = 0;
    this.animationId = requestAnimationFrame(this.animate.bind(this));
  }
  
  /**
   * Stop the animation loop
   */
  stop() {
    if (this.animationId) {
      cancelAnimationFrame(this.animationId);
      this.animationId = null;
    }
  }
  
  /**
   * Get current orb positions without animation
   */
  getPositions() {
    return this.orbs.map(orb => ({
      ...orb,
      position: this.getPosition(orb)
    }));
  }
}

export default MotionEngine;
