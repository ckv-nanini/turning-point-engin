/**
 * Phase 5: Visual Encoding Theme
 * 
 * All visual constants for Orb World styling.
 * Presentation-only - no logic/API changes.
 */

// Background theme - warm parchment/stone
export const BACKGROUND = {
  base: '#1a1915',           // warm dark stone
  surface: '#1f1d18',        // slightly lighter surface
  border: 'rgba(139, 119, 92, 0.15)', // muted warm border
};

// Center dot - source of truth
export const CENTER_DOT = {
  color: '#1a1612',          // near-black
  size: 12,
  halo: {
    color: 'rgba(180, 160, 130, 0.12)',
    size: 60,
    breathingCycle: 12000,   // 12 seconds
    breathingAmplitude: 0.15 // 15% variation
  }
};

// TP Orb base styling
export const ORB_BASE = {
  fill: '#e8e4dc',           // neutral stone/off-white
  border: 'rgba(139, 119, 92, 0.3)',
  size: 22,
  sizeMultipliers: {
    core: 1.35,
    primary: 1.15,
    secondary: 1.0,
    edge: 0.85
  }
};

// Archetype encoding - halo tint based on mechanism_vector
export const ARCHETYPE_COLORS = {
  structure: 'rgba(120, 140, 160, 0.6)',   // muted blue-gray
  signal: 'rgba(180, 150, 90, 0.6)',       // soft amber
  load: 'rgba(150, 110, 100, 0.6)',        // desaturated red-brown
  environment: 'rgba(130, 150, 120, 0.6)', // sage green
  behavior: 'rgba(140, 120, 160, 0.6)',    // muted violet
  general: 'rgba(140, 130, 120, 0.5)'      // neutral gray
};

// Map mechanism keywords to archetypes
export const MECHANISM_TO_ARCHETYPE = {
  // Structure-related
  'structure': 'structure',
  'framework': 'structure',
  'architecture': 'structure',
  'organization': 'structure',
  'hierarchy': 'structure',
  'foundation': 'structure',
  'system': 'structure',
  
  // Signal-related
  'signal': 'signal',
  'indicator': 'signal',
  'pattern': 'signal',
  'trend': 'signal',
  'recognition': 'signal',
  'detection': 'signal',
  'metric': 'signal',
  
  // Load-related
  'load': 'load',
  'pressure': 'load',
  'stress': 'load',
  'constraint': 'load',
  'limit': 'load',
  'capacity': 'load',
  'resource': 'load',
  
  // Environment-related
  'environment': 'environment',
  'context': 'environment',
  'market': 'environment',
  'external': 'environment',
  'ecosystem': 'environment',
  'condition': 'environment',
  
  // Behavior-related
  'behavior': 'behavior',
  'decision': 'behavior',
  'action': 'behavior',
  'response': 'behavior',
  'reaction': 'behavior',
  'choice': 'behavior',
  'causal': 'behavior',
  'reasoning': 'behavior',
  'analysis': 'behavior'
};

// Confidence encoding - halo intensity
export const CONFIDENCE_INTENSITY = {
  low: {
    opacity: 0.2,
    blur: 8,
    spread: 4
  },
  medium: {
    opacity: 0.4,
    blur: 12,
    spread: 6
  },
  high: {
    opacity: 0.6,
    blur: 16,
    spread: 8
  }
};

// Selection state
export const SELECTION = {
  ring: {
    color: 'rgba(200, 180, 150, 0.6)',
    width: 2,
    blur: 8
  },
  scale: 1.25
};

// Visited marker
export const VISITED_MARKER = {
  enabled: true,
  color: '#4a453d',          // neutral darker stone
  size: 4
};

// Case accent color (single muted accent)
export const CASE_ACCENT = {
  color: 'rgba(180, 130, 90, 0.8)',    // muted warm accent
  badgeSize: 6,
  linkWidth: 2,
  tokenOutline: 'rgba(180, 130, 90, 0.5)'
};

// Suggestion highlights
export const SUGGESTION_HIGHLIGHT = {
  pulseColor: 'rgba(200, 180, 150, 0.3)',
  duration: 8000,  // 8 seconds
  rankBadge: {
    size: 14,
    bg: 'rgba(30, 28, 24, 0.9)',
    text: 'rgba(200, 180, 150, 0.9)'
  }
};

// Link styles
export const LINKS = {
  tpToTp: {
    color: 'rgba(140, 130, 120, 0.25)',
    width: 1,
    hoverColor: 'rgba(140, 130, 120, 0.4)'
  },
  caseToTp: {
    color: CASE_ACCENT.color,
    width: 2
  }
};

// Orbital rings
export const ORBITAL_RINGS = {
  color: 'rgba(139, 119, 92, 0.08)',
  width: 1
};

/**
 * Get archetype from mechanism_vector
 */
export function getArchetype(mechanismVector) {
  if (!mechanismVector || !Array.isArray(mechanismVector) || mechanismVector.length === 0) {
    return 'general';
  }
  
  // Check first mechanism for matching keywords
  const firstMechanism = mechanismVector[0].toLowerCase();
  
  for (const [keyword, archetype] of Object.entries(MECHANISM_TO_ARCHETYPE)) {
    if (firstMechanism.includes(keyword)) {
      return archetype;
    }
  }
  
  // Check other mechanisms if first didn't match
  for (const mechanism of mechanismVector.slice(1)) {
    const lowerMech = mechanism.toLowerCase();
    for (const [keyword, archetype] of Object.entries(MECHANISM_TO_ARCHETYPE)) {
      if (lowerMech.includes(keyword)) {
        return archetype;
      }
    }
  }
  
  return 'general';
}

/**
 * Get halo style for an orb
 */
export function getHaloStyle(tp) {
  const archetype = getArchetype(tp?.mechanism_vector);
  const archetypeColor = ARCHETYPE_COLORS[archetype] || ARCHETYPE_COLORS.general;
  const confidence = tp?.confidence_band || 'low';
  const intensity = CONFIDENCE_INTENSITY[confidence] || CONFIDENCE_INTENSITY.low;
  
  return {
    color: archetypeColor,
    opacity: intensity.opacity,
    blur: intensity.blur,
    spread: intensity.spread
  };
}
