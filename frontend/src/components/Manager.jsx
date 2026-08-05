import React, { useEffect, useState } from 'react'

export default function Manager(){
  const [aggregates, setAggregates] = useState([])
  const [surveyId, setSurveyId] = useState('')

  async function load(){
    if(!surveyId) return
    const res = await fetch(`/api/aggregates/${surveyId}`)
    const data = await res.json()
    setAggregates(data)
  }

  return (
    <div>
      <h2>Manager</h2>
      <div className="card">
        <label>Survey ID<input value={surveyId} onChange={e=>setSurveyId(e.target.value)} /></label>
        <div className="actions"><button onClick={load}>Load Aggregates</button></div>

        <div>
          {aggregates.length === 0 ? <p>No aggregates loaded.</p> : (
            <table>
              <thead><tr><th>Competency</th><th>Avg</th><th>N</th><th>Suppressed</th></tr></thead>
              <tbody>
                {aggregates.map(a=> (
                  <tr key={a.competency_id}>
                    <td>{a.competency_id}</td>
                    <td>{a.avg_score}</td>
                    <td>{a.n_responses}</td>
                    <td>{a.suppressed ? 'YES' : 'NO'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  )
}
