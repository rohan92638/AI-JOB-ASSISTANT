import { useRef, useState } from "react";

const MAX_MB = 5;

export default function UploadStep({ onUpload, loading, savedFilename, onContinueSaved }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState("");

  function pick(file) {
    setLocalError("");
    if (!file) return;
    const ok = /\.(pdf|docx)$/i.test(file.name);
    if (!ok) return setLocalError("Please choose a PDF or DOCX file.");
    if (file.size > MAX_MB * 1024 * 1024) return setLocalError(`File is larger than ${MAX_MB} MB.`);
    onUpload(file);
  }

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-8 text-center">
        <h1 className="text-3xl font-bold text-slate-900">Find jobs that fit your resume</h1>
        <p className="mt-2 text-slate-600">
          Upload your resume once. We read your skills and show matching jobs from LinkedIn, Indeed,
          company career pages and more, ranked by how well they fit you.
        </p>
      </div>

      <div
        role="button"
        tabIndex={0}
        onClick={() => !loading && inputRef.current?.click()}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files?.[0]); }}
        className={`card cursor-pointer border-2 border-dashed py-14 text-center transition ${
          dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300 hover:border-indigo-400"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx"
          className="hidden"
          onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }}
        />
        {loading ? (
          <div className="flex flex-col items-center gap-3 text-slate-600">
            <div className="h-8 w-8 animate-spin rounded-full border-4 border-indigo-200 border-t-indigo-600" />
            Reading your resume…
          </div>
        ) : (
          <>
            <div className="text-4xl">📄</div>
            <p className="mt-3 font-medium text-slate-800">Drop your resume here, or click to choose</p>
            <p className="mt-1 text-sm text-slate-500">PDF or DOCX, up to {MAX_MB} MB</p>
          </>
        )}
      </div>

      {localError && <p className="mt-3 text-sm text-red-600">{localError}</p>}

      {savedFilename && !loading && (
        <p className="mt-4 text-center text-sm text-slate-600">
          or{" "}
          <button className="font-medium text-indigo-600 hover:underline" onClick={onContinueSaved}>
            continue with your last resume ({savedFilename})
          </button>
        </p>
      )}

      <p className="mt-6 text-center text-xs text-slate-500">
        🔒 Your resume is read in memory and never stored on our server. Your profile stays in this browser only.
      </p>
    </div>
  );
}
