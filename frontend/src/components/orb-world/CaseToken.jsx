/**
 * CaseToken - Draggable case token for linking to TPs
 * 
 * Phase 3C: 
 * - Renders a draggable Case token fixed near bottom
 * - Drag-drop onto a TP creates Case→TP link
 * - Prevents duplicate links
 * - Logs case_event: case_tp_linked
 * 
 * Phase 5: Visual update
 * - Neutral fill with case accent outline
 */
import React, { useState, useRef, useCallback, useEffect } from 'react';
import { CASE_ACCENT, BACKGROUND } from './theme';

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
    for (const orb of orbs) {
      const dx = x - orb.position.x;
      const dy = y - orb.position.y;
      const distance = Math.sqrt(dx * dx + dy * dy);
      if (distance < 80) { // Hit radius - larger for moving orbs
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
    setIsDragging(true);
    
    const clientX = e.clientX || e.touches?.[0]?.clientX;
    const clientY = e.clientY || e.touches?.[0]?.clientY;
    
    if (containerRef?.current) {
      const rect = containerRef.current.getBoundingClientRect();
      setDragPosition({
        x: clientX - rect.left,
        y: clientY - rect.top
      });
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
    if (!isDragging) return;
    
    if (dragPosition) {
      // Check if dropped on an orb
      const orb = findOrbUnderPoint(dragPosition.x, dragPosition.y);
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
  
  // Get linked TPs set for external use
  const getLinkedTpIds = () => linkedTpIds;
  
  return (
    <>
      {/* Main token - Phase 5: Neutral fill with accent outline */}
      <div
        ref={tokenRef}
        className={`absolute cursor-grab select-none transition-transform ${
          isDragging ? 'cursor-grabbing scale-110' : 'hover:scale-105'
        }`}
        style={{
          left: position.x - 22,
          top: position.y - 22,
          zIndex: isDragging ? 100 : 25,
        }}
        onMouseDown={handleDragStart}
        onTouchStart={handleDragStart}
        data-testid="case-token"
        data-linked-count={linkedTpIds.size}
      >
        <div 
          className="w-11 h-11 rounded-lg flex items-center justify-center"
          style={{
            backgroundColor: isDragging ? '#3d3930' : '#2d2a24',
            border: `2px solid ${isDragging ? CASE_ACCENT.color : CASE_ACCENT.tokenOutline}`,
            boxShadow: isDragging 
              ? `0 0 16px ${CASE_ACCENT.color}, 0 4px 12px rgba(0,0,0,0.3)`
              : `0 2px 8px rgba(0,0,0,0.2)`,
            transition: 'all 0.2s ease'
          }}
        >
          <svg 
            className="w-5 h-5" 
            fill="none" 
            viewBox="0 0 24 24" 
            stroke="currentColor"
            style={{ color: CASE_ACCENT.color }}
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
          </svg>
        </div>
        
        {/* Label */}
        {!isDragging && (
          <div 
            className="absolute -bottom-5 left-1/2 -translate-x-1/2 text-xs whitespace-nowrap"
            style={{ color: 'rgba(180, 160, 130, 0.6)' }}
          >
            {isDemo ? 'Demo' : 'Case'}
          </div>
        )}
        
        {/* Link count badge */}
        {linkedTpIds.size > 0 && !isDragging && (
          <div
            className="absolute -top-1 -right-1 w-4 h-4 rounded-full flex items-center justify-center text-xs"
            style={{
              backgroundColor: CASE_ACCENT.color,
              color: '#1a1612'
            }}
          >
            {linkedTpIds.size}
          </div>
        )}
      </div>
      
      {/* Drag line - Phase 5: Case accent color */}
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
            stroke={CASE_ACCENT.color}
            strokeWidth={CASE_ACCENT.linkWidth}
            strokeDasharray="6 4"
            strokeOpacity="0.6"
          />
        </svg>
      )}
      
      {/* Hover indicator on orb */}
      {hoveredOrb && (
        <div
          className="absolute pointer-events-none rounded-full"
          style={{
            left: hoveredOrb.position.x - 20,
            top: hoveredOrb.position.y - 20,
            width: 40,
            height: 40,
            border: linkedTpIds.has(hoveredOrb.id) 
              ? '2px dashed rgba(180, 100, 80, 0.6)' 
              : `2px dashed ${CASE_ACCENT.color}`,
            zIndex: 98
          }}
        />
      )}
      
      {/* Feedback message - Phase 5: Neutral styling */}
      {showFeedback && (
        <div
          className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-50"
        >
          <div 
            className="px-4 py-2 rounded-lg text-sm font-medium shadow-lg"
            style={{
              backgroundColor: showFeedback.type === 'success' 
                ? 'rgba(130, 150, 120, 0.9)'
                : showFeedback.type === 'duplicate'
                ? 'rgba(180, 150, 90, 0.9)'
                : 'rgba(150, 100, 90, 0.9)',
              color: '#1a1612'
            }}
          >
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
