import '@testing-library/jest-dom'
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { App } from './App'

describe('App', () => {
  it('renders product identity and foundation status', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'PharmaIQ' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Identity foundation hardened')
  })
})
