import SkillNetwork3D from '@/components/SkillNetwork3D'
import SkillList from '@/components/SkillList'
import RunMonitor from '@/components/RunMonitor'
import RunControls from '@/components/RunControls'
import WebSocketStatus from '@/components/WebSocketStatus'

export default function Home() {
  return (
    <main className="min-h-screen bg-black text-slate-100 p-4 md:p-8">
      <div className="max-w-7xl mx-auto">
        <h1 className="text-3xl font-bold text-brand-500 mb-8">Skill Vault</h1>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7">
            <div className="bg-slate-900/50 rounded-xl border border-slate-800 p-4">
              <h2 className="text-lg font-semibold mb-4">Skill Network</h2>
              <SkillNetwork3D />
            </div>
          </div>

          <div className="lg:col-span-5 space-y-6">
            <RunControls />
            <RunMonitor />
            <WebSocketStatus />
          </div>
        </div>

        <div className="mt-8 bg-slate-900/50 rounded-xl border border-slate-800 p-4">
          <h2 className="text-lg font-semibold mb-4">Skills</h2>
          <SkillList />
        </div>
      </div>
    </main>
  )
}
