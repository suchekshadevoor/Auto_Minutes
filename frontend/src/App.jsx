import { useState } from 'react'
import './App.css'

const API_URL = 'http://127.0.0.1:8000'

const SAMPLE_TRANSCRIPT = `Sarah: Let's finalize the launch date. I think we should go with March 15th.
Tom: Agreed, March 15th works. I'll handle the marketing emails by March 1st.
Sarah: Great. We still need to decide on the pricing tier, let's revisit that next week.
Tom: Also, I'm a bit worried we don't have enough QA time before launch.`

function App() {
  const [transcript, setTranscript] = useState('')
  const [record, setRecord] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async () => {
    if (!transcript.trim()) {
      setError('Please paste a transcript first.')
      return
    }

    setLoading(true)
    setError('')
    setRecord(null)

    try {
      const res = await fetch(`${API_URL}/meetings/extract`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ transcript }),
      })

      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `Request failed (${res.status})`)
      }

      const data = await res.json()
      setRecord(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="container">
      <h1>AutoMinute</h1>
      <p className="subtitle">Turn meeting transcripts into structured, actionable minutes.</p>

      <textarea
        className="transcript-input"
        placeholder="Paste your meeting transcript here..."
        value={transcript}
        onChange={(e) => setTranscript(e.target.value)}
        rows={10}
      />

      <div className="button-row">
        <button onClick={handleSubmit} disabled={loading}>
          {loading ? 'Extracting...' : 'Extract Meeting Record'}
        </button>
        <button className="secondary" onClick={() => setTranscript(SAMPLE_TRANSCRIPT)} disabled={loading}>
          Load sample
        </button>
      </div>

      {error && <div className="error-box">{error}</div>}

      {record && (
        <div className="results">
          <section>
            <h2>Summary</h2>
            <p>{record.summary}</p>
          </section>

          <section>
            <h2>Participants</h2>
            <p>{record.participants.join(', ') || 'None identified'}</p>
          </section>

          <section>
            <h2>Decisions</h2>
            {record.decisions.length === 0 && <p className="muted">None</p>}
            {record.decisions.map((d, i) => (
              <div className="card" key={i}>
                <p>{d.text}</p>
                <p className="meta">Confidence: {Math.round(d.confidence * 100)}%</p>
                <p className="snippet">"{d.source_snippet}"</p>
              </div>
            ))}
          </section>

          <section>
            <h2>Action Items</h2>
            {record.action_items.length === 0 && <p className="muted">None</p>}
            {record.action_items.map((a, i) => (
              <div className="card" key={i}>
                <p>{a.task}</p>
                <p className="meta">
                  Owner: {a.owner} | Deadline: {a.deadline || 'None'} | Priority: {a.priority} | Confidence: {Math.round(a.confidence * 100)}%
                </p>
                <p className="snippet">"{a.source_snippet}"</p>
              </div>
            ))}
          </section>

          <section>
            <h2>Open Questions</h2>
            {record.open_questions.length === 0 && <p className="muted">None</p>}
            <ul>
              {record.open_questions.map((q, i) => <li key={i}>{q}</li>)}
            </ul>
          </section>

          <section>
            <h2>Risks</h2>
            {record.risks.length === 0 && <p className="muted">None</p>}
            <ul>
              {record.risks.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </section>
        </div>
      )}
    </div>
  )
}

export default App