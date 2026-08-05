import React, { useState } from 'react'
import Rater from './components/Rater'
import Manager from './components/Manager'

export default function App(){
  const [view, setView] = useState('rater')
  return (
    <div className="app">
      <header>
        <h1>360° Conversational</h1>
        <nav>
          <button onClick={()=>setView('rater')}>Rater</button>
          <button onClick={()=>setView('manager')}>Manager</button>
        </nav>
      </header>
      <main>
        {view === 'rater' ? <Rater /> : <Manager />}
      </main>
    </div>
  )
}
