import { Component, type ReactNode } from 'react'
import { ErrorState } from '.'

/** Last resort for rendering errors, and for pages that fail to download. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state: { error: Error | null } = { error: null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div className="mx-auto max-w-lg px-4 pt-24">
        <ErrorState
          error={new Error('Something unexpected happened. Reloading usually fixes it.')}
          onRetry={() => location.reload()}
        />
      </div>
    )
  }
}
