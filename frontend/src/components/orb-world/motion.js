/**
 * Phase 6: Motion Timing & Easing
 * 
 * Calm, trustworthy motion parameters.
 * No spring, no bounce, no overshoot.
 */

// Default transition durations
export const MOTION_TIMING = {
  // Main transitions (700-900ms)
  default: 800,
  slow: 900,
  medium: 750,
  
  // Hover/inspect micro transitions (150-220ms)
  micro: 180,
  microFast: 150,
  microSlow: 220,
  
  // Zoom level transitions
  zoomTransition: 800,
  
  // Sheet transitions
  sheetOpen: 800,
  sheetClose: 700,
  
  // Selection focus
  selectionFocus: 750
};

// Easing functions (smooth, no spring/bounce)
export const MOTION_EASING = {
  default: 'cubic-bezier(0.4, 0, 0.2, 1)',      // Smooth ease-in-out
  gentle: 'cubic-bezier(0.25, 0.1, 0.25, 1)',   // Very gentle
  enter: 'cubic-bezier(0, 0, 0.2, 1)',          // Ease out (for entering)
  exit: 'cubic-bezier(0.4, 0, 1, 1)',           // Ease in (for exiting)
  linear: 'linear'
};

// CSS transition strings
export const MOTION_TRANSITIONS = {
  // Orb transitions
  orb: `all ${MOTION_TIMING.micro}ms ${MOTION_EASING.default}`,
  orbSelection: `all ${MOTION_TIMING.selectionFocus}ms ${MOTION_EASING.gentle}`,
  
  // Zoom-related transitions
  zoom: `all ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.default}`,
  zoomOpacity: `opacity ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.gentle}`,
  
  // Sheet transitions
  sheet: `all ${MOTION_TIMING.sheetOpen}ms ${MOTION_EASING.gentle}`,
  
  // Hover transitions
  hover: `all ${MOTION_TIMING.micro}ms ${MOTION_EASING.default}`,
  
  // Link transitions
  link: `all ${MOTION_TIMING.medium}ms ${MOTION_EASING.gentle}`
};

/**
 * Get transition style for a specific context
 */
export function getTransitionStyle(context = 'default') {
  return MOTION_TRANSITIONS[context] || MOTION_TRANSITIONS.orb;
}

/**
 * Apply smooth transition to an element style object
 */
export function withSmoothTransition(style, context = 'orb') {
  return {
    ...style,
    transition: getTransitionStyle(context)
  };
}
