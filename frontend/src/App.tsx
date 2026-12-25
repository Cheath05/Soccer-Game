import { RouterProvider } from '@tanstack/react-router'
import { useEffect } from 'react'

import { preloadPages, router } from './router'

export default function App() {
  useEffect(() => {
    const timer = setTimeout(() => void preloadPages(), 1000) // the page being opened goes first
    return () => clearTimeout(timer)
  }, [])
  return <RouterProvider router={router} />
}
