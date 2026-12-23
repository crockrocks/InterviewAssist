import { Component, type ReactNode } from 'react';

/** Without this, one rendering error would leave a blank page. */
export default class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="mx-auto max-w-md px-6 py-24 text-center">
        <h1>This page stopped working</h1>
        <p className="mb-5 mt-2 text-muted">Your data is safe. Reloading usually fixes it.</p>
        <button className="btn-main" onClick={() => window.location.reload()}>Reload</button>
      </div>
    );
  }
}
