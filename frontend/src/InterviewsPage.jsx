import { useEffect, useRef, useState } from 'react'

import {
  Users,
  CheckCircle2,
  Circle,
  ChevronRight,
} from 'lucide-react'

import {
  Button,
  EmptyState,
  PageHeading,
  PanelHeading,
  ProgressBar,
} from './components.jsx'

import { interviewQuestions } from './data.js'

import {
  getInterviewProgress,
  completeInterviewQuestion,
  removeInterviewProgress,
} from './services/api.js'


export function InterviewsPage({
  token,
  recordActivity,
  notify,
}) {

  const [category, setCategory] = useState('DSA')
  const [questionIndex, setQuestionIndex] = useState(0)
  const [revealed, setRevealed] = useState([])
  const [completedQuestions, setCompletedQuestions] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  const busy = useRef(false)

  const categories = Object.keys(interviewQuestions)

  const allQuestions = Object.values(interviewQuestions).flat()

  const questions = interviewQuestions[category] || []

  const currentQuestion = questions[questionIndex]

  const completedCount = allQuestions.filter(
    (question) =>
      completedQuestions.includes(String(question.id))
  ).length

  const progress = allQuestions.length
    ? Math.round(completedCount / allQuestions.length * 100)
    : 0


  // Load interview progress from PostgreSQL

  useEffect(() => {

    let active = true

    setCompletedQuestions([])
    setLoading(true)
    setError('')

    if (!token) {
      setError('Please log in to view your interview progress.')
      setLoading(false)
      return
    }

    async function loadProgress() {

      try {

        const result = await getInterviewProgress(token)

        if (!Array.isArray(result)) {
          throw new Error('Unexpected interview progress response.')
        }

        const ids = result.map((item) =>
          String(
            typeof item === 'object'
              ? item.question_id
              : item
          )
        )

        if (active) {
          setCompletedQuestions([...new Set(ids)])
        }

      } catch (error) {

        if (active) {
          setError(error.message)
        }

      } finally {

        if (active) {
          setLoading(false)
        }

      }

    }

    loadProgress()

    return () => {
      active = false
    }

  }, [token, retry])


  // Update interview progress in PostgreSQL

  async function toggleCompleted(id) {

    if (!token || loading || error || busy.current) return

    const questionId = String(id)

    const alreadyCompleted =
      completedQuestions.includes(questionId)

    busy.current = true
    setSaving(true)

    try {

      if (alreadyCompleted) {

        await removeInterviewProgress(token, questionId)

        setCompletedQuestions((items) =>
          items.filter((item) => item !== questionId)
        )

        notify?.('Question marked as incomplete.')

      } else {

        await completeInterviewQuestion(token, questionId)

        setCompletedQuestions((items) =>
          [...new Set([...items, questionId])]
        )

        recordActivity?.(
          'interview-question-completed',
          `Completed ${category} interview question`
        )

        notify?.('Interview question completed.')

      }

    } catch (error) {

      notify?.(error.message, 'error')

    } finally {

      busy.current = false
      setSaving(false)

    }

  }


  return (

    <>

      <PageHeading
        eyebrow="PRACTICE WITH PURPOSE"
        title="Mock interviews"
        description="Build confidence with focused questions across key interview topics."
      />


      {loading && (
        <p role="status">
          Loading interview progress...
        </p>
      )}


      {error && (
        <div className="panel" role="alert">
          <p>{error}</p>

          <Button
            variant="secondary"
            onClick={() => setRetry((value) => value + 1)}
          >
            Try again
          </Button>
        </div>
      )}


      <div className="interview-progress">

        <div className="interview-progress-icon">
          <Users size={20} />
        </div>

        <div className="interview-progress-copy">

          <strong>
            {loading || error
              ? 'Progress unavailable'
              : `${completedCount} of ${allQuestions.length} questions completed`}
          </strong>

          <span>Your preparation progress</span>

        </div>

        <div className="interview-progress-number">
          {loading || error ? '—' : `${progress}%`}
        </div>

        <div className="interview-progress-bar">
          <ProgressBar value={progress} />
        </div>

      </div>


      <div className="interview-layout">

        <aside className="panel category-panel">

          <PanelHeading title="Categories" />

          <div className="category-list">

            {categories.map((item) => {

              const count = interviewQuestions[item].filter(
                (question) =>
                  completedQuestions.includes(String(question.id))
              ).length

              return (

                <button
                  className={
                    category === item ? 'category-active' : ''
                  }
                  key={item}
                  onClick={() => {
                    setCategory(item)
                    setQuestionIndex(0)
                  }}
                >

                  <span>{item}</span>

                  <small>
                    {loading || error ? '—' : count}
                    /{interviewQuestions[item].length}
                  </small>

                </button>

              )

            })}

          </div>

        </aside>


        <div className="question-content">

          <div className="question-heading">

            <div>
              <span>QUESTION SET</span>
              <h2>{category}</h2>
            </div>

            <span>{questions.length} questions</span>

          </div>


          {currentQuestion ? (

            <>

              <article
                className={`panel question-card ${
                  completedQuestions.includes(
                    String(currentQuestion.id)
                  )
                    ? 'question-complete'
                    : ''
                }`}
              >

                <div className="question-topline">

                  <span>
                    QUESTION{' '}
                    {String(questionIndex + 1).padStart(2, '0')}
                  </span>

                  <button
                    className="question-done"
                    disabled={loading || saving || !!error || !token}
                    onClick={() =>
                      toggleCompleted(currentQuestion.id)
                    }
                  >

                    {completedQuestions.includes(
                      String(currentQuestion.id)
                    )
                      ? <CheckCircle2 size={17} />
                      : <Circle size={17} />}

                    <span>

                      {saving
                        ? 'Saving...'
                        : completedQuestions.includes(
                            String(currentQuestion.id)
                          )
                        ? 'Completed'
                        : 'Mark complete'}

                    </span>

                  </button>

                </div>


                <h3>{currentQuestion.question}</h3>


                {revealed.includes(currentQuestion.id) && (

                  <div className="answer-box">

                    <strong>Suggested answer</strong>

                    <p>{currentQuestion.answer}</p>

                  </div>

                )}


                <button
                  className="answer-toggle"
                  onClick={() =>
                    setRevealed((items) =>
                      items.includes(currentQuestion.id)
                        ? items.filter(
                            (id) => id !== currentQuestion.id
                          )
                        : [...items, currentQuestion.id]
                    )
                  }
                >

                  {revealed.includes(currentQuestion.id)
                    ? 'Hide answer'
                    : 'Reveal answer'}

                  <ChevronRight
                    size={15}
                    className={
                      revealed.includes(currentQuestion.id)
                        ? 'rotated'
                        : ''
                    }
                  />

                </button>

              </article>


              <div className="question-pagination">

                <Button
                  variant="secondary"
                  disabled={questionIndex === 0}
                  onClick={() =>
                    setQuestionIndex((index) => index - 1)
                  }
                >

                  <ChevronRight
                    size={15}
                    className="flip-horizontal"
                  />

                  Previous

                </Button>


                <span>
                  {questionIndex + 1} of {questions.length}
                </span>


                <Button
                  variant="secondary"
                  disabled={
                    questionIndex === questions.length - 1
                  }
                  onClick={() =>
                    setQuestionIndex((index) => index + 1)
                  }
                >

                  Next question

                  <ChevronRight size={15} />

                </Button>

              </div>

            </>

          ) : (

            <EmptyState
              icon={Users}
              title="No questions available"
              message="Select another category."
            />

          )}

        </div>

      </div>

    </>

  )

}

export default InterviewsPage