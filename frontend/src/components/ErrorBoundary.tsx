import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

/**
 * Menangkap error render di satu halaman supaya sidebar & header tetap
 * hidup. Tanpa ini satu komponen yang melempar error membuat seluruh
 * aplikasi jadi layar putih. Dipasang dengan `key` = path, jadi pindah
 * halaman otomatis mereset state error.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Halaman gagal dirender", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div role="alert" className="mx-auto max-w-lg py-16 text-center">
        <h2 className="text-lg font-semibold text-[var(--text)]">Halaman ini gagal dimuat</h2>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          Terjadi kesalahan saat menampilkan halaman. Coba muat ulang; bila masih terjadi, hubungi
          admin.
        </p>
        <button type="button" className="btn mt-4" onClick={() => window.location.reload()}>
          Muat ulang
        </button>
      </div>
    );
  }
}
