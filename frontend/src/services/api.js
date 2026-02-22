import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
  timeout: 10000,
})

const localEvaluation = (answerText) => {
  const words = answerText.trim().split(/\s+/).filter(Boolean).length

  if (words < 20) {
    return 'Good start. Add more depth, examples, and trade-offs to strengthen this answer.'
  }

  if (words < 50) {
    return 'Solid answer. Consider adding one concrete real-world example for stronger impact.'
  }

  return 'Strong answer with clear detail. Nice job covering the concept and practical perspective.'
}

export async function evaluateAnswer(question, answer) {
  try {
    const response = await api.post('/evaluate', { question, candidate_answer: answer })
    if (response.data?.feedback) {
      return {
        evaluation: response.data.feedback,
        score: response.data.score,
        understanding: response.data.understanding,
        followUpQuestion: response.data.follow_up_question,
      }
    }
  } catch {
    try {
      const legacyResponse = await api.post('/api/evaluate', { question, answer })
      if (legacyResponse.data?.evaluation || legacyResponse.data?.text) {
        return { evaluation: legacyResponse.data.evaluation || legacyResponse.data.text }
      }
    } catch {
      return { evaluation: localEvaluation(answer) }
    }
  }

  return { evaluation: localEvaluation(answer) }
}

export async function saveCompanyConfig(config) {
  const response = await api.post('/api/company/config', config)
  return response.data
}

export async function fetchCompanyConfig() {
  const response = await api.get('/api/company/config')
  return response.data
}

export async function uploadResume(payload) {
  const response = await api.post('/api/resume/upload', payload)
  return response.data
}

export async function uploadResumePdf({ name, email, role, resumeFile, githubUsername, leetcodeStats }) {
  const form = new FormData()
  form.append('name', name)
  form.append('email', email)
  form.append('role', role)
  if (githubUsername) {
    form.append('github_username', githubUsername)
  }
  form.append('leetcode_total_solved', String(leetcodeStats?.total_solved || 0))
  form.append('leetcode_easy', String(leetcodeStats?.easy || 0))
  form.append('leetcode_medium', String(leetcodeStats?.medium || 0))
  form.append('leetcode_hard', String(leetcodeStats?.hard || 0))
  form.append('resume_file', resumeFile)

  const response = await api.post('/api/resume/upload-pdf', form, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
  return response.data
}

export async function analyzeResume(payload) {
  const response = await api.post('/api/resume/analyze', payload)
  return response.data
}

export async function generateQuestions(payload) {
  const response = await api.post('/api/questions/generate', payload)
  return response.data
}

export async function startInterview(payload) {
  const response = await api.post('/api/interview/start', payload)
  return response.data
}

export async function submitInterviewAnswer(interviewId, payload) {
  const response = await api.post(`/api/interview/${interviewId}/answer`, payload)
  return response.data
}

export async function nextInterview(interviewId, decision, customQuestion) {
  const body = { decision }
  if (decision === 'custom' && customQuestion) {
    body.custom_question = customQuestion
  }
  const response = await api.post(`/api/interview/${interviewId}/next`, body)
  return response.data
}

export async function endInterview(interviewId, notes = '') {
  const response = await api.post(`/api/interview/${interviewId}/end`, { notes })
  return response.data
}

export async function fetchInterviewReport(interviewId) {
  const response = await api.get(`/api/interview/${interviewId}/report`)
  return response.data
}

export async function fetchAnalyticsDashboard() {
  const response = await api.get('/api/analytics/dashboard')
  return response.data
}

export async function fetchInterviewStatus(interviewId) {
  const response = await api.get(`/api/interview/${interviewId}/status`)
  return response.data
}

export async function fetchCollegeROI() {
  try {
    const response = await api.get('/college/roi')
    if (Array.isArray(response.data?.next_semester_targets)) {
      return response.data.next_semester_targets
    }
  } catch {
    return [
      {
        college: 'NIT Trichy',
        roi_score: 9.1,
        reason: 'High interview conversion with strong backend candidates',
      },
    ]
  }

  return []
}

export async function generateInterviewReport(allQuestions, allAnswers, scores) {
  const response = await api.post('/interview/report', {
    all_questions: allQuestions,
    all_answers: allAnswers,
    scores,
  })
  return response.data
}

export async function transcribeAudio(audioBlob) {
  const formData = new FormData()
  formData.append('audio_file', audioBlob, 'recording.webm')
  try {
    const response = await api.post('/api/voice/transcribe', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  } catch (error) {
    console.error('Transcription error:', error)
    return { transcript: '', error: 'Transcription failed' }
  }
}
