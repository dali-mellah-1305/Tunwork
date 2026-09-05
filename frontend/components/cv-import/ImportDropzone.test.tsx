import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ImportDropzone } from "./ImportDropzone";

function selectFile(container: HTMLElement, file: File) {
  const input = container.querySelector('input[type="file"]') as HTMLInputElement;
  // jsdom : `files` n'est pas assignable directement, on redefinit la propriete
  // pour simuler la selection utilisateur (pas de user-event dans ce projet).
  Object.defineProperty(input, "files", { value: [file], configurable: true });
  fireEvent.change(input);
}

function makeFile(name: string, type: string): File {
  return new File(["contenu"], name, { type });
}

describe("ImportDropzone - formats acceptés", () => {
  it("accepte un .docx", () => {
    const onFileSelected = vi.fn();
    const { container } = render(
      <ImportDropzone onFileSelected={onFileSelected} isUploading={false} error={null} />
    );

    selectFile(
      container,
      makeFile("cv.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    );

    expect(onFileSelected).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("rejette un format non supporté (ex: .txt) avec un message explicite", () => {
    const onFileSelected = vi.fn();
    const { container } = render(
      <ImportDropzone onFileSelected={onFileSelected} isUploading={false} error={null} />
    );

    selectFile(container, makeFile("cv.txt", "text/plain"));

    expect(onFileSelected).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/non supporté/i);
    expect(screen.getByRole("alert")).toHaveTextContent(/pdf, png, jpg, jpeg et docx/i);
  });

  it("accepte un PDF", () => {
    const onFileSelected = vi.fn();
    const { container } = render(
      <ImportDropzone onFileSelected={onFileSelected} isUploading={false} error={null} />
    );

    selectFile(container, makeFile("cv.pdf", "application/pdf"));

    expect(onFileSelected).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("accepte un PNG", () => {
    const onFileSelected = vi.fn();
    const { container } = render(
      <ImportDropzone onFileSelected={onFileSelected} isUploading={false} error={null} />
    );

    selectFile(container, makeFile("cv.png", "image/png"));

    expect(onFileSelected).toHaveBeenCalledTimes(1);
  });

  it("accepte un JPEG", () => {
    const onFileSelected = vi.fn();
    const { container } = render(
      <ImportDropzone onFileSelected={onFileSelected} isUploading={false} error={null} />
    );

    selectFile(container, makeFile("cv.jpeg", "image/jpeg"));

    expect(onFileSelected).toHaveBeenCalledTimes(1);
  });

  it("affiche DOCX dans les formats acceptés indiqués à l'utilisateur", () => {
    render(<ImportDropzone onFileSelected={vi.fn()} isUploading={false} error={null} />);

    expect(screen.getByText(/formats acceptés/i)).toHaveTextContent(/docx/i);
  });
});
