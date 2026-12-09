export function BrandMark({ className = 'h-9 w-9' }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="amLogoBg" x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#4f46e5" />
          <stop offset="55%" stopColor="#7c3aed" />
          <stop offset="100%" stopColor="#0ea5e9" />
        </linearGradient>
      </defs>
      <rect x="4" y="4" width="56" height="56" rx="16" fill="url(#amLogoBg)" />
      <rect x="4.75" y="4.75" width="54.5" height="54.5" rx="15.25" stroke="#ffffff" strokeOpacity="0.22" strokeWidth="1.5" />
      <rect x="14" y="27" width="4" height="10" rx="2" fill="#ffffff" />
      <rect x="21" y="20" width="4" height="24" rx="2" fill="#ffffff" />
      <rect x="28" y="24" width="4" height="16" rx="2" fill="#e0e7ff" />
      <rect x="36" y="21" width="14" height="4" rx="2" fill="#ffffff" />
      <rect x="36" y="30" width="11" height="4" rx="2" fill="#e0e7ff" />
      <rect x="36" y="39" width="14" height="4" rx="2" fill="#a5f3fc" />
      <circle cx="49" cy="15" r="3.5" fill="#38bdf8" />
      <circle cx="49" cy="15" r="1.5" fill="#ffffff" />
    </svg>
  )
}

export default function BrandLogo({ showSubtitle = false, compact = false, size = 'md' }) {
  const markSize = size === 'lg' ? 'h-11 w-11' : size === 'sm' ? 'h-8 w-8' : 'h-9 w-9'
  const textSize = size === 'lg' ? 'text-xl' : size === 'sm' ? 'text-sm' : 'text-base'

  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <BrandMark className={`${markSize} shrink-0 drop-shadow-sm`} />
      {!compact && (
        <div className="leading-tight">
          <span className={`font-display ${textSize} font-extrabold tracking-tight text-slate-900 dark:text-white`}>
            AUTO{' '}
            <span className="bg-gradient-to-r from-indigo-500 via-violet-500 to-sky-400 bg-clip-text text-transparent">
              MINUTES
            </span>
          </span>
          {showSubtitle && (
            <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
              Meeting Intelligence
            </p>
          )}
        </div>
      )}
    </div>
  )
}
