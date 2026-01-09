/**
 * OrbWorld - Main container for the orbital visualization
 * 
 * Phase 3A: Motion & Rendering
 * Phase 3B: Interaction Ladder + TP Overlay
 * Phase 3C: Case Token, Satellites, Engine Wiring
 * Phase 4A: Bottom Sheet UI (replaces TP Overlay)
 * Phase 5: Visual Encoding (warm theme, archetype/confidence encoding)
 * Phase 6: Semantic Zoom + Motion Polish + Sound Hooks
 */
import React, { useEffect, useState, useRef, useMemo, useCallback, useReducer } from 'react';
import { MotionEngine, RING_CONFIG } from './MotionEngine';
import { OrbRenderer, CenterDot, OrbitalRings } from './OrbRenderer';
import { BottomSheet, SHEET_STATE } from './BottomSheet';
import { CaseToken } from './CaseToken';
import { ActionSatellites } from './ActionSatellites';
import { TitleTooltip } from './TitleTooltip';
import { SourceSelector } from './SourceSelector';
import { BACKGROUND } from './theme';
import { ZOOM_LEVEL, ZOOM_CONFIG, useZoomController } from './ZoomController';
import { useSoundManager, soundManager } from './SoundManager';
import { MOTION_TIMING, MOTION_EASING } from './motion';

const API_URL = process.env.REACT_APP_BACKEND_URL;

// Reducer for TP loading state to avoid setState in effects
function tpReducer(state, action) {
  switch (action.type) {
    case 'LOADING':
      return { turningPoints: [], loading: true, error: null };
    case 'SUCCESS':
      return { turningPoints: action.payload, loading: false, error: null };
    case 'ERROR':
      return { turningPoints: [], loading: false, error: action.payload };
    case 'RESET':
      return { turningPoints: [], loading: false, error: null };
    default:
      return state;
  }
}

/**
 * Hook to load canonical turning points for an artifact
 */
function useTurningPoints(artifactId, token) {
  const [state, dispatch] = useReducer(tpReducer, {
    turningPoints: [],
    loading: false,
    error: null
  });
  
  useEffect(() => {
    // Skip if no artifact or token
    if (!artifactId || !token) {
      dispatch({ type: 'RESET' });
      return;
    }
    
    let cancelled = false;
    dispatch({ type: 'LOADING' });
    
    // Fetch canonical equalized turning points (NOT tp_candidates)
    fetch(`${API_URL}/api/turning-points`, {
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
      }
    })
      .then(res => {
        if (!res.ok) throw new Error('Failed to fetch turning points');
        return res.json();
      })
      .then(data => {
        if (cancelled) return;
        // Filter to only TPs for this artifact
        const artifactTPs = data.filter(tp => tp.artifact_id === artifactId);
        dispatch({ type: 'SUCCESS', payload: artifactTPs });
      })
      .catch(err => {
        if (cancelled) return;
        console.error('Error loading turning points:', err);
        dispatch({ type: 'ERROR', payload: err.message });
      });
    
    return () => {
      cancelled = true;
    };
  }, [artifactId, token]);
  
  return state;
}

/**
 * OrbWorld Component - Full Phase 3 Implementation
 */
export function OrbWorld({ 
  artifactId: initialArtifactId, 
  projectId,
  caseId,
  token,
  width = 600,
  height = 600,
  showRings = true,
  showSourceSelector = true,
  onSourceSwitch,
  onCaseEvent
}) {
  const containerRef = useRef(null);
  const engineRef = useRef(null);
  const [orbs, setOrbs] = useState([]);
  
  // Current artifact state (can change via source switching)
  const [artifactId, setArtifactId] = useState(initialArtifactId);
  
  // Interaction state
  const [selectedOrbId, setSelectedOrbId] = useState(null);
  const [hoveredOrbId, setHoveredOrbId] = useState(null);
  const [tooltipOrb, setTooltipOrb] = useState(null);
  const [highlightedOrbIds, setHighlightedOrbIds] = useState([]);
  
  // Bottom sheet state (Phase 4A)
  const [sheetState, setSheetState] = useState(SHEET_STATE.HIDDEN);
  
  // Phase 5: Visited orbs tracking
  const [visitedOrbIds, setVisitedOrbIds] = useState(new Set());
  
  // Phase 5: Case-linked orbs tracking
  const [linkedCaseOrbIds, setLinkedCaseOrbIds] = useState(new Set());
  
  // Phase 5: Highlight ranks for suggest-next
  const [highlightRanks, setHighlightRanks] = useState({});
  
  // Mobile tap state for double-tap detection
  const lastTapRef = useRef({ orbId: null, time: 0 });
  const tooltipTimeoutRef = useRef(null);
  
  // Compute center from dimensions
  const center = useMemo(() => ({ 
    x: width / 2, 
    y: height / 2 
  }), [width, height]);
  
  const { turningPoints, loading, error } = useTurningPoints(artifactId, token);
  
  // Get selected orb data
  const selectedOrb = useMemo(() => {
    if (!selectedOrbId) return null;
    return orbs.find(o => o.id === selectedOrbId) || null;
  }, [selectedOrbId, orbs]);
  
  // Update callback for engine
  const handleOrbUpdate = useCallback((updatedOrbs) => {
    setOrbs(updatedOrbs);
  }, []);
  
  // Initialize motion engine when TPs change
  useEffect(() => {
    // Create engine if needed
    if (!engineRef.current) {
      engineRef.current = new MotionEngine();
    }
    
    const engine = engineRef.current;
    
    // Stop any existing animation
    engine.stop();
    
    // Skip if no TPs
    if (!turningPoints.length) {
      engine.orbs = [];
      // Use setTimeout to avoid sync setState in effect
      const timeoutId = setTimeout(() => handleOrbUpdate([]), 0);
      return () => clearTimeout(timeoutId);
    }
    
    // Initialize with turning points
    engine.initialize(turningPoints, center.x, center.y);
    
    // Start animation
    engine.start(handleOrbUpdate);
    
    // Cleanup
    return () => {
      engine.stop();
    };
  }, [turningPoints, center.x, center.y, handleOrbUpdate]);
  
  // Update engine center when dimensions change
  useEffect(() => {
    if (engineRef.current) {
      engineRef.current.center = { x: center.x, y: center.y };
    }
  }, [center.x, center.y]);
  
  // Clear tooltip timeout on unmount
  useEffect(() => {
    return () => {
      if (tooltipTimeoutRef.current) {
        clearTimeout(tooltipTimeoutRef.current);
      }
    };
  }, []);
  
  // Handle hover (desktop)
  const handleOrbHover = useCallback((orbId) => {
    setHoveredOrbId(orbId);
    if (orbId) {
      const orb = orbs.find(o => o.id === orbId);
      setTooltipOrb(orb || null);
    } else {
      setTooltipOrb(null);
    }
  }, [orbs]);
  
  // Handle click/tap
  const handleOrbClick = useCallback((orbId, isMobile = false) => {
    const now = Date.now();
    const lastTap = lastTapRef.current;
    
    if (isMobile) {
      // Mobile: first tap = tooltip, second tap = open sheet in Peek
      if (lastTap.orbId === orbId && now - lastTap.time < 400) {
        // Double tap - open bottom sheet in Peek state
        setSelectedOrbId(orbId);
        setSheetState(SHEET_STATE.PEEK);
        setTooltipOrb(null);
        lastTapRef.current = { orbId: null, time: 0 };
        // Phase 5: Mark as visited
        setVisitedOrbIds(prev => new Set([...prev, orbId]));
      } else {
        // First tap - show tooltip
        const orb = orbs.find(o => o.id === orbId);
        setTooltipOrb(orb || null);
        lastTapRef.current = { orbId, time: now };
        
        // Auto-dismiss after 1.8s
        if (tooltipTimeoutRef.current) {
          clearTimeout(tooltipTimeoutRef.current);
        }
        tooltipTimeoutRef.current = setTimeout(() => {
          setTooltipOrb(null);
          lastTapRef.current = { orbId: null, time: 0 };
        }, 1800);
      }
    } else {
      // Desktop: click = open bottom sheet in Peek state
      if (selectedOrbId === orbId) {
        // Deselect if already selected - close sheet
        setSelectedOrbId(null);
        setSheetState(SHEET_STATE.HIDDEN);
      } else {
        setSelectedOrbId(orbId);
        setSheetState(SHEET_STATE.PEEK);
        // Phase 5: Mark as visited
        setVisitedOrbIds(prev => new Set([...prev, orbId]));
      }
    }
  }, [orbs, selectedOrbId]);
  
  // Handle deselect (closes sheet)
  const handleDeselect = useCallback(() => {
    setSelectedOrbId(null);
    setSheetState(SHEET_STATE.HIDDEN);
    setHighlightedOrbIds([]);
  }, []);
  
  // Handle sheet state change
  const handleSheetStateChange = useCallback((newState) => {
    setSheetState(newState);
    if (newState === SHEET_STATE.HIDDEN) {
      setSelectedOrbId(null);
    }
  }, []);
  
  // Handle case event logging
  const logCaseEvent = useCallback(async (eventType, eventData, referenceId = null) => {
    if (!caseId || !token) return;
    
    try {
      const response = await fetch(`${API_URL}/api/events`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          case_id: caseId,
          event_type: eventType,
          event_data: eventData,
          reference_id: referenceId
        })
      });
      
      if (response.ok && onCaseEvent) {
        onCaseEvent(eventType, eventData);
      }
    } catch (err) {
      console.error('Failed to log case event:', err);
    }
  }, [caseId, token, onCaseEvent]);
  
  // Handle suggest-next satellite action
  const handleSuggestNext = useCallback(async () => {
    if (!selectedOrbId || !caseId || !artifactId || !token) return;
    
    try {
      const response = await fetch(`${API_URL}/api/engines/suggest-next`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          caseId,
          artifactId,
          currentTurningPointId: selectedOrbId,
          scope: 'active'
        })
      });
      
      if (response.ok) {
        const data = await response.json();
        // Highlight top 3 recommendations with ranks
        const topRecs = data.recommendations.slice(0, 3);
        const topIds = topRecs.map(r => r.turning_point_id);
        const ranks = {};
        topRecs.forEach((r, i) => {
          ranks[r.turning_point_id] = i + 1;
        });
        
        setHighlightedOrbIds(topIds);
        setHighlightRanks(ranks);
        
        // Auto-clear highlights after 8 seconds (Phase 5 spec)
        setTimeout(() => {
          setHighlightedOrbIds([]);
          setHighlightRanks({});
        }, 8000);
      }
    } catch (err) {
      console.error('Suggest-next failed:', err);
    }
  }, [selectedOrbId, caseId, artifactId, token]);
  
  /**
   * Handle source switching - Phase 3C core functionality
   * 
   * On source switch:
   * - Clears selection (closes sheet, removes satellites)
   * - Loads new artifact TPs (via useTurningPoints hook)
   * - Subtly highlights initial TP suggestion
   */
  const handleSourceChange = useCallback((newArtifactId, initialTpId) => {
    // Step 1: Clear current selection and close sheet (locked rule B)
    setSelectedOrbId(null);
    setSheetState(SHEET_STATE.HIDDEN);
    setTooltipOrb(null);
    setHighlightedOrbIds([]);
    
    // Step 2: Update artifact ID (triggers TP reload via useTurningPoints hook)
    setArtifactId(newArtifactId);
    
    // Step 3: Highlight initial TP suggestion after orbs load
    if (initialTpId) {
      // Delay to allow new TPs to load and render
      setTimeout(() => {
        setHighlightedOrbIds([initialTpId]);
        // Auto-clear after 5 seconds
        setTimeout(() => setHighlightedOrbIds([]), 5000);
      }, 500);
    }
    
    // Notify parent
    if (onSourceSwitch) {
      onSourceSwitch(newArtifactId, initialTpId);
    }
  }, [onSourceSwitch]);
  
  // Sync with prop changes (if parent changes artifactId externally)
  // Using a ref to track previous value to avoid direct setState in effect
  const prevArtifactIdRef = useRef(initialArtifactId);
  useEffect(() => {
    if (initialArtifactId !== prevArtifactIdRef.current) {
      prevArtifactIdRef.current = initialArtifactId;
      // Schedule state updates asynchronously
      const timeoutId = setTimeout(() => {
        setArtifactId(initialArtifactId);
        // Clear selection on external artifact change
        setSelectedOrbId(null);
        setTooltipOrb(null);
        setHighlightedOrbIds([]);
      }, 0);
      return () => clearTimeout(timeoutId);
    }
  }, [initialArtifactId]);
  
  // Empty state
  if (!artifactId) {
    return (
      <div 
        className="flex items-center justify-center bg-zinc-950 rounded-xl border border-zinc-800"
        style={{ width, height }}
        data-testid="orb-world-no-artifact"
      >
        <p className="text-zinc-500 text-sm">Select an artifact to view turning points</p>
      </div>
    );
  }
  
  // Loading state
  if (loading) {
    return (
      <div 
        className="flex items-center justify-center bg-zinc-950 rounded-xl border border-zinc-800"
        style={{ width, height }}
        data-testid="orb-world-loading"
      >
        <div className="text-center">
          <div className="w-8 h-8 border-2 border-cyan-500 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
          <p className="text-zinc-500 text-sm">Loading turning points...</p>
        </div>
      </div>
    );
  }
  
  // Error state
  if (error) {
    return (
      <div 
        className="flex items-center justify-center bg-zinc-950 rounded-xl border border-zinc-800"
        style={{ width, height }}
        data-testid="orb-world-error"
      >
        <p className="text-red-400 text-sm">Error: {error}</p>
      </div>
    );
  }
  
  // Empty TPs state
  if (!turningPoints.length) {
    return (
      <div 
        className="flex items-center justify-center bg-zinc-950 rounded-xl border border-zinc-800"
        style={{ width, height }}
        data-testid="orb-world-empty"
      >
        <div className="text-center">
          <div 
            className="w-4 h-4 bg-white rounded-full mx-auto mb-4"
            style={{ boxShadow: '0 0 12px rgba(255,255,255,0.6)' }}
          />
          <p className="text-zinc-500 text-sm">No turning points for this artifact</p>
          <p className="text-zinc-600 text-xs mt-1">Extract candidates and promote to create TPs</p>
        </div>
      </div>
    );
  }
  
  return (
    <div 
      ref={containerRef}
      className="relative orb-world-bg rounded-xl overflow-hidden"
      style={{ 
        width, 
        height,
        border: `1px solid ${BACKGROUND.border}`
      }}
      data-testid="orb-world"
      onClick={(e) => {
        // Deselect if clicking on background
        if (e.target === containerRef.current) {
          handleDeselect();
        }
      }}
    >
      {/* Source selector (top-left) */}
      {showSourceSelector && projectId && caseId && (
        <div className="absolute top-2 left-2 z-40">
          <SourceSelector
            projectId={projectId}
            caseId={caseId}
            currentArtifactId={artifactId}
            token={token}
            onSourceChange={handleSourceChange}
          />
        </div>
      )}
      
      {/* Orbital rings (subtle visual guides) */}
      {showRings && (
        <OrbitalRings 
          centerX={center.x} 
          centerY={center.y} 
          rings={RING_CONFIG} 
        />
      )}
      
      {/* Center dot (source of truth) */}
      <CenterDot x={center.x} y={center.y} />
      
      {/* Orbiting turning point orbs - Phase 5: with visual encoding */}
      <OrbRenderer 
        orbs={orbs} 
        selectedId={selectedOrbId}
        hoveredId={hoveredOrbId}
        highlightedIds={highlightedOrbIds}
        highlightRanks={highlightRanks}
        visitedIds={visitedOrbIds}
        linkedCaseIds={linkedCaseOrbIds}
        onHover={handleOrbHover}
        onClick={handleOrbClick}
      />
      
      {/* Title tooltip */}
      {tooltipOrb && !selectedOrbId && (
        <TitleTooltip orb={tooltipOrb} />
      )}
      
      {/* Action satellites (shown when TP selected) */}
      {selectedOrb && caseId && (
        <ActionSatellites
          orb={selectedOrb}
          caseId={caseId}
          artifactId={artifactId}
          token={token}
          allOrbs={orbs}
          onSuggestNext={handleSuggestNext}
          onLogEvent={logCaseEvent}
        />
      )}
      
      {/* Case token (draggable) - Phase 5: track linked orbs */}
      {caseId && (
        <CaseToken
          caseId={caseId}
          token={token}
          containerRef={containerRef}
          orbs={orbs}
          onLinkCreated={(tpId) => {
            // Phase 5: Track case-linked orbs
            setLinkedCaseOrbIds(prev => new Set([...prev, tpId]));
            logCaseEvent('case_tp_linked', { turning_point_id: tpId }, tpId);
          }}
        />
      )}
      
      {/* Bottom Sheet (Phase 4A/4B) */}
      <BottomSheet
        tp={selectedOrb?.tp}
        caseId={caseId}
        artifactId={artifactId}
        token={token}
        state={sheetState}
        onStateChange={handleSheetStateChange}
        onClose={handleDeselect}
        onApplyComplete={(result) => {
          logCaseEvent('tp_applied', { 
            turning_point_id: selectedOrb?.id,
            result_summary: result.actionable_advice?.substring(0, 100)
          });
        }}
      />
      
      {/* Stats overlay (development) - Phase 5: warm muted color */}
      <div 
        className="absolute bottom-2 left-2 text-xs z-30"
        style={{ color: 'rgba(180, 160, 130, 0.4)' }}
      >
        {orbs.length} TPs · {Object.keys(RING_CONFIG).map(r => 
          `${r}: ${orbs.filter(o => o.ring === r).length}`
        ).join(' · ')}
      </div>
    </div>
  );
}

/**
 * Demo/standalone version with mock data
 * Phase 5: Visual encoding with warm parchment theme
 * Phase 6: Semantic zoom + motion polish + sound hooks
 */
export function OrbWorldDemo({ width = 600, height = 600 }) {
  const containerRef = useRef(null);
  const engineRef = useRef(null);
  const [orbs, setOrbs] = useState([]);
  
  // Current artifact for demo source switching
  const [currentArtifactId, setCurrentArtifactId] = useState('demo-artifact-1');
  
  // Interaction state
  const [selectedOrbId, setSelectedOrbId] = useState(null);
  const [hoveredOrbId, setHoveredOrbId] = useState(null);
  const [tooltipOrb, setTooltipOrb] = useState(null);
  const [highlightedOrbIds, setHighlightedOrbIds] = useState([]);
  
  // Phase 5: Visual encoding state
  const [visitedOrbIds, setVisitedOrbIds] = useState(new Set());
  const [linkedCaseOrbIds, setLinkedCaseOrbIds] = useState(new Set());
  const [highlightRanks, setHighlightRanks] = useState({});
  
  // Bottom sheet state (Phase 4A)
  const [sheetState, setSheetState] = useState(SHEET_STATE.HIDDEN);
  
  // Phase 6: Semantic zoom
  const { level: zoomLevel, config: zoomConfig, zoomIn, zoomOut, setLevel: setZoomLevel, canZoomIn, canZoomOut } = useZoomController(ZOOM_LEVEL.EXPLORE);
  
  // Phase 6: Sound manager (muted by default)
  const { enabled: soundEnabled, toggleSound } = useSoundManager();
  
  // Mobile tap state
  const lastTapRef = useRef({ orbId: null, time: 0 });
  const tooltipTimeoutRef = useRef(null);
  
  const center = useMemo(() => ({ 
    x: width / 2, 
    y: height / 2 
  }), [width, height]);
  
  // Mock turning points for demo - memoized to avoid recreation
  // Phase 5: Include mechanism_vector for archetype encoding
  const mockTPs = useMemo(() => [
    { 
      id: 'tp-1', 
      title: 'Core Decision Point', 
      centrality_band: 'core',
      confidence_band: 'high',
      core_claim: 'The fundamental assumption that shapes all subsequent decisions.',
      mechanism_vector: ['decision analysis', 'pattern recognition'],
      conditions: ['requires data availability', 'assumes stable context'],
      signals: ['early indicator A', 'trend signal B'],
      actions: ['validate assumption', 'document rationale'],
      contraindications: ['rapid change environment', 'incomplete data']
    },
    { 
      id: 'tp-2', 
      title: 'Strategic Pivot Point', 
      centrality_band: 'core',
      confidence_band: 'medium',
      core_claim: 'A critical junction where strategy must adapt or fail.',
      mechanism_vector: ['market analysis', 'risk assessment'],
      conditions: ['competitive pressure', 'resource constraints'],
      signals: ['market shift detected', 'competitor movement'],
      actions: ['evaluate alternatives', 'prepare contingencies'],
      contraindications: ['premature commitment', 'over-reaction']
    },
    { id: 'tp-3', title: 'Primary Factor Analysis', centrality_band: 'primary', confidence_band: 'high', core_claim: 'Key factor driving main outcome.', mechanism_vector: ['structure analysis'], conditions: ['stable environment'], signals: ['factor correlation'], actions: ['deep analysis'], contraindications: ['noise sensitivity'] },
    { id: 'tp-4', title: 'Resource Allocation Node', centrality_band: 'primary', confidence_band: 'medium', core_claim: 'Determines resource distribution.', mechanism_vector: ['load optimization'], conditions: ['budget constraints'], signals: ['utilization metrics'], actions: ['reallocate'], contraindications: ['sunk cost bias'] },
    { id: 'tp-5', title: 'Risk Assessment Gate', centrality_band: 'primary', confidence_band: 'high', core_claim: 'Critical risk evaluation checkpoint.', mechanism_vector: ['signal detection', 'risk modeling'], conditions: ['data completeness'], signals: ['risk indicators'], actions: ['mitigate'], contraindications: ['over-hedging'] },
    { id: 'tp-6', title: 'Secondary Influence', centrality_band: 'secondary', confidence_band: 'medium', core_claim: 'Indirect but meaningful impact.', mechanism_vector: ['environment effects'], conditions: ['time lag'], signals: ['delayed response'], actions: ['monitor'], contraindications: ['false attribution'] },
    { id: 'tp-7', title: 'Feedback Loop Entry', centrality_band: 'secondary', confidence_band: 'low', core_claim: 'Entry point for feedback mechanisms.', mechanism_vector: ['behavior dynamics'], conditions: ['measurement capability'], signals: ['feedback intensity'], actions: ['tune response'], contraindications: ['oscillation risk'] },
    { id: 'tp-8', title: 'Temporal Anchor', centrality_band: 'secondary', confidence_band: 'medium', core_claim: 'Time-dependent decision point.', mechanism_vector: ['signal timing'], conditions: ['timeline pressure'], signals: ['deadline proximity'], actions: ['time-box'], contraindications: ['rushing'] },
    { id: 'tp-9', title: 'Integration Point', centrality_band: 'secondary', confidence_band: 'high', core_claim: 'Where multiple streams converge.', mechanism_vector: ['structure synthesis'], conditions: ['alignment'], signals: ['convergence indicator'], actions: ['integrate'], contraindications: ['forced fit'] },
    { id: 'tp-10', title: 'Edge Consideration A', centrality_band: 'edge', confidence_band: 'low', core_claim: 'Peripheral factor to monitor.', mechanism_vector: ['environment scan'], conditions: ['low priority'], signals: ['weak signal'], actions: ['log'], contraindications: ['distraction'] },
    { id: 'tp-11', title: 'Edge Consideration B', centrality_band: 'edge', confidence_band: 'low', core_claim: 'Another peripheral consideration.', mechanism_vector: ['behavior boundary'], conditions: ['context dependent'], signals: ['edge case'], actions: ['note'], contraindications: ['over-analysis'] },
    { id: 'tp-12', title: 'Boundary Condition', centrality_band: 'edge', confidence_band: 'medium', core_claim: 'Defines operational limits.', mechanism_vector: ['load constraint mapping'], conditions: ['boundary testing'], signals: ['limit approach'], actions: ['set guardrails'], contraindications: ['false limits'] },
  ], []);
  
  // Get selected orb
  const selectedOrb = useMemo(() => {
    if (!selectedOrbId) return null;
    return orbs.find(o => o.id === selectedOrbId) || null;
  }, [selectedOrbId, orbs]);
  
  // Update callback
  const handleOrbUpdate = useCallback((updatedOrbs) => {
    setOrbs(updatedOrbs);
  }, []);
  
  useEffect(() => {
    const engine = new MotionEngine();
    engineRef.current = engine;
    
    engine.initialize(mockTPs, center.x, center.y);
    engine.start(handleOrbUpdate);
    
    return () => {
      engine.stop();
    };
  }, [center.x, center.y, mockTPs, handleOrbUpdate]);
  
  // Cleanup tooltip timeout
  useEffect(() => {
    return () => {
      if (tooltipTimeoutRef.current) {
        clearTimeout(tooltipTimeoutRef.current);
      }
    };
  }, []);
  
  // Handle hover
  const handleOrbHover = useCallback((orbId) => {
    setHoveredOrbId(orbId);
    if (orbId && !selectedOrbId) {
      const orb = orbs.find(o => o.id === orbId);
      setTooltipOrb(orb || null);
    } else if (!orbId) {
      setTooltipOrb(null);
    }
  }, [orbs, selectedOrbId]);
  
  // Handle click/tap - Phase 6: Block interactions at L0
  const handleOrbClick = useCallback((orbId, isMobile = false) => {
    // Phase 6: At Overview level (L0), orbs are non-interactive
    if (zoomLevel === ZOOM_LEVEL.OVERVIEW) {
      return;
    }
    
    const now = Date.now();
    const lastTap = lastTapRef.current;
    
    if (isMobile) {
      if (lastTap.orbId === orbId && now - lastTap.time < 400) {
        // Double tap - open sheet in Peek
        setSelectedOrbId(orbId);
        setSheetState(SHEET_STATE.PEEK);
        setTooltipOrb(null);
        lastTapRef.current = { orbId: null, time: 0 };
        // Phase 5: Mark as visited
        setVisitedOrbIds(prev => new Set([...prev, orbId]));
      } else {
        const orb = orbs.find(o => o.id === orbId);
        setTooltipOrb(orb || null);
        lastTapRef.current = { orbId, time: now };
        
        if (tooltipTimeoutRef.current) {
          clearTimeout(tooltipTimeoutRef.current);
        }
        tooltipTimeoutRef.current = setTimeout(() => {
          setTooltipOrb(null);
          lastTapRef.current = { orbId: null, time: 0 };
        }, 1800);
      }
    } else {
      // Desktop: click opens sheet in Peek
      if (selectedOrbId === orbId) {
        setSelectedOrbId(null);
        setSheetState(SHEET_STATE.HIDDEN);
        // Phase 6: Sound on deselect
        soundManager.onDeselect();
        // Phase 6: Zoom back to explore on deselect
        if (zoomLevel >= ZOOM_LEVEL.INSPECT) {
          setZoomLevel(ZOOM_LEVEL.EXPLORE);
        }
      } else {
        setSelectedOrbId(orbId);
        setSheetState(SHEET_STATE.PEEK);
        setTooltipOrb(null);
        // Phase 5: Mark as visited
        setVisitedOrbIds(prev => new Set([...prev, orbId]));
        // Phase 6: Sound on select
        soundManager.onSelect();
        // Phase 6: Auto zoom to inspect on selection
        if (zoomLevel < ZOOM_LEVEL.INSPECT) {
          setZoomLevel(ZOOM_LEVEL.INSPECT);
        }
      }
    }
  }, [orbs, selectedOrbId, zoomLevel, setZoomLevel, setSelectedOrbId, setSheetState, setTooltipOrb, setVisitedOrbIds]);
  
  // Handle deselect (closes sheet)
  const handleDeselect = useCallback(() => {
    setSelectedOrbId(null);
    setSheetState(SHEET_STATE.HIDDEN);
    setHighlightedOrbIds([]);
    // Phase 6: Sound on deselect
    soundManager.onDeselect();
    // Phase 6: Zoom back to explore
    if (zoomLevel >= ZOOM_LEVEL.INSPECT) {
      setZoomLevel(ZOOM_LEVEL.EXPLORE);
    }
  }, [zoomLevel, setZoomLevel]);
  
  // Handle sheet state change - Phase 6: coordinate with zoom
  const handleSheetStateChange = useCallback((newState) => {
    setSheetState(newState);
    if (newState === SHEET_STATE.HIDDEN) {
      setSelectedOrbId(null);
      if (zoomLevel >= ZOOM_LEVEL.INSPECT) {
        setZoomLevel(ZOOM_LEVEL.EXPLORE);
      }
    } else if (newState === SHEET_STATE.EXPANDED) {
      // Phase 6: Zoom to focus when sheet expands
      setZoomLevel(ZOOM_LEVEL.FOCUS);
    }
  }, [zoomLevel, setZoomLevel]);
  
  // Mock suggest-next for demo - Phase 5: with rank badges
  const handleSuggestNext = useCallback(() => {
    // Randomly highlight 3 orbs for demo
    const available = orbs.filter(o => o.id !== selectedOrbId);
    const shuffled = [...available].sort(() => Math.random() - 0.5);
    const top3 = shuffled.slice(0, 3);
    const top3Ids = top3.map(o => o.id);
    const ranks = {};
    top3.forEach((o, i) => {
      ranks[o.id] = i + 1;
    });
    
    setHighlightedOrbIds(top3Ids);
    setHighlightRanks(ranks);
    
    // Auto-clear after 8 seconds (Phase 5 spec)
    setTimeout(() => {
      setHighlightedOrbIds([]);
      setHighlightRanks({});
    }, 8000);
  }, [orbs, selectedOrbId]);
  
  // Demo source switch handler
  const handleDemoSourceChange = useCallback((newArtifactId, initialTpId) => {
    // Clear selection and close sheet (locked rule B)
    setSelectedOrbId(null);
    setSheetState(SHEET_STATE.HIDDEN);
    setTooltipOrb(null);
    setHighlightedOrbIds([]);
    
    // Update artifact
    setCurrentArtifactId(newArtifactId);
    
    // Phase 6: Sound on source switch
    soundManager.onSourceSwitch();
    // Reset zoom to explore
    setZoomLevel(ZOOM_LEVEL.EXPLORE);
    
    // In demo, simulate initial TP highlight (random orb)
    setTimeout(() => {
      if (orbs.length > 0) {
        const randomOrb = orbs[Math.floor(Math.random() * Math.min(orbs.length, 3))];
        if (randomOrb) {
          setHighlightedOrbIds([randomOrb.id]);
          setTimeout(() => setHighlightedOrbIds([]), 5000);
        }
      }
    }, 500);
  }, [orbs, setZoomLevel]);
  
  // Phase 6: Handle wheel zoom (desktop) - with sheet coordination
  const handleWheel = useCallback((e) => {
    // Prevent page scroll
    e.preventDefault();
    
    // Zoom in on scroll up (negative deltaY), out on scroll down
    if (e.deltaY < -30 && canZoomIn) {
      zoomIn();
    } else if (e.deltaY > 30 && canZoomOut) {
      // Zoom out - if going to overview, close sheet
      const nextLevel = zoomLevel - 1;
      if (nextLevel === ZOOM_LEVEL.OVERVIEW && selectedOrbId) {
        setSelectedOrbId(null);
        setSheetState(SHEET_STATE.HIDDEN);
      }
      zoomOut();
    }
  }, [canZoomIn, canZoomOut, zoomIn, zoomOut, zoomLevel, selectedOrbId]);
  
  // Phase 6: Handle pinch zoom (mobile) - track touch distance
  const touchStartRef = useRef({ distance: 0 });
  
  const getTouchDistance = (touches) => {
    if (touches.length < 2) return 0;
    const dx = touches[0].clientX - touches[1].clientX;
    const dy = touches[0].clientY - touches[1].clientY;
    return Math.sqrt(dx * dx + dy * dy);
  };
  
  const handleTouchStart = useCallback((e) => {
    if (e.touches.length === 2) {
      touchStartRef.current.distance = getTouchDistance(e.touches);
    }
  }, []);
  
  const handleTouchMove = useCallback((e) => {
    if (e.touches.length === 2) {
      const currentDistance = getTouchDistance(e.touches);
      const startDistance = touchStartRef.current.distance;
      
      if (startDistance > 0) {
        const ratio = currentDistance / startDistance;
        
        // Pinch out = zoom in, pinch in = zoom out
        if (ratio > 1.3 && canZoomIn) {
          zoomIn();
          touchStartRef.current.distance = currentDistance;
        } else if (ratio < 0.7 && canZoomOut) {
          // Zoom out - if going to overview, close sheet
          const nextLevel = zoomLevel - 1;
          if (nextLevel === ZOOM_LEVEL.OVERVIEW && selectedOrbId) {
            setSelectedOrbId(null);
            setSheetState(SHEET_STATE.HIDDEN);
          }
          zoomOut();
          touchStartRef.current.distance = currentDistance;
        }
      }
    }
  }, [canZoomIn, canZoomOut, zoomIn, zoomOut, zoomLevel, selectedOrbId]);
  
  return (
    <div 
      ref={containerRef}
      className="relative orb-world-bg rounded-xl overflow-hidden"
      style={{ 
        width, 
        height,
        border: `1px solid ${BACKGROUND.border}`,
        transition: `all ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.gentle}`
      }}
      data-testid="orb-world-demo"
      data-zoom-level={zoomLevel}
      onClick={(e) => {
        if (e.target === containerRef.current) {
          handleDeselect();
        }
      }}
      onWheel={handleWheel}
      onTouchStart={handleTouchStart}
      onTouchMove={handleTouchMove}
    >
      {/* Phase 6: Zoom level indicator + sound toggle - high z-index */}
      <div className="absolute top-2 right-2 z-[60] flex items-center gap-2">
        <div 
          className="px-2 py-1 rounded text-xs"
          style={{ 
            backgroundColor: 'rgba(30, 28, 24, 0.8)',
            color: 'rgba(200, 180, 150, 0.7)'
          }}
        >
          L{zoomLevel}
        </div>
        <button
          onClick={toggleSound}
          className="w-6 h-6 flex items-center justify-center rounded"
          style={{ 
            backgroundColor: 'rgba(30, 28, 24, 0.8)',
            color: soundEnabled ? 'rgba(200, 180, 150, 0.9)' : 'rgba(200, 180, 150, 0.3)'
          }}
          title={soundEnabled ? 'Sound On' : 'Sound Off (default)'}
        >
          {soundEnabled ? '🔊' : '🔇'}
        </button>
      </div>
      
      {/* Demo source selector */}
      <div className="absolute top-2 left-2 z-40">
        <SourceSelector
          projectId="demo-project"
          caseId="demo-case"
          currentArtifactId={currentArtifactId}
          token={null}
          onSourceChange={handleDemoSourceChange}
          isDemo={true}
        />
      </div>
      
      <OrbitalRings centerX={center.x} centerY={center.y} rings={RING_CONFIG} zoomLevel={zoomLevel} />
      <CenterDot x={center.x} y={center.y} zoomLevel={zoomLevel} />
      <OrbRenderer 
        orbs={orbs} 
        selectedId={selectedOrbId}
        hoveredId={hoveredOrbId}
        highlightedIds={highlightedOrbIds}
        highlightRanks={highlightRanks}
        visitedIds={visitedOrbIds}
        linkedCaseIds={linkedCaseOrbIds}
        zoomLevel={zoomLevel}
        onHover={handleOrbHover}
        onClick={handleOrbClick}
      />
      
      {/* Title tooltip - Phase 6: respect zoom config */}
      {tooltipOrb && !selectedOrbId && zoomConfig.showTitles !== false && zoomLevel > ZOOM_LEVEL.OVERVIEW && (
        <TitleTooltip orb={tooltipOrb} />
      )}
      
      {/* Demo satellites (no API wiring) - hide at overview */}
      {selectedOrb && zoomLevel > ZOOM_LEVEL.OVERVIEW && (
        <ActionSatellites
          orb={selectedOrb}
          caseId="demo-case"
          artifactId="demo-artifact"
          token={null}
          allOrbs={orbs}
          onSuggestNext={handleSuggestNext}
          onLogEvent={() => {}}
          isDemo={true}
        />
      )}
      
      {/* Demo case token - Phase 5: Track linked orbs, Phase 6: hide at overview */}
      {zoomLevel > ZOOM_LEVEL.OVERVIEW && (
        <CaseToken
          caseId="demo-case"
          token={null}
          containerRef={containerRef}
          orbs={orbs}
          onLinkCreated={(tpId) => {
            setLinkedCaseOrbIds(prev => new Set([...prev, tpId]));
            // Phase 6: Sound on link
            soundManager.onLink();
          }}
          isDemo={true}
        />
      )}
      
      {/* Bottom Sheet (Phase 4A/4B) - Phase 6: respect zoom config */}
      {zoomConfig.sheetAllowed && (
        <BottomSheet
          tp={selectedOrb?.tp}
          caseId="demo-case"
          artifactId={currentArtifactId}
          token={null}
          state={sheetState}
          onStateChange={handleSheetStateChange}
          onClose={handleDeselect}
          onApplyComplete={() => {
            // Phase 6: Sound on apply
            soundManager.onApply();
          }}
          onExpandComplete={() => {
            // Phase 6: Sound on expand
            soundManager.onExpand();
          }}
          isDemo={true}
        />
      )}
      
      {/* Phase 6: Zoom stats overlay */}
      <div 
        className="absolute bottom-2 left-2 text-xs z-30"
        style={{ color: 'rgba(180, 160, 130, 0.4)' }}
      >
        Demo · {orbs.length} TPs · Zoom L{zoomLevel} ({zoomConfig.name})
      </div>
    </div>
  );
}

export default OrbWorld;
