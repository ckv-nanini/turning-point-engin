/**
 * CaseToken - Draggable case token for linking to TPs
 * 
 * Phase 3C: 
 * - Renders a draggable Case token fixed near bottom
 * - Drag-drop onto a TP creates Case→TP link
 * - Prevents duplicate links
 * - Logs case_event: case_tp_linked
 */
import React, { useState, useRef, useCallback, useEffect } from 'react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

export function CaseToken({ 
  caseId, 
  token, 
  containerRef, 
  orbs,
  onLinkCreated,
  isDemo = false
}) {
  const [isDragging, setIsDragging] = useState(false);
  const [dragPosition, setDragPosition] = useState(null);
  const [linkedTpIds, setLinkedTpIds] = useState(new Set());
  const [showFeedback, setShowFeedback] = useState(null);
  const tokenRef = useRef(null);
  
  // Default position (bottom center)
  const defaultPosition = { x: 300, y: 550 };
  
  // Check if dragging over an orb
  const findOrbUnderPoint = useCallback((x, y) => {
    console.log('[CaseToken] Checking point:', x, y);
    console.log('[CaseToken] Orbs count:', orbs.length);
    for (const orb of orbs) {
      const dx = x - orb.position.x;
      const dy = y - orb.position.y;
      const distance = Math.sqrt(dx * dx + dy * dy);
      console.log(`[CaseToken] Orb ${orb.id} at (${orb.position.x.toFixed(0)}, ${orb.position.y.toFixed(0)}), distance: ${distance.toFixed(0)}`);
      if (distance < 40) { // Hit radius (larger for easier targeting)
        return orb;
      }
    }
    return null;
  }, [orbs]);
  
  // Create thread link
  const createLink = useCallback(async (tpId) => {
    if (linkedTpIds.has(tpId)) {
      setShowFeedback({ type: 'duplicate', tpId });
      setTimeout(() => setShowFeedback(null), 1500);
      return;
    }
    
    if (isDemo) {
      // Demo mode - just update local state
      setLinkedTpIds(prev => new Set([...prev, tpId]));
      setShowFeedback({ type: 'success', tpId });
      setTimeout(() => setShowFeedback(null), 1500);
      if (onLinkCreated) onLinkCreated(tpId);
      return;
    }
    
    if (!token) {
      setShowFeedback({ type: 'error', message: 'Setup Required: No auth token' });
      setTimeout(() => setShowFeedback(null), 2000);
      return;
    }
    
    try {
      // Create tp_thread (Case→TP link)
      const response = await fetch(`${API_URL}/api/threads`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          case_id: caseId,
          turning_point_id: tpId
        })
      });
      
      if (response.ok) {
        setLinkedTpIds(prev => new Set([...prev, tpId]));
        setShowFeedback({ type: 'success', tpId });
        if (onLinkCreated) onLinkCreated(tpId);
      } else {
        const error = await response.json();
        setShowFeedback({ type: 'error', message: error.detail || 'Failed to create link' });
      }
    } catch (err) {
      setShowFeedback({ type: 'error', message: 'Network error' });
    }
    
    setTimeout(() => setShowFeedback(null), 1500);
  }, [caseId, token, linkedTpIds, onLinkCreated, isDemo]);
  
  // Mouse/touch handlers
  const handleDragStart = useCallback((e) => {
    e.preventDefault();
    console.log('[CaseToken] Drag started');
    setIsDragging(true);
    
    const clientX = e.clientX || e.touches?.[0]?.clientX;
    const clientY = e.clientY || e.touches?.[0]?.clientY;
    
    if (containerRef?.current) {
      const rect = containerRef.current.getBoundingClientRect();
      const pos = {
        x: clientX - rect.left,
        y: clientY - rect.top
      };
      console.log('[CaseToken] Drag position:', pos);
      setDragPosition(pos);
    }
  }, [containerRef]);
  
  const handleDragMove = useCallback((e) => {
    if (!isDragging || !containerRef?.current) return;
    
    const clientX = e.clientX || e.touches?.[0]?.clientX;
    const clientY = e.clientY || e.touches?.[0]?.clientY;
    
    const rect = containerRef.current.getBoundingClientRect();
    setDragPosition({
      x: clientX - rect.left,
      y: clientY - rect.top
    });
  }, [isDragging, containerRef]);
  
  const handleDragEnd = useCallback(() => {
    console.log('[CaseToken] Drag end, isDragging:', isDragging, 'dragPosition:', dragPosition);
    if (!isDragging) return;
    
    if (dragPosition) {
      // Check if dropped on an orb
      const orb = findOrbUnderPoint(dragPosition.x, dragPosition.y);
      console.log('[CaseToken] Found orb:', orb?.id);
      if (orb) {
        createLink(orb.id);
      }
    }
    
    setIsDragging(false);
    setDragPosition(null);
  }, [isDragging, dragPosition, findOrbUnderPoint, createLink]);
  
  // Add global mouse/touch listeners when dragging
  useEffect(() => {
    if (isDragging) {
      window.addEventListener('mousemove', handleDragMove);
      window.addEventListener('mouseup', handleDragEnd);
      window.addEventListener('touchmove', handleDragMove);
      window.addEventListener('touchend', handleDragEnd);
      
      return () => {
        window.removeEventListener('mousemove', handleDragMove);
        window.removeEventListener('mouseup', handleDragEnd);
        window.removeEventListener('touchmove', handleDragMove);
        window.removeEventListener('touchend', handleDragEnd);
      };
    }
  }, [isDragging, handleDragMove, handleDragEnd]);
  
  // Render position
  const position = dragPosition || defaultPosition;
  
  // Find hovered orb during drag
  const hoveredOrb = isDragging ? findOrbUnderPoint(position.x, position.y) : null;
  
  return (
    <>
      {/* Main token */}
      <div
        ref={tokenRef}
        className={`absolute cursor-grab select-none transition-transform ${
          isDragging ? 'cursor-grabbing scale-110' : 'hover:scale-105'
        }`}
        style={{
          left: position.x - 24,
          top: position.y - 24,
          zIndex: isDragging ? 100 : 25,
        }}
        onMouseDown={handleDragStart}
        onTouchStart={handleDragStart}
        data-testid="case-token"
      >
        <div 
          className={`w-12 h-12 rounded-full flex items-center justify-center ${
            isDragging 
              ? 'bg-amber-500 shadow-lg shadow-amber-500/50' 
              : 'bg-amber-600 hover:bg-amber-500'
          }`}
          style={{
            boxShadow: isDragging 
              ? '0 0 20px rgba(245, 158, 11, 0.6), 0 0 40px rgba(245, 158, 11, 0.3)'
              : '0 0 12px rgba(245, 158, 11, 0.4)'
          }}
        >
          <svg className="w-6 h-6 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
          </svg>
        </div>
        
        {/* Label */}
        {!isDragging && (
          <div className="absolute -bottom-5 left-1/2 -translate-x-1/2 text-xs text-zinc-500 whitespace-nowrap">
            {isDemo ? 'Demo' : 'Case'}
          </div>
        )}
      </div>
      
      {/* Drag line */}
      {isDragging && (
        <svg
          className="absolute inset-0 pointer-events-none"
          style={{ zIndex: 99 }}
        >
          <line
            x1={defaultPosition.x}
            y1={defaultPosition.y}
            x2={position.x}
            y2={position.y}
            stroke="rgba(245, 158, 11, 0.5)"
            strokeWidth="2"
            strokeDasharray="4 4"
          />
        </svg>
      )}
      
      {/* Hover indicator on orb */}
      {hoveredOrb && (
        <div
          className="absolute pointer-events-none"
          style={{
            left: hoveredOrb.position.x - 20,
            top: hoveredOrb.position.y - 20,
            width: 40,
            height: 40,
            border: linkedTpIds.has(hoveredOrb.id) 
              ? '2px dashed #ef4444' 
              : '2px dashed #fbbf24',
            borderRadius: '50%',
            zIndex: 98
          }}
        />
      )}
      
      {/* Feedback message */}
      {showFeedback && (
        <div
          className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-50"
        >
          <div className={`px-4 py-2 rounded-lg text-sm font-medium shadow-lg ${
            showFeedback.type === 'success' 
              ? 'bg-emerald-900/90 text-emerald-200'
              : showFeedback.type === 'duplicate'
              ? 'bg-amber-900/90 text-amber-200'
              : 'bg-red-900/90 text-red-200'
          }`}>
            {showFeedback.type === 'success' && '✓ Linked to TP'}
            {showFeedback.type === 'duplicate' && '⚠ Already linked'}
            {showFeedback.type === 'error' && (showFeedback.message || 'Error')}
          </div>
        </div>
      )}
    </>
  );
}

export default CaseToken;
