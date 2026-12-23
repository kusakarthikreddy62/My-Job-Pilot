import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { setTokenProvider } from './api.ts'

/**
 * Sign-in is kept in this one file so it is easy to change.
 *  - VITE_AUTH_MODE=dev      : no real sign-in; a local test user (local development only).
 *  - VITE_AUTH_MODE=firebase : Google and email/password sign-in through Firebase; the backend verifies the ID token.
 */
const MODE = (import.meta.env.VITE_AUTH_MODE as string | undefined) ?? 'dev'

export interface AppUser {
  uid: string
  name: string
  email: string | null
}
interface AuthState {
  user: AppUser | null
  loading: boolean
  mode: string
  signIn: () => Promise<void>
  signInWithEmail: (email: string, password: string) => Promise<void>
  createAccount: (email: string, password: string) => Promise<void>
  sendPasswordReset: (email: string) => Promise<void>
  signOut: () => Promise<void>
}
const Ctx = createContext<AuthState>({
   user: null,
   loading: true,
   mode: MODE,
   signIn: async () => {},
   signInWithEmail: async () => {},
   createAccount: async () => {},
   sendPasswordReset: async () => {},
   signOut: async () => {},
})

// Firebase is imported lazily so dev mode needs no Firebase setup at all.
async function firebaseModules() {
  const [{ initializeApp, getApps }, authMod] = await Promise.all([import('firebase/app'), import('firebase/auth')])
  const app = getApps()[0] ?? initializeApp({
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    appId: import.meta.env.VITE_FIREBASE_APP_ID,
  })
  return { auth: authMod.getAuth(app), authMod }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AppUser | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (MODE === 'dev') {
      setTokenProvider(async () => null)
      try {
        setUser(localStorage.getItem('jobpilot-dev-signed-in') === '1' ? { uid: 'dev-user', name: 'Local Test User', email: null } : null)
      } catch {
        setUser(null)
      }
      setLoading(false)
      return
    }
    let unsub: (() => void) | undefined
    let cancelled = false
    firebaseModules()
      .then(({ auth, authMod }) => {
        if (cancelled) return
        setTokenProvider(async () => (auth.currentUser ? auth.currentUser.getIdToken() : null))
        unsub = authMod.onAuthStateChanged(auth, (u) => {
          setUser(u ? { uid: u.uid, name: u.displayName ?? 'Signed-in user', email: u.email } : null)
          setLoading(false)
        })
      })
      .catch(() => setLoading(false))
    return () => {
      cancelled = true
      unsub?.()
    }
  }, [])

  const signIn = useCallback(async () => {
    if (MODE === 'dev') {
      try {
        localStorage.setItem('jobpilot-dev-signed-in', '1')
      } catch {
        /* ignore */
      }
      setUser({ uid: 'dev-user', name: 'Local Test User', email: null })
      return
    }
    const { auth, authMod } = await firebaseModules()
    await authMod.signInWithPopup(auth, new authMod.GoogleAuthProvider())
  }, [])

  const signInWithEmail = useCallback(async (email: string, password: string) => {
    if (MODE === 'dev') {
      throw new Error('Email/password authentication is unavailable in local development mode.')
    }
    const { auth, authMod } = await firebaseModules()
    await authMod.signInWithEmailAndPassword(auth, email, password)
  }, [])

  const createAccount = useCallback(async (email: string, password: string) => {
    if (MODE === 'dev') {
      throw new Error('Email/password authentication is unavailable in local development mode.')
    }
    const { auth, authMod } = await firebaseModules()
    await authMod.createUserWithEmailAndPassword(auth, email, password)
  }, [])

  const sendPasswordReset = useCallback(async (email: string) => {
    if (MODE === 'dev') {
      throw new Error('Email/password authentication is unavailable in local development mode.')
    }
    const { auth, authMod } = await firebaseModules()
    await authMod.sendPasswordResetEmail(auth, email)
  }, [])

  const signOut = useCallback(async () => {
    if (MODE === 'dev') {
      try {
        localStorage.removeItem('jobpilot-dev-signed-in')
      } catch {
        /* ignore */
      }
      setUser(null)
      return
    }
    const { auth, authMod } = await firebaseModules()
    await authMod.signOut(auth)
  }, [])

  const value = useMemo(() => ({
    user,
    loading,
    mode: MODE,
    signIn,
    signInWithEmail,
    createAccount,
    sendPasswordReset,
    signOut,
  }), [user, loading, signIn, signInWithEmail, createAccount, sendPasswordReset, signOut])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(Ctx)
