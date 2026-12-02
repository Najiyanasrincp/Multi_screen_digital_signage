import { useState } from "react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";

export default function ZipUploadModal({ open, onClose, onUploaded }) {
  const { push } = useToast();
  const [file, setFile] = useState(null);
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  async function submit(e) {
    e.preventDefault();
    if (!file) {
      setError("Choose a .zip media bundle");
      return;
    }
    setBusy(true);
    setError("");
    setProgress(15);

    try {
      const form = new FormData();
      form.append("file", file);
      setProgress(45);
      const data = await api("/media/upload-bundle", { method: "POST", formData: form });
      setProgress(100);
      push(`Imported ${data.created} asset(s) from bundle`, "success");
      onUploaded?.(data.assets);
      onClose();
      setFile(null);
      setProgress(0);
    } catch (err) {
      setError(`${err.code || "ERROR"}: ${err.message}`);
      push(err.message, "error");
      setProgress(0);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h2>Upload Media ZIP Bundle</h2>
        <p>Expects images plus a <code>manifest.json</code> describing assets.</p>
        <form onSubmit={submit}>
          <input
            type="file"
            accept=".zip,application/zip"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          {progress > 0 && (
            <div className="progress">
              <div style={{ width: `${progress}%` }} />
            </div>
          )}
          {error && <p className="form-error">{error}</p>}
          <div className="modal-actions">
            <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn primary" disabled={busy}>
              {busy ? "Uploading…" : "Upload & Validate"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}