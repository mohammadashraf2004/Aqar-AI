import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FileUpload } from "../FileUpload";

function fileInput(container: HTMLElement): HTMLInputElement {
  return container.querySelector<HTMLInputElement>("input[type=file]")!;
}

function pick(input: HTMLInputElement, file: File) {
  Object.defineProperty(input, "files", { value: [file], configurable: true });
  fireEvent.change(input);
}

describe("FileUpload", () => {
  it("rejects an oversize file before calling onUpload", () => {
    const onUpload = vi.fn();
    const { container } = render(
      <FileUpload label="Model" accept=".glb" maxMB={1} onUpload={onUpload} />,
    );
    const input = fileInput(container);
    pick(input, new File([new Uint8Array(2 * 1024 * 1024)], "big.glb"));

    fireEvent.click(screen.getByRole("button"));

    expect(onUpload).not.toHaveBeenCalled();
    expect(screen.getByText(/larger than 1 MB/i)).toBeInTheDocument();
  });

  it("rejects a disallowed file type", () => {
    const onUpload = vi.fn();
    const { container } = render(
      <FileUpload label="Doc" accept=".pdf,.txt" maxMB={10} onUpload={onUpload} />,
    );
    pick(fileInput(container), new File(["x"], "evil.exe"));

    expect(screen.getByText(/type isn't allowed/i)).toBeInTheDocument();
  });

  it("calls onUpload for an acceptable file and reports success", async () => {
    const onUpload = vi.fn().mockResolvedValue(undefined);
    const { container } = render(
      <FileUpload label="Doc" accept=".pdf" maxMB={10} onUpload={onUpload} />,
    );
    pick(fileInput(container), new File(["x"], "ok.pdf", { type: "application/pdf" }));

    fireEvent.click(screen.getByRole("button"));

    expect(await screen.findByText(/Uploaded/i)).toBeInTheDocument();
    expect(onUpload).toHaveBeenCalledTimes(1);
  });
});
