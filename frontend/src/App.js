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
              Phase 1: Core Data Model & API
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
                    <span className="text-zinc-400">Supabase:</span>
                    <span className={health.supabase_configured ? 'text-emerald-400' : 'text-amber-400'}>
                      {health.supabase_configured ? 'Configured' : 'Not Configured'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">LLM Provider:</span>
                    <span className="text-zinc-300">{health.llm_provider}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">LLM Model:</span>
                    <span className="text-zinc-300">{health.llm_model}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">LLM API Key:</span>
                    <span className={health.llm_configured ? 'text-emerald-400' : 'text-amber-400'}>
                      {health.llm_configured ? 'Configured' : 'Not Configured'}
                    </span>
                  </div>
                </div>
              ) : (
                <p className="text-red-400">Failed to connect to backend</p>
              )}
            </section>

            {/* API Endpoints */}
            <section className="bg-zinc-900 rounded-xl p-6 border border-zinc-800">
              <h2 className="text-xl font-semibold mb-4 text-zinc-200">API Endpoints</h2>
              <div className="space-y-3 font-mono text-sm">
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/auth/signup</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/auth/signin</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/projects</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/artifacts/upload</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/chunks</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/candidates/extract</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-emerald-400">POST</span>
                  <span className="text-zinc-400 ml-2">/api/turning-points/promote</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/cases</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/threads</span>
                </div>
                <div className="p-3 bg-zinc-800 rounded-lg">
                  <span className="text-cyan-400">GET</span>
                  <span className="text-zinc-400 ml-2">/api/events</span>
                </div>
              </div>
            </section>

            {/* Setup Instructions */}
            <section className="mt-8 p-6 bg-zinc-900/50 rounded-xl border border-zinc-800/50">
              <h2 className="text-lg font-semibold mb-3 text-zinc-300">Setup Required</h2>
              <ol className="list-decimal list-inside space-y-2 text-zinc-400 text-sm">
                <li>Run SQL migrations in Supabase SQL Editor</li>
                <li>Create 'artifacts' storage bucket</li>
                <li>Configure environment variables in backend/.env</li>
                <li>Restart backend after configuration</li>
              </ol>
            </section>
          </main>

          <footer className="text-center mt-16 text-zinc-600 text-sm">
            Phase 1 • No UI • No Orbs • Logic Only
          </footer>
        </div>
      </div>
    </Router>
  );
}

export default App;
