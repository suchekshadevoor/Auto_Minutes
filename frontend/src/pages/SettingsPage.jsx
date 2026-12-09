import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { HardDrive, Plus, Save, ShieldAlert, Trash2 } from 'lucide-react'
import { extractErrorMessage, settingsApi } from '../api/client'
import { Button, Card, ConfirmDialog, ErrorState } from '../components/UI'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { useToast } from '../context/ToastContext'

function formatBytes(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export default function SettingsPage() {
  const { user, logout, refreshSession, createWorkspace } = useAuth()
  const { theme, setTheme } = useTheme()
  const { toast } = useToast()
  const navigate = useNavigate()

  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    organization: user?.organization || '',
    theme: theme,
    default_language: 'English',
    email_notifications: false,
    in_app_notifications: true,
    deadline_reminders: true,
    default_summary_length: 'detailed',
    default_org_name: '',
    retain_raw_files: true,
  })
  const [storage, setStorage] = useState(null)
  const [newWsName, setNewWsName] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const userName = user?.full_name || ''
  const userOrg = user?.organization || ''

  useEffect(() => {
    let active = true
    Promise.all([settingsApi.get(), settingsApi.storage()])
      .then(([s, st]) => {
        if (!active) return
        setForm((prev) => ({
          ...prev,
          ...s,
          full_name: userName,
          organization: userOrg,
        }))
        setStorage(st)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, 'Failed to load settings'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [userName, userOrg])

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const updated = await settingsApi.update(form)
      setTheme(updated.theme)
      await refreshSession()
      toast({ title: 'Settings saved', type: 'success' })
    } catch (err) {
      toast({ title: 'Save failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const handleCreateWorkspace = async (e) => {
    e.preventDefault()
    if (!newWsName.trim()) return
    try {
      await createWorkspace({ name: newWsName.trim(), organization: form.organization })
      setNewWsName('')
      toast({ title: 'Workspace created and selected', type: 'success' })
    } catch (err) {
      toast({ title: 'Workspace error', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleDeleteAccount = async () => {
    setDeleting(true)
    try {
      await settingsApi.deleteAccount()
      await logout()
      toast({ title: 'Account and all data deleted', type: 'info' })
      navigate('/')
    } catch (err) {
      toast({ title: 'Deletion failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setDeleting(false)
    }
  }

  if (loading) return <div className="h-80 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/40" />
  if (error) return <ErrorState message={error} />

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Settings & Privacy</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Manage your profile, workspaces, appearance, notifications, and storage.
        </p>
      </div>

      <form onSubmit={handleSave} className="grid gap-6 lg:grid-cols-3">
        <Card className="space-y-4 p-6 lg:col-span-2">
          <h2 className="font-display text-base font-semibold">Profile & Preferences</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Full Name</label>
              <input
                type="text"
                value={form.full_name}
                onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Organization</label>
              <input
                type="text"
                value={form.organization}
                onChange={(e) => setForm((p) => ({ ...p, organization: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Appearance Theme</label>
              <select
                value={form.theme}
                onChange={(e) => {
                  setForm((p) => ({ ...p, theme: e.target.value }))
                  setTheme(e.target.value)
                }}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="dark">Dark Mode</option>
                <option value="light">Light Mode</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Default Language</label>
              <select
                value={form.default_language}
                onChange={(e) => setForm((p) => ({ ...p, default_language: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                {['English', 'Spanish', 'French', 'German', 'Hindi', 'Japanese'].map((l) => (
                  <option key={l} value={l}>{l}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-2.5 border-t border-slate-200 dark:border-slate-800 pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Notifications & Privacy</h3>
            {[
              ['in_app_notifications', 'In-app processing notifications'],
              ['deadline_reminders', 'Deadline & overdue task reminders'],
              ['retain_raw_files', 'Retain uploaded media files in private storage'],
            ].map(([key, label]) => (
              <label key={key} className="flex items-center gap-2.5 text-sm">
                <input
                  type="checkbox"
                  checked={!!form[key]}
                  onChange={(e) => setForm((p) => ({ ...p, [key]: e.target.checked }))}
                />
                {label}
              </label>
            ))}
          </div>

          <div className="pt-2">
            <Button type="submit" loading={saving}>
              <Save className="h-4 w-4" />
              Save Settings
            </Button>
          </div>
        </Card>

        <div className="space-y-6">
          <Card className="p-6 space-y-3">
            <div className="flex items-center gap-2">
              <HardDrive className="h-5 w-5 text-indigo-500" />
              <h2 className="font-display text-base font-semibold">Storage Usage</h2>
            </div>
            <div className="space-y-1.5 text-sm">
              <p className="flex justify-between">
                <span className="text-slate-500">Uploaded Files ({storage?.total_files || 0})</span>
                <span className="font-semibold">{formatBytes(storage?.uploads_bytes)}</span>
              </p>
              <p className="flex justify-between">
                <span className="text-slate-500">Generated Outputs ({storage?.total_outputs || 0})</span>
                <span className="font-semibold">{formatBytes(storage?.outputs_bytes)}</span>
              </p>
              <p className="flex justify-between border-t border-slate-200 dark:border-slate-800 pt-2">
                <span className="font-semibold">Total Used</span>
                <span className="font-bold text-indigo-500">{formatBytes(storage?.total_bytes)}</span>
              </p>
            </div>
          </Card>

          <Card className="p-6 space-y-3 border-rose-500/30">
            <div className="flex items-center gap-2 text-rose-500">
              <ShieldAlert className="h-5 w-5" />
              <h2 className="font-display text-base font-semibold">Danger Zone</h2>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Permanently delete your account, workspaces, meetings, uploaded files, and generated outputs.
            </p>
            <Button variant="danger" size="sm" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="h-4 w-4" />
              Delete Account & All Data
            </Button>
          </Card>
        </div>
      </form>

      <Card className="p-6">
        <h2 className="font-display text-base font-semibold">Create Additional Workspace</h2>
        <form onSubmit={handleCreateWorkspace} className="mt-3 flex max-w-md gap-2">
          <input
            type="text"
            value={newWsName}
            onChange={(e) => setNewWsName(e.target.value)}
            placeholder="e.g. Research Lab Team"
            className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          />
          <Button type="submit" variant="secondary">
            <Plus className="h-4 w-4" />
            Create
          </Button>
        </form>
      </Card>

      <ConfirmDialog
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onConfirm={handleDeleteAccount}
        loading={deleting}
        danger
        title="Delete Account & Data"
        message="This will permanently erase your user account, workspaces, meetings, files, and generated deliverables. This action cannot be undone."
        confirmLabel="Yes, Delete Everything"
      />
    </div>
  )
}
