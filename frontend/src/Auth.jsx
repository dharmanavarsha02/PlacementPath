import { useState } from 'react'
import { registerUser, loginUser } from './services/api.js'
import './Auth.css'

export default function Auth({ onLogin }) {
  const [isRegister, setIsRegister] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [form, setForm] = useState({
    name: '',
    email: '',
    password: '',
    college: '',
    graduation_year: 2028,
    target_role: '',
  })

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')

    try {
      if (isRegister) {
        await registerUser({
          ...form,
          graduation_year: Number(form.graduation_year),
        })
      }

      const response = await loginUser({
        email: form.email,
        password: form.password,
      })

      await onLogin(response.access_token)

    } catch (err) {
      setError(err.message || 'Authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-container">
      <div className="auth-card">

        <h1>PlacementPath</h1>

        <h2>
          {isRegister ? 'Create your account' : 'Welcome back'}
        </h2>

        <p>Start your placement preparation journey.</p>

        {error && (
          <div className="auth-error">{error}</div>
        )}

        <form onSubmit={handleSubmit}>

          {isRegister && (
            <input
              type="text"
              name="name"
              placeholder="Full name"
              value={form.name}
              onChange={handleChange}
              required
            />
          )}

          <input
            type="email"
            name="email"
            placeholder="Email address"
            value={form.email}
            onChange={handleChange}
            required
          />

          <input
            type="password"
            name="password"
            placeholder="Password"
            value={form.password}
            onChange={handleChange}
            minLength={8}
            required
          />

          {isRegister && (
            <>
              <input
                type="text"
                name="college"
                placeholder="College name"
                value={form.college}
                onChange={handleChange}
                required
              />

              <input
                type="number"
                name="graduation_year"
                placeholder="Graduation year"
                value={form.graduation_year}
                onChange={handleChange}
                required
              />

              <input
                type="text"
                name="target_role"
                placeholder="Target role"
                value={form.target_role}
                onChange={handleChange}
                required
              />
            </>
          )}

          <button type="submit" disabled={loading}>
            {loading
              ? 'Please wait...'
              : isRegister
                ? 'Create Account'
                : 'Login'}
          </button>

        </form>

        <div className="auth-switch">
          {isRegister
            ? 'Already have an account?'
            : "Don't have an account?"}

          <button
            type="button"
            disabled={loading}
            onClick={() => {
              setIsRegister(!isRegister)
              setError('')
            }}
          >
            {isRegister ? 'Login' : 'Register'}
          </button>
        </div>

      </div>
    </div>
  )
}