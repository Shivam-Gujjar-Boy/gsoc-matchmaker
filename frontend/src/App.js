import React, { useState } from 'react';
import axios from 'axios';
import './App.css';

const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:8000';

function App() {
  const [view, setView] = useState('input');
  const [interests, setInterests] = useState('');
  const [skills, setSkills] = useState([]);
  const [skillInput, setSkillInput] = useState('');
  const [workType, setWorkType] = useState('');
  const [resume, setResume] = useState(null);
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const workTypes = [
    'backend',
    'frontend',
    'systems',
    'mobile',
    'data',
    'ml',
    'other'
  ];

  const addSkill = () => {
    if (skillInput.trim() && !skills.includes(skillInput.trim())) {
      setSkills([...skills, skillInput.trim()]);
      setSkillInput('');
    }
  };

  const removeSkill = (skill) => {
    setSkills(skills.filter(s => s !== skill));
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      addSkill();
    }
  };

  const submitMatch = async () => {
    setLoading(true);
    setError(null);

    try {
      if (resume) {
        const formData = new FormData();
        formData.append('interests', interests);
        skills.forEach(s => formData.append('skills', s));
        if (workType) formData.append('work_type', workType);
        formData.append('resume', resume);

        const response = await axios.post(`${API_BASE}/api/match-with-resume`, formData, {
          headers: { 'Content-Type': 'multipart/form-data' }
        });
        setMatches(response.data.matches);
      } else {
        const response = await axios.post(`${API_BASE}/api/match`, {
          interests,
          skills,
          work_type: workType || null
        });
        setMatches(response.data.matches);
      }
      setView('results');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to fetch matches');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="App">
      <header className="app-header">
        <h1>GSoC Project Matchmaker</h1>
        <p>Find your perfect GSoC 2026 project</p>
      </header>

      <main className="app-main">
        {view === 'input' && (
          <div className="input-form">
            <div className="form-section">
              <label>Interests</label>
              <textarea
                value={interests}
                onChange={(e) => setInterests(e.target.value)}
                placeholder="Describe your interests (e.g., 'I like kernel development and systems programming')"
                rows={4}
              />
            </div>

            <div className="form-section">
              <label>Skills</label>
              <div className="skill-input-container">
                <input
                  type="text"
                  value={skillInput}
                  onChange={(e) => setSkillInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Add a skill..."
                />
                <button onClick={addSkill} type="button">Add</button>
              </div>
              <div className="skill-tags">
                {skills.map(skill => (
                  <span key={skill} className="skill-tag">
                    {skill}
                    <button onClick={() => removeSkill(skill)}>×</button>
                  </span>
                ))}
              </div>
            </div>

            <div className="form-section">
              <label>Work Type Preference</label>
              <select
                value={workType}
                onChange={(e) => setWorkType(e.target.value)}
              >
                <option value="">Any</option>
                {workTypes.map(type => (
                  <option key={type} value={type}>{type}</option>
                ))}
              </select>
            </div>

            <div className="form-section">
              <label>Upload Resume (Optional)</label>
              <input
                type="file"
                accept=".pdf,.docx"
                onChange={(e) => setResume(e.target.files[0])}
              />
              {resume && <p className="file-info">Selected: {resume.name}</p>}
            </div>

            {error && <div className="error">{error}</div>}

            <button
              className="submit-btn"
              onClick={submitMatch}
              disabled={loading || !interests.trim()}
            >
              {loading ? 'Finding matches...' : 'Find Matches'}
            </button>
          </div>
        )}

        {view === 'results' && (
          <div className="results-view">
            <button className="back-btn" onClick={() => setView('input')}>
              ← New Search
            </button>

            <h2>Top {matches.length} Matches</h2>

            {loading && <div className="loading">Loading matches...</div>}

            <div className="matches-list">
              {matches.map(match => (
                <MatchCard key={match.rank} match={match} />
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

function MatchCard({ match }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className={`match-card ${expanded ? 'expanded' : ''}`}>
      <div className="match-header">
        <span className="match-rank">#{match.rank}</span>
        <span className="match-score">{match.match_score}% match</span>
      </div>

      <h3 className="match-org">{match.organization}</h3>
      <h4 className="match-title">{match.project_title}</h4>

      <div className="match-meta">
        {match.difficulty && (
          <span className="difficulty-badge">{match.difficulty}</span>
        )}
      </div>

      <p className="match-description">
        {expanded ? match.description : match.description.slice(0, 200)}
        {match.description.length > 200 && (
          <button className="expand-btn" onClick={() => setExpanded(!expanded)}>
            {expanded ? 'Show less' : 'Read more'}
          </button>
        )}
      </p>

      <div className="match-skills">
        <strong>Skills:</strong>
        <div className="skill-list">
          {match.skills.map(skill => (
            <span
              key={skill}
              className={`skill-item ${match.matched_skills.includes(skill) ? 'matched' : ''}`}
            >
              {skill}
            </span>
          ))}
        </div>
      </div>

      {match.matched_skills.length > 0 && (
        <div className="matched-skills">
          <strong>Your matched skills:</strong>
          <div className="skill-list">
            {match.matched_skills.map(skill => (
              <span key={skill} className="skill-item matched">
                ✓ {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      <a
        href={match.url}
        target="_blank"
        rel="noopener noreferrer"
        className="apply-btn"
      >
        Apply for this project
      </a>
    </div>
  );
}

export default App;
