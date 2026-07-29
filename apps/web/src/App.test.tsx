import '@testing-library/jest-dom'
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { App } from './App'

describe('Gate 0 workflow prototypes', () => {
  it('adds a medicine and calculates the sale total', () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: /Panadol 500mg/ }))
    expect(screen.getByText('PKR 70', { selector: '.total strong' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Take cash & print receipt' })).toBeEnabled()
  })

  it('reaches the receiving review checkpoint', () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: /Purchase receiving/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Review receiving' }))
    expect(screen.getByRole('status')).toHaveTextContent('Review step reached')
  })

  it('filters expiry exposure by time window', () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: /Expiry workbench/ }))
    fireEvent.click(screen.getByRole('button', { name: '30 days' }))
    expect(screen.getByText('Calpol Suspension')).toBeInTheDocument()
    expect(screen.queryByText('Rigix 10mg')).not.toBeInTheDocument()
    expect(screen.getAllByText('PKR 2,250')).toHaveLength(2)
  })
})
