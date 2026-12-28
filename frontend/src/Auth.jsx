import { useEffect, useState } from 'react'

import {
  registerUser,
  loginUser,
  loginWithGoogle,
  exchangeOAuthCode,
} from './services/api.js'

import './Auth.css'


// Prevent duplicate OAuth exchange requests

let pendingOAuthExchange = null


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


  // ==========================================
  // HANDLE GOOGLE AUTHENTICATION
  // ==========================================

  useEffect(() => {

    let active = true

    const params = new URLSearchParams(
      window.location.hash.slice(1)
    )

    const code = params.get('oauth_code')

    if (code && !pendingOAuthExchange) {

      window.history.replaceState(
        null,
        '',
        window.location.pathname + window.location.search
      )

      pendingOAuthExchange = exchangeOAuthCode(code)

    }

    const exchange = pendingOAuthExchange

    if (!exchange) return

    setLoading(true)
    setError('')

    async function completeGoogleLogin() {

      try {

        const response = await exchange

        if (active) {

          if (!response?.access_token) {
            throw new Error('Authentication token is missing.')
          }

          await onLogin(response.access_token)

        }

      } catch (err) {

        if (active) {
          setError(
            err.message || 'Google authentication failed.'
          )
        }

      } finally {

        if (active) {

          pendingOAuthExchange = null
          setLoading(false)

        }

      }

    }

    completeGoogleLogin()

    return () => {
      active = false
    }

  }, [onLogin])


  // ==========================================
  // HANDLE FORM INPUTS
  // ==========================================

  function handleChange(event) {

    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))

  }


  // ==========================================
  // EMAIL AND PASSWORD AUTHENTICATION
  // ==========================================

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

      setError(
        err.message || 'Authentication failed.'
      )

    } finally {

      setLoading(false)

    }

  }


  // ==========================================
  // START GOOGLE LOGIN
  // ==========================================

  function handleGoogleLogin() {

    setLoading(true)
    setError('')

    try {

      loginWithGoogle()

    } catch (err) {

      setError(
        err.message || 'Could not start Google login.'
      )

      setLoading(false)

    }

  }


  // ==========================================
  // AUTHENTICATION INTERFACE
  // ==========================================

  return (

    <div className="auth-container">

      <div className="auth-card">

        <h1>PlacementPath</h1>

        <h2>
          {isRegister
            ? 'Create your account'
            : 'Welcome back'}
        </h2>

        <p>
          Start your placement preparation journey.
        </p>

        {error && (
          <div className="auth-error">
            {error}
          </div>
        )}


        {/* Google authentication button */}

        <button
          type="button"
          className="google-auth-button"
          onClick={handleGoogleLogin}
          disabled={loading}
        >

          <svg
            width="20"
            height="20"
            viewBox="0 0 48 48"
            aria-hidden="true"
          >
            <path
              fill="#EA4335"
              d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
            />
            <path
              fill="#4285F4"
              d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6C44.4 38.04 46.98 31.9 46.98 24.55z"
            />
            <path
              fill="#FBBC05"
              d="M10.53 28.59A14.41 14.41 0 0 1 9.5 24c0-1.59.27-3.13.76-4.59l-7.7-6.19A23.9 23.9 0 0 0 0 24c0 3.87.93 7.53 2.56 10.78l7.97-6.19z"
            />
            <path
              fill="#34A853"
              d="M24 48c6.48 0 11.93-2.13 15.91-5.8l-7.73-6C30.03 37.65 27.25 38.5 24 38.5c-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
            />
          </svg>

          Continue with Google

        </button>


        <div className="auth-divider">
          <span>OR</span>
        </div>


        {/* Existing registration and login form */}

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

          <button
            type="submit"
            disabled={loading}
          >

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