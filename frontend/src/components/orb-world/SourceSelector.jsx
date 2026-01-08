/**
 * SourceSelector - Dropdown for switching between artifacts (sources)
 * 
 * Phase 3C: Source switching mechanics
 * 
 * On source switch:
 * - Clears selection and satellites
 * - Closes TP overlay
 * - Loads new artifact TPs
 * - Sets case.active_artifact_id
 * - Calls Initial TP Selector engine
 * - Highlights primary suggestion
 * - Logs case_event: source_switched
 */
import React, { useState, useEffect, useCallback } from 'react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

/**
 * Hook to fetch available artifacts for a project
 */
function useArtifacts(projectId, token) {
  const [state, setState] = useState({
    artifacts: [],
    loading: false,
    error: null
  });
  
  useEffect(() => {
    if (!projectId || !token) {
      // Use timeout to avoid sync setState in effect
      const timeoutId = setTimeout(() => setState({ artifacts: [], loading: false, error: null }), 0);
      return () => clearTimeout(timeoutId);
    }
    
    let cancelled = false;
    
    // Start loading asynchronously
    const loadArtifacts = async () => {
      try {
        const res = await fetch(`${API_URL}/api/artifacts`, {
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        });
        
        if (!res.ok) throw new Error('Failed to fetch artifacts');
        const data = await res.json();
        
        if (cancelled) return;
        // Filter to project artifacts
        const projectArtifacts = data.filter(a => a.project_id === projectId);
        setState({ artifacts: projectArtifacts, loading: false, error: null });
      } catch (err) {
        if (cancelled) return;
        console.error('Error loading artifacts:', err);
        setState({ artifacts: [], loading: false, error: err.message });
      }
    };
    
    setState(prev => ({ ...prev, loading: true }));
    loadArtifacts();
    
    return () => {
      cancelled = true;
    };
  }, [projectId, token]);
  
  return state;
}

export function SourceSelector({
  projectId,
  caseId,
  currentArtifactId,
  token,
  onSourceChange,
  disabled = false,
  isDemo = false
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [feedback, setFeedback] = useState(null);
  
  // Fetch artifacts (only in non-demo mode)
  const { artifacts, loading, error } = useArtifacts(
    isDemo ? null : projectId, 
    isDemo ? null : token
  );
  
  // Mock artifacts for demo mode
  const demoArtifacts = [
    { id: 'demo-artifact-1', name: 'Strategic Analysis Q4.pdf', file_type: 'pdf' },
    { id: 'demo-artifact-2', name: 'Market Research 2025.docx', file_type: 'docx' },
    { id: 'demo-artifact-3', name: 'Interview Transcript - CEO.txt', file_type: 'txt' },
  ];
  
  const displayArtifacts = isDemo ? demoArtifacts : artifacts;
  const currentArtifact = displayArtifacts.find(a => a.id === currentArtifactId);
  
  /**
   * Handle source switch - the core Phase 3C functionality
   */
  const handleSourceSwitch = useCallback(async (newArtifactId) => {
    if (newArtifactId === currentArtifactId) {
      setIsOpen(false);
      return;
    }
    
    setSwitching(true);
    setIsOpen(false);
    
    // Demo mode - just notify parent
    if (isDemo) {
      if (onSourceChange) {
        onSourceChange(newArtifactId, null); // null = no initial TP suggestion in demo
      }
      setSwitching(false);
      setFeedback({ type: 'success', message: 'Source switched (Demo)' });
      setTimeout(() => setFeedback(null), 1500);
      return;
    }
    
    // Require token for real API calls
    if (!token) {
      setFeedback({ type: 'error', message: 'Setup Required: No auth token' });
      setTimeout(() => setFeedback(null), 2000);
      setSwitching(false);
      return;
    }
    
    try {
      // Step 1: Update case.active_artifact_id
      const updateResponse = await fetch(`${API_URL}/api/cases/${caseId}`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          active_artifact_id: newArtifactId
        })
      });
      
      if (!updateResponse.ok) {
        throw new Error('Failed to update case active artifact');
      }
      
      // Step 2: Log case_event: source_switched
      // Note: We log this BEFORE calling initial-tp to avoid duplicate logging
      await fetch(`${API_URL}/api/events`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          case_id: caseId,
          event_type: 'source_switched',
          event_data: {
            from_artifact_id: currentArtifactId,
            to_artifact_id: newArtifactId
          }
        })
      });
      
      // Step 3: Call Initial TP Selector engine
      let initialTpId = null;
      const engineResponse = await fetch(`${API_URL}/api/engines/initial-tp`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          caseId,
          artifactId: newArtifactId
        })
      });
      
      if (engineResponse.ok) {
        const engineResult = await engineResponse.json();
        // The engine returns the primary suggestion
        if (engineResult.recommendations && engineResult.recommendations.length > 0) {
          initialTpId = engineResult.recommendations[0].turning_point_id;
        }
        // Note: Engine already logs initial_tp_suggested, so we don't duplicate
      }
      
      // Step 4: Notify parent with new artifact and initial TP suggestion
      if (onSourceChange) {
        onSourceChange(newArtifactId, initialTpId);
      }
      
      setFeedback({ type: 'success', message: 'Source switched' });
      
    } catch (err) {
      console.error('Source switch failed:', err);
      setFeedback({ type: 'error', message: err.message || 'Switch failed' });
    }
    
    setSwitching(false);
    setTimeout(() => setFeedback(null), 1500);
  }, [currentArtifactId, caseId, token, onSourceChange, isDemo]);
  
  // No artifacts available
  if (!isDemo && !loading && displayArtifacts.length === 0) {
    return (
      <div className="text-xs text-zinc-500 px-2 py-1">
        No artifacts available
      </div>
    );
  }
  
  // Error state
  if (error) {
    return (
      <div className="text-xs text-red-400 px-2 py-1">
        Error loading sources
      </div>
    );
  }
  
  return (
    <div className="relative">
      {/* Dropdown trigger */}
      <button
        className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm transition-colors ${
          disabled || switching || loading
            ? 'bg-zinc-800/50 text-zinc-500 cursor-not-allowed'
            : 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700'
        }`}
        onClick={() => !disabled && !switching && !loading && setIsOpen(!isOpen)}
        disabled={disabled || switching || loading}
        data-testid="source-selector"
      >
        {/* Icon */}
        <svg className="w-4 h-4 text-zinc-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        
        {/* Current source name */}
        <span className="max-w-[150px] truncate">
          {switching ? 'Switching...' : loading ? 'Loading...' : currentArtifact?.name || 'Select Source'}
        </span>
        
        {/* Chevron */}
        <svg 
          className={`w-4 h-4 text-zinc-500 transition-transform ${isOpen ? 'rotate-180' : ''}`} 
          fill="none" 
          viewBox="0 0 24 24" 
          stroke="currentColor"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      
      {/* Dropdown menu */}
      {isOpen && (
        <div 
          className="absolute top-full left-0 mt-1 w-64 bg-zinc-900 border border-zinc-700 rounded-lg shadow-xl z-50 overflow-hidden"
          data-testid="source-dropdown"
        >
          <div className="p-1 max-h-48 overflow-y-auto">
            {displayArtifacts.map(artifact => (
              <button
                key={artifact.id}
                className={`w-full flex items-center gap-2 px-3 py-2 text-sm rounded transition-colors ${
                  artifact.id === currentArtifactId
                    ? 'bg-cyan-900/30 text-cyan-300'
                    : 'text-zinc-300 hover:bg-zinc-800'
                }`}
                onClick={() => handleSourceSwitch(artifact.id)}
                data-testid={`source-option-${artifact.id}`}
              >
                {/* File type icon */}
                <span className="text-zinc-500 text-xs uppercase w-8">
                  {artifact.file_type || 'doc'}
                </span>
                
                {/* Name */}
                <span className="flex-1 truncate text-left">
                  {artifact.name}
                </span>
                
                {/* Current indicator */}
                {artifact.id === currentArtifactId && (
                  <svg className="w-4 h-4 text-cyan-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                )}
              </button>
            ))}
          </div>
        </div>
      )}
      
      {/* Click outside to close */}
      {isOpen && (
        <div 
          className="fixed inset-0 z-40" 
          onClick={() => setIsOpen(false)}
        />
      )}
      
      {/* Feedback toast */}
      {feedback && (
        <div className="absolute top-full left-0 mt-1 z-50">
          <div className={`px-3 py-1.5 rounded text-xs font-medium shadow-lg ${
            feedback.type === 'success'
              ? 'bg-emerald-900/90 text-emerald-200'
              : 'bg-red-900/90 text-red-200'
          }`}>
            {feedback.message}
          </div>
        </div>
      )}
    </div>
  );
}

export default SourceSelector;
