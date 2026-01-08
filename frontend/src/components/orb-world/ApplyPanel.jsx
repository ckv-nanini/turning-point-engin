/**
 * ApplyPanel - Permission-gated Apply reasoning panel
 * 
 * Phase 4B: Apply (Case-specific, permission-gated)
 * 
 * Rules:
 * - Apply ONLY allowed if Case→TP link exists
 * - If not linked: show "Link case to apply" message
 * - Input: user context text
 * - Output: actionable_advice, restructured_case, conclusion_snapshot
 */
import React, { useState, useEffect, useCallback } from 'react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

/**
 * Hook to check Case→TP link status
 */
function useLinkCheck(caseId, tpId, token) {
  const [state, setState] = useState({
    loading: true,
    linked: false,
    threadId: null,
    message: ''
  });
  
  useEffect(() => {
    if (!caseId || !tpId || !token) {
      // Use timeout to avoid sync setState in effect
      const timeoutId = setTimeout(() => {
        setState({ loading: false, linked: false, threadId: null, message: 'Setup required' });
      }, 0);
      return () => clearTimeout(timeoutId);
    }
    
    let cancelled = false;
    
    // Async function to handle the fetch
    const checkLink = async () => {
      try {
        const res = await fetch(`${API_URL}/api/cases/${caseId}/link-check/${tpId}`, {
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        });
        const data = await res.json();
        
        if (cancelled) return;
        setState({
          loading: false,
          linked: data.linked,
          threadId: data.thread_id,
          message: data.message
        });
      } catch (err) {
        if (cancelled) return;
        setState({
          loading: false,
          linked: false,
          threadId: null,
          message: 'Failed to check link status'
        });
      }
    };
    
    checkLink();
    
    return () => { cancelled = true; };
  }, [caseId, tpId, token]);
  
  return state;
}

/**
 * ApplyPanel Component
 */
export function ApplyPanel({
  tp,
  caseId,
  artifactId,
  token,
  onClose,
  onApplyComplete,
  isDemo = false
}) {
  const [userText, setUserText] = useState('');
  const [isApplying, setIsApplying] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  
  // Check if Case→TP link exists
  const linkCheck = useLinkCheck(caseId, tp?.id, isDemo ? null : token);
  
  // Handle Apply submission
  const handleApply = useCallback(async () => {
    if (!userText.trim()) {
      setError('Please enter context for the Apply');
      return;
    }
    
    if (isDemo) {
      // Demo mode - simulate apply
      setIsApplying(true);
      setTimeout(() => {
        setResult({
          actionable_advice: "Based on the Turning Point's core claim about fundamental assumptions, you should validate your key assumptions before proceeding. Document the rationale clearly.",
          restructured_case: "Case updated with application of Core Decision Point. Key insight: foundational assumptions require validation.",
          conclusion_snapshot: [
            "Validate assumptions first",
            "Document decision rationale",
            "Monitor for early indicators"
          ]
        });
        setIsApplying(false);
      }, 1500);
      return;
    }
    
    if (!token || !linkCheck.linked) {
      setError('Case must be linked to this Turning Point before Apply');
      return;
    }
    
    setIsApplying(true);
    setError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/cases/${caseId}/apply`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          turning_point_id: tp.id,
          artifact_id: artifactId,
          user_text: userText.trim()
        })
      });
      
      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || 'Apply failed');
      }
      
      const data = await response.json();
      setResult(data);
      
      if (onApplyComplete) {
        onApplyComplete(data);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setIsApplying(false);
    }
  }, [userText, tp, caseId, artifactId, token, linkCheck.linked, isDemo, onApplyComplete]);
  
  // Not linked - show permission message
  if (!isDemo && !linkCheck.loading && !linkCheck.linked) {
    return (
      <div className="p-4 text-center">
        <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-amber-900/30 flex items-center justify-center">
          <svg className="w-8 h-8 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
          </svg>
        </div>
        <h3 className="text-lg font-semibold text-zinc-100 mb-2">Link Case to Apply</h3>
        <p className="text-sm text-zinc-400 mb-4">
          Drag the Case Token onto this Turning Point to create a link before Apply.
        </p>
        <button
          onClick={onClose}
          className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 rounded-lg text-sm"
        >
          Close
        </button>
      </div>
    );
  }
  
  // Show result after apply
  if (result) {
    return (
      <div className="p-4">
        <div className="mb-4">
          <div className="flex items-center gap-2 mb-2">
            <div className="w-6 h-6 rounded-full bg-emerald-900/50 flex items-center justify-center">
              <svg className="w-4 h-4 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-zinc-100">Apply Complete</h3>
          </div>
        </div>
        
        {/* Actionable Advice */}
        <div className="mb-4">
          <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
            Actionable Advice
          </h4>
          <p className="text-sm text-emerald-300 bg-emerald-900/20 rounded-lg p-3">
            {result.actionable_advice}
          </p>
        </div>
        
        {/* Conclusion Snapshot */}
        <div className="mb-4">
          <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
            Key Conclusions
          </h4>
          <ul className="space-y-1">
            {(result.conclusion_snapshot || []).map((item, i) => (
              <li key={i} className="text-sm text-cyan-300 flex items-start gap-2">
                <span className="text-cyan-500 mt-0.5">•</span>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
        
        {/* Updated Case Summary */}
        <div className="mb-4">
          <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
            Updated Case Summary
          </h4>
          <p className="text-sm text-zinc-300 bg-zinc-800/50 rounded-lg p-3">
            {result.restructured_case}
          </p>
        </div>
        
        <button
          onClick={() => {
            setResult(null);
            setUserText('');
            onClose();
          }}
          className="w-full px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 rounded-lg text-sm"
        >
          Done
        </button>
      </div>
    );
  }
  
  // Apply input form
  return (
    <div className="p-4">
      <div className="mb-4">
        <h3 className="text-base font-semibold text-zinc-100 mb-1">
          Apply: {tp?.title || 'Turning Point'}
        </h3>
        <p className="text-xs text-zinc-500">
          Provide context to generate actionable advice for your case.
        </p>
      </div>
      
      {/* Link status badge */}
      {!isDemo && (
        <div className="mb-4">
          {linkCheck.loading ? (
            <span className="inline-flex items-center gap-1 px-2 py-1 bg-zinc-800 rounded text-xs text-zinc-400">
              <svg className="w-3 h-3 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Checking link...
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 px-2 py-1 bg-emerald-900/30 border border-emerald-700/50 rounded text-xs text-emerald-400">
              <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              Case linked
            </span>
          )}
        </div>
      )}
      
      {/* User context input */}
      <div className="mb-4">
        <label className="block text-xs font-medium text-zinc-400 mb-1">
          Your Context
        </label>
        <textarea
          value={userText}
          onChange={(e) => setUserText(e.target.value)}
          placeholder="Describe your situation or what you want to understand about this Turning Point..."
          className="w-full h-24 bg-zinc-900 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100 placeholder-zinc-600 focus:outline-none focus:ring-1 focus:ring-cyan-500 resize-none"
          disabled={isApplying}
          maxLength={2000}
        />
        <div className="text-xs text-zinc-600 text-right mt-1">
          {userText.length}/2000
        </div>
      </div>
      
      {/* Error message */}
      {error && (
        <div className="mb-4 p-2 bg-red-900/30 border border-red-700/50 rounded text-xs text-red-400">
          {error}
        </div>
      )}
      
      {/* Actions */}
      <div className="flex gap-2">
        <button
          onClick={onClose}
          className="flex-1 px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-400 rounded-lg text-sm"
          disabled={isApplying}
        >
          Cancel
        </button>
        <button
          onClick={handleApply}
          disabled={isApplying || !userText.trim() || (!isDemo && !linkCheck.linked)}
          className="flex-1 px-4 py-2 bg-cyan-600 hover:bg-cyan-500 disabled:bg-zinc-700 disabled:text-zinc-500 text-white rounded-lg text-sm font-medium flex items-center justify-center gap-2"
        >
          {isApplying ? (
            <>
              <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Applying...
            </>
          ) : (
            'Apply'
          )}
        </button>
      </div>
    </div>
  );
}

export default ApplyPanel;
