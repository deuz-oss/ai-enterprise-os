import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ErrorBoundary } from "./ErrorBoundary";

describe("ErrorBoundary", () => {
  it("menyimpan error yang dilempar anak", () => {
    const err = new Error("boom");
    expect(ErrorBoundary.getDerivedStateFromError(err)).toEqual({ error: err });
  });

  it("menampilkan pesan alih-alih layar kosong saat ada error", () => {
    const eb = new ErrorBoundary({ children: <p>isi</p> });
    eb.state = { error: new Error("boom") };
    const html = renderToStaticMarkup(eb.render() as ReactElement);
    expect(html).toContain('role="alert"');
    expect(html).toContain("Halaman ini gagal dimuat");
    expect(html).not.toContain("isi");
  });

  it("merender anak bila tidak ada error", () => {
    const html = renderToStaticMarkup(
      <ErrorBoundary>
        <p>isi halaman</p>
      </ErrorBoundary>
    );
    expect(html).toContain("isi halaman");
  });
});
