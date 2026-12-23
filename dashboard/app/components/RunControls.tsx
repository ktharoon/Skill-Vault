'use client'

import { useState } from 'react'

export default function RunControls() {
  const [task, setTask] = useState('')
  const [skills, setSkills] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      const resp = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task,
          skills: skills.split(',').map((s) => s.trim()).filter(Boolean),
        }),
      })
      if (!resp.ok) throw new Error('Run failed')
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Run failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-xs text-slate-400 mb-1">Task description</label>
        <input
          className="w-full px-3 py-2 rounded-lg border border-slate-700 bg-slate-900 text-sm focus:ring-2 focus:ring-brand-500"
          placeholder="e.g., Build a premium landing page"
          value={task}
          onChange={(e) => setTask(e.target.value)}
        />
      </div>
      <div>
        <label className="block text-xs text-slate-400 mb-1">Skill IDs (comma-separated)</label>
        <input
          className="w-full px-3 py-2 rounded-lg border border-slate-700 bg-slate-900 text-sm focus:ring-2 focus:ring-brand-500"
          placeholder="clean, awwwards-animations, gsap"
          value={skills}
          onChange={(e) => setSkills(e.target.value)}
        />
      </div>
      <button
        type="submit"
        disabled={loading}
        className="w-full py-2.5 rounded-lg bg-gradient-to-r from-brand-500 to-purple-600 text-white font-semibold disabled:opacity-50"
      >
        {loading ? 'Executing…' : 'Execute Chain'}
      </button>
    </form>
  )
}
