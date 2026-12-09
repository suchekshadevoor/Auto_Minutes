import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Archive, ArchiveRestore, FileText, Plus, Search, Trash2 } from 'lucide-react'
import { extractErrorMessage, meetingsApi } from '../api/client'
import { Badge, Button, Card, ConfirmDialog, EmptyState, ErrorState } from '../components/UI'
import { useToast } from '../context/ToastContext'

export default function HistoryPage() {
  const { toast } = useToast()
  const navigate = useNavigate()

  const [meetings, setMeetings] = useState([])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [sort, setSort] = useState('newest')
  const [showArchived, setShowArchived] = useState(false)
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const loadHistory = async () => {
    setLoading(true)
    setError('')
    try {
      const rows = await meetingsApi.list({
        search: search || undefined,
        meeting_type: category,
        status: statusFilter,
        archived: showArchived,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        sort,
      })
      setMeetings(rows)
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load meeting history'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    meetingsApi
      .list({
        search: search || undefined,
        meeting_type: category,
        status: statusFilter,
        archived: showArchived,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        sort,
      })
      .then((rows) => {
        if (active) setMeetings(rows)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, 'Failed to load meeting history'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category, statusFilter, sort, showArchived, dateFrom, dateTo])

  const handleToggleArchive = async (m) => {
    try {
      await meetingsApi.update(m.id, { archived: !m.archived })
      setMeetings((prev) => prev.filter((x) => x.id !== m.id))
      toast({ title: m.archived ? 'Meeting restored' : 'Meeting archived', type: 'info' })
    } catch (err) {
      toast({ title: 'Action failed', description: extractErrorMessage(err), type: 'error' })
    }
  }

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await meetingsApi.remove(deleteTarget.id)
      setMeetings((prev) => prev.filter((m) => m.id !== deleteTarget.id))
      setDeleteTarget(null)
      toast({ title: 'Meeting deleted permanently', type: 'info' })
    } catch (err) {
      toast({ title: 'Delete failed', description: extractErrorMessage(err), type: 'error' })
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold">Meeting History</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Search, filter, archive, or reopen any processed meeting workspace.
          </p>
        </div>
        <Button onClick={() => navigate('/app/new-meeting')}>
          <Plus className="h-4 w-4" />
          New Meeting
        </Button>
      </div>

      {/* Filters */}
      <Card className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2 flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadHistory()}
              placeholder="Search title, participant, summary..."
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 py-2 pl-9 pr-3 text-sm"
            />
          </div>
          <Button variant="secondary" onClick={loadHistory}>Go</Button>
        </div>

        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="all">All Categories</option>
          <option value="General">General</option>
          <option value="Sprint Planning">Sprint Planning</option>
          <option value="Board Meeting">Board Meeting</option>
          <option value="Client Call">Client Call</option>
          <option value="Academic Lecture">Academic Lecture</option>
          <option value="Research Review">Research Review</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="all">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="failed">Failed</option>
          <option value="draft">Draft</option>
        </select>

        <select
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="newest">Newest First</option>
          <option value="oldest">Oldest First</option>
          <option value="title">Title (A-Z)</option>
          <option value="duration">Longest Duration</option>
        </select>

        <div className="flex items-center justify-between gap-2">
          <label className="inline-flex items-center gap-2 text-xs font-medium">
            <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
            Archived
          </label>
          <div className="flex items-center gap-1">
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              title="From date"
              className="w-28 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-1.5 py-1 text-xs"
            />
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              title="To date"
              className="w-28 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-1.5 py-1 text-xs"
            />
          </div>
        </div>
      </Card>

      {loading ? (
        <div className="h-64 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800/40" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadHistory} />
      ) : meetings.length === 0 ? (
        <EmptyState
          icon={FileText}
          title={showArchived ? 'No archived meetings' : 'No meetings found'}
          description="Create a new meeting or adjust your search and filter criteria."
          action={!showArchived && <Button onClick={() => navigate('/app/new-meeting')}>Create Meeting</Button>}
        />
      ) : (
        <div className="grid gap-4">
          {meetings.map((m) => (
            <Card key={m.id} hover className="p-5">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/app/meetings/${m.id}`}
                      className="font-display text-base font-semibold text-slate-900 dark:text-white hover:text-indigo-500"
                    >
                      {m.title}
                    </Link>
                    <Badge variant={m.status === 'completed' ? 'success' : m.status === 'failed' ? 'danger' : 'indigo'}>
                      {m.status}
                    </Badge>
                    <Badge variant="neutral">{m.meeting_type}</Badge>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Date: {m.meeting_date || 'N/A'} • {m.files_count} file(s) • {m.decisions_count} decision(s) •{' '}
                    {m.action_items_count} action item(s) • {m.outputs_count} export(s)
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  <Button variant="secondary" size="sm" onClick={() => navigate(`/app/meetings/${m.id}`)}>
                    Open Workspace
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleToggleArchive(m)}
                    title={m.archived ? 'Restore meeting' : 'Archive meeting'}
                  >
                    {m.archived ? <ArchiveRestore className="h-4 w-4" /> : <Archive className="h-4 w-4" />}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setDeleteTarget(m)}
                    title="Delete meeting"
                  >
                    <Trash2 className="h-4 w-4 text-rose-500" />
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        loading={deleting}
        danger
        title="Delete Meeting Permanently"
        message={`Are you sure you want to permanently delete "${deleteTarget?.title}" along with all uploaded files, transcripts, tasks, and generated outputs?`}
        confirmLabel="Delete Permanently"
      />
    </div>
  )
}
