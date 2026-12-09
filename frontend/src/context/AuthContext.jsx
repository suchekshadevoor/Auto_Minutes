import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { authApi, workspacesApi } from '../api/client'

const AuthContext = createContext({
  user: null,
  workspaces: [],
  activeWorkspace: null,
  loading: true,
  login: async () => {},
  register: async () => {},
  logout: async () => {},
  setActiveWorkspace: () => {},
  refreshSession: async () => {},
  createWorkspace: async () => {},
})

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [workspaces, setWorkspaces] = useState([])
  const [activeWorkspaceId, setActiveWorkspaceId] = useState(() => localStorage.getItem('autominutes_workspace') || '')
  const [loading, setLoading] = useState(true)

  const applyAuthData = useCallback((data) => {
    if (data?.access_token) {
      localStorage.setItem('autominutes_token', data.access_token)
    }
    setUser(data?.user || null)
    const wsList = data?.workspaces || []
    setWorkspaces(wsList)
    setActiveWorkspaceId((prev) => {
      if (prev && wsList.some((w) => w.id === prev)) return prev
      const firstId = wsList[0]?.id || ''
      if (firstId) localStorage.setItem('autominutes_workspace', firstId)
      return firstId
    })
  }, [])

  const refreshSession = useCallback(async () => {
    const token = localStorage.getItem('autominutes_token')
    if (!token) {
      setUser(null)
      setWorkspaces([])
      setLoading(false)
      return
    }
    try {
      const data = await authApi.me()
      applyAuthData(data)
    } catch {
      localStorage.removeItem('autominutes_token')
      setUser(null)
      setWorkspaces([])
    } finally {
      setLoading(false)
    }
  }, [applyAuthData])

  useEffect(() => {
    let active = true
    const token = localStorage.getItem('autominutes_token')
    if (token) {
      authApi
        .me()
        .then((data) => {
          if (active) applyAuthData(data)
        })
        .catch(() => {
          localStorage.removeItem('autominutes_token')
          if (active) {
            setUser(null)
            setWorkspaces([])
          }
        })
        .finally(() => {
          if (active) setLoading(false)
        })
    } else {
      Promise.resolve().then(() => {
        if (active) setLoading(false)
      })
    }
    const onUnauthorized = () => {
      setUser(null)
      setWorkspaces([])
    }
    window.addEventListener('autominutes:unauthorized', onUnauthorized)
    return () => {
      active = false
      window.removeEventListener('autominutes:unauthorized', onUnauthorized)
    }
  }, [applyAuthData])

  const login = async (credentials) => {
    const data = await authApi.login(credentials)
    applyAuthData(data)
    return data
  }

  const register = async (payload) => {
    const data = await authApi.register(payload)
    applyAuthData(data)
    return data
  }

  const logout = async () => {
    try {
      await authApi.logout()
    } catch {
      // ignore logout error on expired token
    }
    localStorage.removeItem('autominutes_token')
    setUser(null)
    setWorkspaces([])
  }

  const setActiveWorkspace = (wsId) => {
    setActiveWorkspaceId(wsId)
    localStorage.setItem('autominutes_workspace', wsId)
  }

  const createWorkspace = async (payload) => {
    const created = await workspacesApi.create(payload)
    setWorkspaces((prev) => [...prev, created])
    setActiveWorkspace(created.id)
    return created
  }

  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null

  return (
    <AuthContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        loading,
        login,
        register,
        logout,
        setActiveWorkspace,
        refreshSession,
        createWorkspace,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  return useContext(AuthContext)
}
