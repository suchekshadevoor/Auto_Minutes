import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import {
  ArrowRight,
  Bot,
  Briefcase,
  CheckCircle2,
  Circle,
  FileAudio,
  FileText,
  FileVideo,
  GraduationCap,
  Image as ImageIcon,
  Layers,
  Moon,
  Presentation,
  Sparkles,
  Sun,
  UploadCloud,
} from 'lucide-react'
import BrandLogo from '../components/BrandLogo'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'

const EXAMPLES = [
  {
    id: 'team',
    label: 'Team Weekly Sync',
    files: ['team_call.mp3', 'roadmap_slides.pptx'],
    summary:
      'The team agreed to launch the new customer portal on March 15. Marketing will prepare the welcome email, and Design will share the final mobile screens on Friday.',
    tasks: [
      { id: 'e1', text: 'Prepare welcome email for new users', who: 'Tom', when: 'Mar 1' },
      { id: 'e2', text: 'Share final mobile design screens', who: 'Priya', when: 'Friday' },
      { id: 'e3', text: 'Run final checklist before launch', who: 'Sarah', when: 'Mar 10' },
    ],
    question: 'When is the launch date?',
    answer: 'The team agreed to launch the customer portal on March 15.',
  },
  {
    id: 'class',
    label: 'Class Lecture',
    files: ['biology_lecture.mp4', 'chapter4_notes.pdf'],
    summary:
      'Covered how cells convert glucose into energy across three stages, key vocabulary for Friday’s quiz, and two lab experiments due next week.',
    tasks: [
      { id: 'c1', text: 'Review Chapter 4 study guide before quiz', who: 'Students', when: 'Friday' },
      { id: 'c2', text: 'Submit Lab Worksheet #3', who: 'Class Group', when: 'Next Tue' },
    ],
    question: 'What is due next week?',
    answer: 'Lab Worksheet #3 is due next Tuesday, and the Chapter 4 quiz is on Friday.',
  },
  {
    id: 'client',
    label: 'Client Call',
    files: ['client_review.m4a', 'whiteboard_photo.png'],
    summary:
      'Client approved the Phase 1 website layout and requested two extra languages for the Help Center. Follow-up proposal will be sent tomorrow.',
    tasks: [
      { id: 'cl1', text: 'Send updated timeline & quote to client', who: 'Alex', when: 'Tomorrow' },
      { id: 'cl2', text: 'Add Spanish & French Help Center pages', who: 'Team', when: 'Phase 2' },
    ],
    question: 'What did the client approve?',
    answer: 'The client approved the Phase 1 website layout and asked to add two languages in Phase 2.',
  },
]

const STEPS = [
  {
    num: '1',
    title: 'Upload Your Files',
    desc: 'Drop in an audio recording, video, slides, PDF, Word doc, or even a photo of a whiteboard.',
    icon: UploadCloud,
    color: 'bg-indigo-500/10 text-indigo-500',
  },
  {
    num: '2',
    title: 'AI Organizes Everything',
    desc: 'AUTO MINUTES writes the transcript, highlights key decisions, and lists who needs to do what.',
    icon: Sparkles,
    color: 'bg-violet-500/10 text-violet-500',
  },
  {
    num: '3',
    title: 'Download & Ask Questions',
    desc: 'Save reports as PDF, Word, Slides, Audio, or Video—or ask the AI assistant anything anytime.',
    icon: CheckCircle2,
    color: 'bg-emerald-500/10 text-emerald-500',
  },
]

const INPUTS = [
  { label: 'Voice & Audio', sub: 'MP3, WAV, M4A', icon: FileAudio, tone: 'text-indigo-500 bg-indigo-500/10' },
  { label: 'Meeting Videos', sub: 'MP4, MOV', icon: FileVideo, tone: 'text-violet-500 bg-violet-500/10' },
  { label: 'Documents', sub: 'PDF, Word, Text', icon: FileText, tone: 'text-sky-500 bg-sky-500/10' },
  { label: 'Slide Decks', sub: 'PowerPoint', icon: Presentation, tone: 'text-emerald-500 bg-emerald-500/10' },
  { label: 'Board Photos', sub: 'JPG, PNG', icon: ImageIcon, tone: 'text-amber-500 bg-amber-500/10' },
]

const OUTPUTS = [
  'PDF Meeting Report',
  'Word Document (.docx)',
  'PowerPoint Slides (.pptx)',
  'Audio Summary',
  'Video Recap (.mp4)',
  'Action-Item Checklist',
]

const WAVE_BARS = [35, 65, 90, 50, 80, 45, 95, 60, 75, 40, 85, 55]

export default function LandingPage() {
  const { user } = useAuth()
  const { theme, toggleTheme } = useTheme()

  const [exampleIdx, setExampleIdx] = useState(0)
  const [previewTab, setPreviewTab] = useState('summary')
  const [doneMap, setDoneMap] = useState({})

  const current = EXAMPLES[exampleIdx]

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#070b14] text-slate-900 dark:text-slate-100">
      {/* Clean Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/85 dark:bg-[#070b14]/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center">
            <BrandLogo />
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-600 dark:text-slate-300">
            <a href="#preview" className="hover:text-indigo-500 transition-colors">Live Example</a>
            <a href="#how-it-works" className="hover:text-indigo-500 transition-colors">How It Works</a>
            <a href="#formats" className="hover:text-indigo-500 transition-colors">Formats</a>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-xl border border-slate-200 dark:border-slate-800 p-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {user ? (
              <Link
                to="/app/dashboard"
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 transition-colors"
              >
                Open Workspace <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-xl px-3.5 py-2 text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 transition-colors"
                >
                  Get Started <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Friendly Hero */}
      <section className="relative overflow-hidden px-4 pb-14 pt-14 sm:px-6 lg:pt-20">
        <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[440px] bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.18),transparent_70%)]" />
        <div className="mx-auto max-w-4xl text-center">
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
            <span className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1 text-xs font-semibold text-indigo-600 dark:text-indigo-300">
              <Sparkles className="h-3.5 w-3.5" />
              Simple AI Meeting Assistant for Everyone
            </span>
            <h1 className="mt-5 font-display text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-6xl">
              Your Meetings.{' '}
              <span className="bg-gradient-to-r from-indigo-500 via-violet-500 to-sky-400 bg-clip-text text-transparent">
                Intelligently Organized.
              </span>
            </h1>
            <p className="mx-auto mt-5 max-w-2xl text-base text-slate-600 dark:text-slate-300 sm:text-lg">
              Stop writing meeting notes by hand. Upload any recording, slides, PDF, or photo—and instantly get clear
              summaries, action items, and ready-to-share reports.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link
                to={user ? '/app/new-meeting' : '/register'}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 hover:bg-indigo-500 transition-all"
              >
                {user ? 'Upload a Meeting' : 'Start Free Workspace'}
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-6 py-3 text-sm font-semibold text-slate-800 dark:text-slate-100 hover:border-indigo-500/50 transition-colors"
              >
                See How It Works
              </a>
            </div>
          </motion.div>
        </div>

        {/* Simple Interactive Example Card */}
        <div id="preview" className="mx-auto mt-14 max-w-5xl">
          <div className="overflow-hidden rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0d1425] shadow-xl">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#090f1d] px-5 py-3.5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                Try a sample meeting below:
              </span>
              <div className="flex flex-wrap gap-2">
                {EXAMPLES.map((ex, idx) => (
                  <button
                    key={ex.id}
                    type="button"
                    onClick={() => setExampleIdx(idx)}
                    className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition-all ${
                      exampleIdx === idx
                        ? 'bg-indigo-600 text-white shadow-sm'
                        : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:text-indigo-500'
                    }`}
                  >
                    {ex.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid md:grid-cols-12">
              {/* Left: What you upload */}
              <div className="border-b md:border-b-0 md:border-r border-slate-200 dark:border-slate-800 p-6 md:col-span-5 space-y-4">
                <p className="text-xs font-bold uppercase tracking-wider text-indigo-500">What You Upload</p>
                <div className="flex h-14 items-center justify-between gap-1.5 rounded-2xl bg-indigo-500/10 px-4">
                  {WAVE_BARS.map((h, i) => (
                    <motion.div
                      key={i}
                      animate={{ height: [`${h * 0.45}%`, `${h}%`, `${h * 0.5}%`] }}
                      transition={{ duration: 1.4 + (i % 3) * 0.25, repeat: Infinity, ease: 'easeInOut' }}
                      className="w-1.5 rounded-full bg-gradient-to-t from-indigo-600 to-sky-400"
                    />
                  ))}
                </div>
                <div className="space-y-2">
                  {current.files.map((f) => (
                    <div
                      key={f}
                      className="flex items-center gap-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 px-3.5 py-2.5 text-xs font-medium"
                    >
                      <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                      <span>{f}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Right: What you get */}
              <div className="p-6 md:col-span-7 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-bold uppercase tracking-wider text-emerald-500">What You Get</p>
                  <div className="flex gap-1.5">
                    {[
                      { id: 'summary', label: 'Summary' },
                      { id: 'tasks', label: 'Action Items' },
                      { id: 'ask', label: 'Ask AI' },
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setPreviewTab(tab.id)}
                        className={`rounded-lg px-3 py-1 text-xs font-semibold transition-colors ${
                          previewTab === tab.id
                            ? 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-300'
                            : 'text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>
                </div>

                <AnimatePresence mode="wait">
                  <motion.div
                    key={`${current.id}-${previewTab}`}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.18 }}
                  >
                    {previewTab === 'summary' && (
                      <div className="rounded-2xl bg-slate-50 dark:bg-slate-900/70 p-4 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                        {current.summary}
                      </div>
                    )}

                    {previewTab === 'tasks' && (
                      <div className="space-y-2">
                        {current.tasks.map((t) => {
                          const done = !!doneMap[t.id]
                          return (
                            <button
                              key={t.id}
                              type="button"
                              onClick={() => setDoneMap((p) => ({ ...p, [t.id]: !p[t.id] }))}
                              className="flex w-full items-center justify-between gap-3 rounded-xl border border-slate-200 dark:border-slate-800 px-3.5 py-2.5 text-left hover:border-indigo-500/40"
                            >
                              <span className="flex items-center gap-2.5 text-xs font-medium">
                                {done ? (
                                  <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                                ) : (
                                  <Circle className="h-4 w-4 text-slate-400 shrink-0" />
                                )}
                                <span className={done ? 'line-through text-slate-400' : ''}>{t.text}</span>
                              </span>
                              <span className="shrink-0 text-[11px] font-semibold text-indigo-500">
                                {t.who} • {t.when}
                              </span>
                            </button>
                          )
                        })}
                      </div>
                    )}

                    {previewTab === 'ask' && (
                      <div className="space-y-3">
                        <div className="rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-medium text-white">
                          You asked: “{current.question}”
                        </div>
                        <div className="flex items-start gap-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/70 p-3.5 text-sm">
                          <Bot className="mt-0.5 h-4 w-4 shrink-0 text-indigo-500" />
                          <span>{current.answer}</span>
                        </div>
                      </div>
                    )}
                  </motion.div>
                </AnimatePresence>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Simple 3-Step How It Works */}
      <section id="how-it-works" className="border-t border-slate-200 dark:border-slate-800/80 px-4 py-16 sm:px-6">
        <div className="mx-auto max-w-6xl">
          <div className="text-center">
            <h2 className="font-display text-3xl font-bold">How It Works in 3 Easy Steps</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              No setup headaches—just upload, review, and share.
            </p>
          </div>
          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {STEPS.map((s) => {
              const Icon = s.icon
              return (
                <motion.div
                  key={s.num}
                  whileHover={{ y: -4 }}
                  className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0e1424] p-6 shadow-sm"
                >
                  <div className={`inline-flex h-11 w-11 items-center justify-center rounded-xl ${s.color}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 font-display text-lg font-bold">
                    {s.num}. {s.title}
                  </h3>
                  <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">{s.desc}</p>
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* Clean Inputs & Outputs */}
      <section id="formats" className="border-t border-slate-200 dark:border-slate-800/80 bg-slate-100/70 dark:bg-[#0b101d] px-4 py-16 sm:px-6">
        <div className="mx-auto grid max-w-6xl gap-10 lg:grid-cols-2">
          <div>
            <h2 className="font-display text-2xl font-bold">Upload Almost Anything</h2>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Combine multiple files from the same meeting in one place.
            </p>
            <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
              {INPUTS.map((item) => {
                const Icon = item.icon
                return (
                  <div
                    key={item.label}
                    className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0e1424] p-4"
                  >
                    <div className={`inline-flex h-9 w-9 items-center justify-center rounded-lg ${item.tone}`}>
                      <Icon className="h-4 w-4" />
                    </div>
                    <p className="mt-2.5 text-sm font-semibold">{item.label}</p>
                    <p className="text-xs text-slate-500">{item.sub}</p>
                  </div>
                )
              })}
            </div>
          </div>

          <div>
            <h2 className="font-display text-2xl font-bold">Download in Your Favorite Format</h2>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Every export stays consistent with your approved meeting notes.
            </p>
            <div className="mt-6 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {OUTPUTS.map((out) => (
                <div
                  key={out}
                  className="flex items-center gap-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0e1424] px-4 py-3 text-sm font-medium"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
                  {out}
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Who Uses AUTO MINUTES */}
      <section className="border-t border-slate-200 dark:border-slate-800/80 px-4 py-16 sm:px-6">
        <div className="mx-auto max-w-6xl">
          <h2 className="text-center font-display text-2xl font-bold">Helpful for Every Kind of Team</h2>
          <div className="mt-8 grid gap-6 md:grid-cols-3">
            {[
              {
                icon: Briefcase,
                title: 'Businesses & Teams',
                desc: 'Keep track of client promises, team decisions, and weekly deadlines without losing details.',
              },
              {
                icon: GraduationCap,
                title: 'Students & Teachers',
                desc: 'Turn long lectures and study PDFs into clear revision notes, slides, and quick audio summaries.',
              },
              {
                icon: Layers,
                title: 'Startups & Creators',
                desc: 'Organize brainstorms, whiteboard photos, and product syncs into actionable to-do boards.',
              },
            ].map((card) => {
              const Icon = card.icon
              return (
                <div
                  key={card.title}
                  className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0e1424] p-6"
                >
                  <Icon className="h-6 w-6 text-indigo-500" />
                  <h3 className="mt-3 font-display text-base font-bold">{card.title}</h3>
                  <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">{card.desc}</p>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0b101d] px-4 py-8 sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 sm:flex-row">
          <div className="flex items-center gap-3">
            <BrandLogo size="sm" />
            <span className="text-xs text-slate-500">• Your Meetings. Intelligently Organized.</span>
          </div>
          <div className="flex items-center gap-4 text-xs text-slate-500">
            <Link to="/login" className="hover:text-indigo-500">Sign In</Link>
            <Link to="/register" className="hover:text-indigo-500">Create Account</Link>
          </div>
        </div>
      </footer>
    </div>
  )
}
