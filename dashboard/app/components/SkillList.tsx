'use client'

import { useEffect, useState } from 'react'
import NodeStatusBadge from './NodeStatusBadge'

export default function SkillList() {
  const [skills, setSkills] = useState<{ id: string; name: string; category: string; status: string }[]>([])

  useEffect(() => {
    fetch('/api/skills')
      .then((r) => r.json())
      .then((data: any) => {
        const skillsWithStatus = (data.skills || data || []).map((s: any) => ({
          id: s.id,
          name: s.name || s.id,
          category: s.category || 'General',
          status: 'idle' as const,
        }))
        setSkills(skillsWithStatus.slice(0, 50))
      })
  }, [])

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-slate-800">
          <tr className="text-left text-xs text-slate-400">
            <th className="pb-3">Skill</th>
            <th className="pb-3">Category</th>
            <th className="pb-3">Status</th>
          </tr>
        </thead>
        <tbody>
          {skills.map((skill) => (
            <tr key={skill.id} className="border-b border-slate-800 hover:bg-slate-800/50">
              <td className="py-3 font-mono">{skill.id}</td>
              <td className="py-3">{skill.category}</td>
              <td className="py-3">
                <NodeStatusBadge status={skill.status} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
