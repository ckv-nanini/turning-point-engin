/**
 * OrbWorld - Main container for the orbital visualization
 * 
 * Phase 3A: Motion & Rendering ONLY
 * - World container
 * - Center source-of-truth dot
 * - Turning Point orbs in 4 orbital rings
 * - Deterministic orbital motion
 * 
 * NOT implemented (future phases):
 * - hover / click / selection
 * - overlays
 * - case token
 * - satellites
 * - API writes
 */
import React, { useEffect, useState, useRef, useMemo, useCallback } from 'react';
import { MotionEngine, RING_CONFIG } from './MotionEngine';
import { OrbRenderer, CenterDot, OrbitalRings } from './OrbRenderer';

const API_URL = process.env.REACT_APP_BACKEND_URL;

/**
 * Hook to load canonical turning points for an artifact
 */
function useTurningPoints(artifactId, token) {
  const [state, setState] = useState({
    turningPoints: [],
    loading: !artifactId || !token ? false : true,
    error: null
  });
  
  useEffect(() => {
    // Skip if no artifact or token
    if (!artifactId || !token) {
      return;
    }
    
    let cancelled = false;
    setState(prev => ({ ...prev, loading: true, error: null }));
    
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
        setState({ turningPoints: artifactTPs, loading: false, error: null });
      })
      .catch(err => {
        if (cancelled) return;
        console.error('Error loading turning points:', err);
        setState({ turningPoints: [], loading: false, error: err.message });
      });
    
    return () => {
      cancelled = true;
    };
  }, [artifactId, token]);
  
  return state;
}

/**
 * OrbWorld Component
 */
export function OrbWorld({ 
  artifactId, 
  token,
  width = 600,
  height = 600,
  showRings = true 
}) {
  const containerRef = useRef(null);
  const engineRef = useRef(null);
  const [orbs, setOrbs] = useState([]);
  
  // Compute center from dimensions
  const center = useMemo(() => ({ 
    x: width / 2, 
    y: height / 2 
  }), [width, height]);
  
  const { turningPoints, loading, error } = useTurningPoints(artifactId, token);
  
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
      setOrbs([]);
      return;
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
      className="relative bg-zinc-950 rounded-xl border border-zinc-800 overflow-hidden"
      style={{ width, height }}
      data-testid="orb-world"
    >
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
      
      {/* Orbiting turning point orbs */}
      <OrbRenderer orbs={orbs} />
      
      {/* Stats overlay (development) */}
      <div className="absolute bottom-2 left-2 text-xs text-zinc-600">
        {orbs.length} TPs · {Object.keys(RING_CONFIG).map(r => 
          `${r}: ${orbs.filter(o => o.ring === r).length}`
        ).join(' · ')}
      </div>
    </div>
  );
}

/**
 * Demo/standalone version with mock data
 */
export function OrbWorldDemo({ width = 600, height = 600 }) {
  const engineRef = useRef(null);
  const [orbs, setOrbs] = useState([]);
  
  const center = useMemo(() => ({ 
    x: width / 2, 
    y: height / 2 
  }), [width, height]);
  
  // Mock turning points for demo - memoized to avoid recreation
  const mockTPs = useMemo(() => [
    { id: 'tp-1', title: 'Core TP 1', centrality_band: 'core' },
    { id: 'tp-2', title: 'Core TP 2', centrality_band: 'core' },
    { id: 'tp-3', title: 'Primary TP 1', centrality_band: 'primary' },
    { id: 'tp-4', title: 'Primary TP 2', centrality_band: 'primary' },
    { id: 'tp-5', title: 'Primary TP 3', centrality_band: 'primary' },
    { id: 'tp-6', title: 'Secondary TP 1', centrality_band: 'secondary' },
    { id: 'tp-7', title: 'Secondary TP 2', centrality_band: 'secondary' },
    { id: 'tp-8', title: 'Secondary TP 3', centrality_band: 'secondary' },
    { id: 'tp-9', title: 'Secondary TP 4', centrality_band: 'secondary' },
    { id: 'tp-10', title: 'Edge TP 1', centrality_band: 'edge' },
    { id: 'tp-11', title: 'Edge TP 2', centrality_band: 'edge' },
    { id: 'tp-12', title: 'Edge TP 3', centrality_band: 'edge' },
  ], []);
  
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
  
  return (
    <div 
      className="relative bg-zinc-950 rounded-xl border border-zinc-800 overflow-hidden"
      style={{ width, height }}
      data-testid="orb-world-demo"
    >
      <OrbitalRings centerX={center.x} centerY={center.y} rings={RING_CONFIG} />
      <CenterDot x={center.x} y={center.y} />
      <OrbRenderer orbs={orbs} />
      
      <div className="absolute bottom-2 left-2 text-xs text-zinc-600">
        Demo Mode · {orbs.length} TPs
      </div>
    </div>
  );
}

export default OrbWorld;
