import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Calendar, CheckCircle2, Edit3, Kanban, List, Search, Trash2 } from 'lucide-react'
import { extractErrorMessage, tasksApi } from '../api/client'
import { Badge, Button, Card, EmptyState, ErrorState, Modal, StatCard } from '../components/UI'
import { useToast } from '../context/ToastContext'

const COLUMNS = [
  { id: 'open', title: 'Open', badge: 'warning' },
  { id: 'in_progress', title: 'In Progress', badge: 'indigo' },
  { id: 'done', title: 'Done', badge: 'success' },
]

export default function TasksPage() {
  const { toast } = useToast()
  const [tasks, setTasks] = useState([])
  const [stats, setStats] = useState(null)
  const [view, setView] = useState('kanban')
  const [search, setSearch] = useState('')
  const [priorityFilter, setPriorityFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [overdueOnly, setOverdueOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [editingTask, setEditingTask] = useState(null)
  const [editForm, setEditForm] = useState({ task: '', owner: '', deadline: '', due_date: '', priority: 'medium', status: 'open', confirmed: false })
  const [saving, setSaving] = useState(false)

  const loadTasks = async () => {
    setLoading(true)
    setError('')
    try {
      const [rows, st] = await Promise.all([tasksApi.list({}), tasksApi.stats()])
      setTasks(rows)
      setStats(st)
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load tasks'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    Promise.all([tasksApi.list({}), tasksApi.stats()])
      .then(([rows, st]) => {
        if (!active) return
        setTasks(rows)
        setStats(st)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, 'Failed to load tasks'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const filteredTasks = useMemo(() => {
    return tasks.filter((t) => {
      if (statusFilter !== 'all' && t.status !== statusFilter) return false
      if (priorityFilter !== 'all' && t.priority !== priorityFilter) return false
      if (overdueOnly && !t.is_overdue) return false
      if (search.trim()) {
        const q = search.trim().toLowerCase()
        return (
          t.task.toLowerCase().includes(q) ||
          t.owner.toLowerCase().includes(q) ||
          t.meeting_title.toLowerCase().includes(q)
        )
      }
      return true
    })
  }, [tasks, statusFilter, priorityFilter, overdueOnly, search])

  const updateTaskStatus = async (taskId, nextStatus) => {
    try {
      const updated = await tasksApi.update(taskId, { status: nextStatus })
      setTasks((prev) => prev.map((t) => (t.id === taskId ? updated : t)))
      const st = await tasksApi.stats()
      setStats(st)
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const openEdit = (t) => {
    setEditingTask(t)
    setEditForm({
      task: t.task,
      owner: t.owner,
      deadline: t.deadline || '',
      due_date: t.due_date || '',
      priority: t.priority,
      status: t.status,
      confirmed: t.confirmed,
    })
  }

  const handleSaveEdit = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const updated = await tasksApi.update(editingTask.id, {
        ...editForm,
        deadline: editForm.deadline || null,
        due_date: editForm.due_date || null,
      })
      setTasks((prev) => prev.map((t) => (t.id === editingTask.id ? updated : t)))
      setStats(await tasksApi.stats())
      setEditingTask(null)
      toast({ title: 'Task updated', type: 'success' })
    } catch (err) {
      toast({ title: 'Update failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (taskId) => {
    try {
      await tasksApi.remove(taskId)
      setTasks((prev) => prev.filter((t) => t.id !== taskId))
      setStats(await tasksApi.stats())
      toast({ title: 'Task removed', type: 'info' })
    } catch (err) {
      toast({ title: 'Delete failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const groupedByDate = useMemo(() => {
    const groups = {}
    filteredTasks.forEach((t) => {
      const key = t.due_date || t.deadline || 'Unscheduled'
      if (!groups[key]) groups[key] = []
      groups[key].push(t)
    })
    return Object.entries(groups).sort(([a], [b]) => a.localeCompare(b))
  }, [filteredTasks])

  if (loading) return <div className="h-80 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/40" />
  if (error) return <ErrorState message={error} onRetry={loadTasks} />

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold">Task Management & Follow-Ups</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Review AI-extracted assignments, confirm owners & deadlines, and track completion across meetings.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0e1424] p-1">
          {[
            { id: 'kanban', label: 'Kanban', icon: Kanban },
            { id: 'list', label: 'List', icon: List },
            { id: 'calendar', label: 'Calendar', icon: Calendar },
          ].map((v) => {
            const Icon = v.icon
            return (
              <button
                key={v.id}
                onClick={() => setView(v.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  view === v.id ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {v.label}
              </button>
            )
          })}
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard title="Total Tasks" value={stats?.total || 0} color="indigo" />
        <StatCard title="Open & Active" value={(stats?.open_count || 0) + (stats?.in_progress_count || 0)} color="amber" />
        <StatCard title="Overdue" value={stats?.overdue_count || 0} color="rose" />
        <StatCard title="Completion Rate" value={`${stats?.completion_rate || 0}%`} subtitle={`${stats?.done_count || 0} completed`} color="emerald" />
      </div>

      {/* Filters */}
      <Card className="flex flex-wrap items-center gap-3 p-4">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search tasks, owners, or meetings..."
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="all">All Priorities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="all">All Statuses</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="done">Done</option>
        </select>
        <label className="inline-flex items-center gap-2 text-xs font-medium">
          <input type="checkbox" checked={overdueOnly} onChange={(e) => setOverdueOnly(e.target.checked)} />
          Overdue only
        </label>
      </Card>

      {filteredTasks.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No tasks match your filters"
          description="Action items extracted from your processed meetings will appear here automatically."
        />
      ) : view === 'kanban' ? (
        <div className="grid gap-5 lg:grid-cols-3">
          {COLUMNS.map((col) => {
            const colItems = filteredTasks.filter((t) => t.status === col.id)
            return (
              <Card key={col.id} className="flex flex-col bg-slate-100/50 dark:bg-[#0b101d] p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="font-display text-sm font-semibold">{col.title}</h3>
                  <Badge variant={col.badge}>{colItems.length}</Badge>
                </div>
                <div className="space-y-3">
                  {colItems.map((t) => (
                    <Card key={t.id} className="p-4 space-y-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-semibold">{t.task}</p>
                        <button onClick={() => openEdit(t)} className="text-slate-400 hover:text-indigo-500" aria-label="Edit task">
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        <Badge variant={t.priority === 'high' ? 'danger' : t.priority === 'medium' ? 'warning' : 'info'}>
                          {t.priority}
                        </Badge>
                        {t.is_overdue && <Badge variant="danger">Overdue</Badge>}
                        <Badge variant={t.confirmed ? 'success' : 'neutral'}>
                          {t.confirmed ? 'Confirmed' : 'Unconfirmed'}
                        </Badge>
                      </div>
                      <p className="text-xs text-slate-500">
                        Owner: <span className="font-medium text-slate-700 dark:text-slate-200">{t.owner}</span> • Due: {t.deadline || t.due_date || 'None'}
                      </p>
                      <Link to={`/app/meetings/${t.meeting_id}`} className="block truncate text-[11px] font-medium text-indigo-500 hover:underline">
                        Meeting: {t.meeting_title}
                      </Link>
                      <div className="flex items-center justify-between border-t border-slate-200 dark:border-slate-800 pt-2">
                        <select
                          value={t.status}
                          onChange={(e) => updateTaskStatus(t.id, e.target.value)}
                          className="rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-2 py-1 text-xs"
                        >
                          <option value="open">Open</option>
                          <option value="in_progress">In Progress</option>
                          <option value="done">Done</option>
                        </select>
                        <button onClick={() => handleDelete(t.id)} className="text-slate-400 hover:text-rose-500" aria-label="Delete task">
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </Card>
                  ))}
                </div>
              </Card>
            )
          })}
        </div>
      ) : view === 'list' ? (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
              <tr>
                <th className="p-4">Task</th>
                <th className="p-4">Meeting</th>
                <th className="p-4">Owner</th>
                <th className="p-4">Deadline</th>
                <th className="p-4">Priority</th>
                <th className="p-4">Status</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filteredTasks.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50 dark:hover:bg-slate-900/40">
                  <td className="p-4 font-medium">{t.task}</td>
                  <td className="p-4 text-xs">
                    <Link to={`/app/meetings/${t.meeting_id}`} className="text-indigo-500 hover:underline">
                      {t.meeting_title}
                    </Link>
                  </td>
                  <td className="p-4 text-xs">{t.owner}</td>
                  <td className="p-4 text-xs">
                    {t.deadline || t.due_date || 'Unconfirmed'}
                    {t.is_overdue && <Badge variant="danger" className="ml-2">Overdue</Badge>}
                  </td>
                  <td className="p-4">
                    <Badge variant={t.priority === 'high' ? 'danger' : 'warning'}>{t.priority}</Badge>
                  </td>
                  <td className="p-4">
                    <select
                      value={t.status}
                      onChange={(e) => updateTaskStatus(t.id, e.target.value)}
                      className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1 text-xs"
                    >
                      <option value="open">Open</option>
                      <option value="in_progress">In Progress</option>
                      <option value="done">Done</option>
                    </select>
                  </td>
                  <td className="p-4 text-right">
                    <div className="inline-flex gap-1">
                      <Button variant="ghost" size="sm" onClick={() => openEdit(t)}>Edit</Button>
                      <Button variant="ghost" size="sm" onClick={() => handleDelete(t.id)}>
                        <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      ) : (
        <div className="space-y-4">
          {groupedByDate.map(([dateLabel, items]) => (
            <Card key={dateLabel} className="p-5">
              <h3 className="font-display text-sm font-semibold text-indigo-500">{dateLabel}</h3>
              <div className="mt-3 space-y-2">
                {items.map((t) => (
                  <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 dark:border-slate-800 p-3">
                    <div>
                      <p className="text-sm font-medium">{t.task}</p>
                      <p className="text-xs text-slate-500">{t.owner} • {t.meeting_title}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {t.is_overdue && <Badge variant="danger">Overdue</Badge>}
                      <Badge variant={t.status === 'done' ? 'success' : 'indigo'}>{t.status}</Badge>
                      <Button variant="secondary" size="sm" onClick={() => openEdit(t)}>Edit</Button>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={!!editingTask} onClose={() => setEditingTask(null)} title="Edit Task Assignment">
        <form onSubmit={handleSaveEdit} className="space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Task Name</label>
            <input
              type="text"
              required
              value={editForm.task}
              onChange={(e) => setEditForm((p) => ({ ...p, task: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Assigned Person</label>
              <input
                type="text"
                value={editForm.owner}
                onChange={(e) => setEditForm((p) => ({ ...p, owner: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Priority</label>
              <select
                value={editForm.priority}
                onChange={(e) => setEditForm((p) => ({ ...p, priority: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Deadline Label</label>
              <input
                type="text"
                value={editForm.deadline}
                onChange={(e) => setEditForm((p) => ({ ...p, deadline: e.target.value }))}
                placeholder="e.g. Next Friday"
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Due Date (ISO)</label>
              <input
                type="date"
                value={editForm.due_date}
                onChange={(e) => setEditForm((p) => ({ ...p, due_date: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={editForm.confirmed}
              onChange={(e) => setEditForm((p) => ({ ...p, confirmed: e.target.checked }))}
            />
            Confirm AI-extracted assignment
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setEditingTask(null)}>Cancel</Button>
            <Button type="submit" loading={saving}>Save Task</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
