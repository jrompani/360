import React, { useState } from 'react'

export default function Rater(){
  const [tokenId, setTokenId] = useState('')
  const [surveyId, setSurveyId] = useState('')
  const [bankId, setBankId] = useState('')
  const [conversation, setConversation] = useState(null)
  const [currentQuestion, setCurrentQuestion] = useState(null)
  const [likert, setLikert] = useState(2)
  const [text, setText] = useState('')
  const [messages, setMessages] = useState([])

  async function start(){
    const res = await fetch('/api/conversation/start', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ token_id: tokenId, survey_id: surveyId, competency_bank_version_id: bankId })
    })
    const data = await res.json()
    setConversation({ conversation_id: data.conversation_id, token_id: data.token_id })
    setCurrentQuestion(data.first_question)
    setMessages(data.messages || [])
  }

  async function answer(){
    if(!conversation) return
    const res = await fetch('/api/conversation/answer', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ conversation_id: conversation.conversation_id, token_id: conversation.token_id, likert_score: likert, open_text: text })
    })
    const data = await res.json()
    if(data.next_question) setCurrentQuestion(data.next_question)
    if(data.session_summary) setMessages(prev=>[...prev, {role:'system', content: 'Session summary available'}])
    if(data.phase === 'review') setCurrentQuestion(null)
    setText('')
  }

  return (
    <div>
      <h2>Rater</h2>
      {!conversation && (
        <div className="card">
          <label>Token ID<input value={tokenId} onChange={e=>setTokenId(e.target.value)} /></label>
          <label>Survey ID<input value={surveyId} onChange={e=>setSurveyId(e.target.value)} /></label>
          <label>Bank ID<input value={bankId} onChange={e=>setBankId(e.target.value)} /></label>
          <div className="actions"><button onClick={start}>Start Conversation</button></div>
        </div>
      )}

      {conversation && (
        <div className="card">
          <p><strong>Conversation:</strong> {conversation.conversation_id}</p>
          {currentQuestion ? (
            <div>
              <p><strong>Question:</strong> {currentQuestion.competency_name} (#{currentQuestion.index}/{currentQuestion.total})</p>
              <label>Likert (1-3)
                <select value={likert} onChange={e=>setLikert(Number(e.target.value))}>
                  <option value={1}>1 - In development</option>
                  <option value={2}>2 - Meets expectations</option>
                  <option value={3}>3 - Reference/exceeds</option>
                </select>
              </label>
              <label>Notes<textarea value={text} onChange={e=>setText(e.target.value)} /></label>
              <div className="actions"><button onClick={answer}>Send Answer</button></div>
            </div>
          ) : (
            <p>No more questions. Session may be in review.</p>
          )}

          <div className="messages">
            <h4>Messages</h4>
            {messages.map((m,i)=>(<div key={i} className={`msg ${m.role}`}>{m.content}</div>))}
          </div>
        </div>
      )}
    </div>
  )
}
