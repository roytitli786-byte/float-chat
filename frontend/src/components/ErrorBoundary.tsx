import { Component, type ErrorInfo, type ReactNode } from "react";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
}

export default class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  componentDidCatch(error: Error, _info: ErrorInfo) {
    console.error("FloatChat interface failed to render.", error);
  }

  render() {
    if (this.state.error) {
      return (
        <main className="fatal-error">
          <div className="fatal-error-card">
            <p className="eyebrow">FLOATCHAT</p>
            <h1>Something went wrong</h1>
            <p>The interface could not render this view. Reload the page to try again.</p>
            <button type="button" className="primary-button" onClick={() => window.location.reload()}>
              Reload FloatChat
            </button>
            <details>
              <summary>Technical details</summary>
              <pre>{this.state.error.message}</pre>
            </details>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}
