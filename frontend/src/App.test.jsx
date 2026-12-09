import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import App from './App'

describe('AUTO MINUTES App', () => {
  it('renders the AUTO MINUTES brand, tagline, and primary CTA', () => {
    render(<App />)
    expect(screen.getAllByText(/AUTO/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Intelligently Organized/i).length).toBeGreaterThan(0)
    expect(screen.getByText(/Start Free Workspace/i)).toBeInTheDocument()
  })
})
