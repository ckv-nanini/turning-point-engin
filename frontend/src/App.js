import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';

function App() {
  const backendUrl = process.env.REACT_APP_BACKEND_URL;
  const [health, setHealth] = React.useState(null);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    fetch(`${backendUrl}/api/health`)
      .then(res => res.json())
      .then(data => {
        setHealth(data);
        setLoading(false);
      })
      .catch(err => {
        console.error('Health check failed:', err);
        setLoading(false);
      });
  }, [backendUrl]);

  return (
    <Router>
      <div className="min-h-screen bg-zinc-950 text-zinc-100">
        <div className="container mx-auto px-4 py-16">
          <header className="text-center mb-16">
            <h1 className="text-5xl font-bold mb-4 bg-gradient-to-r from-emerald-400 to-cyan-400 bg-clip-text text-transparent">
              Turning Point Engine
            </h1>
            <p className="text-zinc-400 text-lg">
              Phase 2: Reasoning Engines
            </p>
          </header>

          <main className="max-w-2xl mx-auto">
            {/* Health Status */}
            <section className="bg-zinc-900 rounded-xl p-6 mb-8 border border-zinc-800">
              <h2 className="text-xl font-semibold mb-4 text-zinc-200">System Status</h2>
              {loading ? (
                <p className="text-zinc-500">Checking health...</p>
              ) : health ? (
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Status:</span>
                    <span className={health.status === 'healthy' ? 'text-emerald-400' : 'text-red-400'}>
                      {health.status}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Phase:</span>
                    <span className="text-cyan-400">{health.phase}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Supabase:</span>
                    <span className={health.supabase_configured ? 'text-emerald-400' : 'text-amber-400'}>
                      {health.supabase_configured ? 'Configured' : 'Not Configured'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">LLM:</span>
                    <span className="text-zinc-300">{health.llm_provider} / {health.llm_model}</span>
                  </div>
                  <div className="flex justify-between border-t border-zinc-800 pt-2 mt-2">
                    <span className="text-zinc-400">Billing:</span>
                    <span className={health.billing_enabled ? 'text-emerald-400' : 'text-amber-400'}>
                      {health.billing_enabled ? 'Enabled' : 'Disabled'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Reasoning Engines:</span>
                    <span className="text-emerald-400">2 Active</span>
                  </div>
                </div>
              ) : (
                <p className="text-red-400">Failed to connect to backend</p>
              )}
            </section>

            {/* Reasoning Engines */}
            <section className="bg-cyan-950/30 rounded-xl p-6 mb-8 border border-cyan-900/50">
              <h2 className="text-xl font-semibold mb-4 text-cyan-300">Reasoning Engines</h2>
              <div className="space-y-4">
                <div className="p-4 bg-zinc-900/50 rounded-lg">
                  <h3 className="text-emerald-400 font-medium mb-2">Engine A: Initial TP Selector</h3>
                  <p className="text-zinc-400 text-sm mb-2">
                    Suggests where to start within an artifact's equalized Turning Points.
                  </p>
                  <code className="text-xs text-zinc-500">POST /api/engines/initial-tp</code>
                </div>
                <div className="p-4 bg-zinc-900/50 rounded-lg">
                  <h3 className="text-emerald-400 font-medium mb-2">Engine B: Suggest-Next</h3>
                  <p className="text-zinc-400 text-sm mb-2">
                    Suggests next TP to consider based on probability convergence.
                  </p>
                  <code className="text-xs text-zinc-500">POST /api/engines/suggest-next</code>
                </div>
              </div>
            </section>

            {/* API Endpoints */}
            <section className="bg-zinc-900 rounded-xl p-6 border border-zinc-800">
              <h2 className="text-xl font-semibold mb-4 text-zinc-200">Core API Endpoints</h2>
              <div className="space-y-3 font-mono text-sm">
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/engines/initial-tp</span>
                  <span className="text-cyan-400 text-xs ml-2">NEW</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/engines/suggest-next</span>
                  <span className="text-cyan-400 text-xs ml-2">NEW</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/engines/runs</span>
                  <span className="text-cyan-400 text-xs ml-2">NEW</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/turning-points</span>
                  <span className="text-zinc-500 text-xs ml-2">+ artifact_id</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/billing/summary</span>
                </div>
              </div>
            </section>

            {/* Key Rules */}
            <section className="mt-8 p-6 bg-red-950/20 rounded-xl border border-red-900/30">
              <h2 className="text-lg font-semibold mb-3 text-red-300">Critical Rules</h2>
              <ul className="list-disc list-inside space-y-2 text-zinc-400 text-sm">
                <li><span className="text-emerald-400">✓</span> Only canonical equalized TPs used for ranking</li>
                <li><span className="text-red-400">✗</span> Never use tp_candidates for ranking</li>
                <li><span className="text-red-400">✗</span> Never create new TPs during ranking</li>
                <li><span className="text-red-400">✗</span> Never invent links or facts</li>
                <li>Deterministic scoring with full audit trail</li>
              </ul>
            </section>

            {/* Setup Instructions */}
            <section className="mt-8 p-6 bg-zinc-900/50 rounded-xl border border-zinc-800/50">
              <h2 className="text-lg font-semibold mb-3 text-zinc-300">Setup Required</h2>
              <ol className="list-decimal list-inside space-y-2 text-zinc-400 text-sm">
                <li>Run SQL migrations 001-004 in Supabase SQL Editor</li>
                <li>Create 'artifacts' storage bucket</li>
                <li>Configure environment variables in backend/.env</li>
                <li>Restart backend after configuration</li>
              </ol>
            </section>
          </main>

          <footer className="text-center mt-16 text-zinc-600 text-sm">
            Phase 2 • Reasoning Engines • No UI • Logic Only
          </footer>
        </div>
      </div>
    </Router>
  );
}

export default App;
