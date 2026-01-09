/**
 * Phase 6: Semantic Zoom Controller
 * 
 * Four locked zoom levels with visibility/detail gating.
 * READ-ONLY - never opens content, never calls Expand/Apply.
 * 
 * Levels:
 * 0 - OVERVIEW: dots only, no halos/titles/links/badges
 * 1 - EXPLORE (default): full orbs, halos, links, badges, sheet allowed
 * 2 - INSPECT: selected TP enlarged, neighbors dimmed, titles more visible
 * 3 - FOCUS: selected TP + direct links only, others hidden, sheet expanded
 */

export const ZOOM_LEVEL = {
  OVERVIEW: 0,
  EXPLORE: 1,
  INSPECT: 2,
  FOCUS: 3
};

export const ZOOM_CONFIG = {
  // Level 0 - OVERVIEW
  [ZOOM_LEVEL.OVERVIEW]: {
    name: 'overview',
    orbScale: 0.6,
    showHalos: false,
    showTitles: false,
    showLinks: false,
    showBadges: false,
    showCenterHalo: true,
    centerDotOpacity: 1,
    unselectedOpacity: 0.9,
    neighborDim: 0,
    sheetAllowed: false,
    glowEnabled: false
  },
  // Level 1 - EXPLORE (default)
  [ZOOM_LEVEL.EXPLORE]: {
    name: 'explore',
    orbScale: 1.0,
    showHalos: true,
    showTitles: false,  // Only on hover
    showLinks: true,
    showBadges: true,
    showCenterHalo: true,
    centerDotOpacity: 1,
    unselectedOpacity: 0.95,
    neighborDim: 0,
    sheetAllowed: true,
    glowEnabled: true
  },
  // Level 2 - INSPECT
  [ZOOM_LEVEL.INSPECT]: {
    name: 'inspect',
    orbScale: 1.0,
    selectedScale: 1.35,
    showHalos: true,
    showTitles: true,  // Always visible for selected
    showLinks: true,
    linkThickness: 1.5,
    showBadges: true,
    showCenterHalo: true,
    centerDotOpacity: 0.8,
    unselectedOpacity: 0.6,
    neighborDim: 0.25,
    sheetAllowed: true,
    sheetPreferred: 'peek',
    glowEnabled: true
  },
  // Level 3 - FOCUS
  [ZOOM_LEVEL.FOCUS]: {
    name: 'focus',
    orbScale: 1.0,
    selectedScale: 1.5,
    showHalos: true,
    showTitles: true,
    showLinks: true,
    linkThickness: 2,
    showBadges: true,
    showCenterHalo: false,
    centerDotOpacity: 0.3,
    unselectedOpacity: 0.15,
    neighborDim: 0.5,
    unrelatedHidden: true,
    sheetAllowed: true,
    sheetPreferred: 'expanded',
    glowEnabled: true
  }
};

/**
 * Custom hook for zoom control
 */
export function useZoomController(initialLevel = ZOOM_LEVEL.EXPLORE) {
  const [level, setLevel] = useState(initialLevel);
  const [isAnimating, setIsAnimating] = useState(false);
  
  // Smooth level transition
  const transitionToLevel = useCallback((newLevel) => {
    const clampedLevel = Math.max(ZOOM_LEVEL.OVERVIEW, Math.min(ZOOM_LEVEL.FOCUS, newLevel));
    if (clampedLevel !== level && !isAnimating) {
      setIsAnimating(true);
      setLevel(clampedLevel);
      // Animation duration matches motion timing
      setTimeout(() => setIsAnimating(false), 800);
    }
  }, [level, isAnimating]);
  
  // Zoom in/out handlers
  const zoomIn = useCallback(() => {
    transitionToLevel(level + 1);
  }, [level, transitionToLevel]);
  
  const zoomOut = useCallback(() => {
    transitionToLevel(level - 1);
  }, [level, transitionToLevel]);
  
  // Get current config
  const config = ZOOM_CONFIG[level];
  
  return {
    level,
    config,
    zoomIn,
    zoomOut,
    setLevel: transitionToLevel,
    isAnimating,
    canZoomIn: level < ZOOM_LEVEL.FOCUS,
    canZoomOut: level > ZOOM_LEVEL.OVERVIEW
  };
}

// Import React hooks
import { useState, useCallback } from 'react';
