import React, { useState } from 'react';
import { Globe, RefreshCw, Plus, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';

export default function WebUrlIngestModal({ isOpen, onClose, onIngestSuccess }) {
  const [url, setUrl] = useState('');
  const [refresh, setRefresh] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState(null); // { type: 'success'|'error', text: '' }

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanUrl = url.trim();
    if (!cleanUrl) return;

    setIsLoading(true);
    setStatusMessage(null);

    try {
      // Ingest via parent callback or apiService
      const res = await onIngestSuccess(cleanUrl, refresh);
      setStatusMessage({
        type: 'success',
        text: res?.message || `Successfully ingested ${cleanUrl}`,
      });
      setUrl('');
      setTimeout(() => {
        onClose();
        setStatusMessage(null);
      }, 1800);
    } catch (err) {
      setStatusMessage({
        type: 'error',
        text: err.message || 'Failed to ingest website URL',
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Globe size={18} color="var(--accent-primary)" />
            <h3 style={{ fontSize: '1rem', fontWeight: 600 }}>Index Website URL</h3>
          </div>
          <button className="btn-ghost" onClick={onClose} disabled={isLoading}>
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ marginTop: 14 }}>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: 14, lineHeight: 1.4 }}>
            Enter a public website URL. The page will be loaded via LangChain WebBaseLoader, converted into vector chunks, and indexed in ChromaDB.
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <label style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-main)' }}>
              Website URL
            </label>
            <input
              type="url"
              className="web-url-input"
              placeholder="https://example.com/article"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              disabled={isLoading}
              required
              autoFocus
            />
          </div>

          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              marginTop: 12,
              fontSize: '0.8rem',
              color: 'var(--text-muted)',
              cursor: 'pointer',
            }}
          >
            <input
              type="checkbox"
              checked={refresh}
              onChange={(e) => setRefresh(e.target.checked)}
              disabled={isLoading}
            />
            <span>Force re-ingest (refresh existing if URL changed)</span>
          </label>

          {statusMessage && (
            <div
              className={`ingest-status-box ${statusMessage.type}`}
              style={{
                marginTop: 12,
                padding: '8px 12px',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.82rem',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                backgroundColor:
                  statusMessage.type === 'success' ? 'var(--accent-soft)' : 'rgba(239, 68, 68, 0.12)',
                color: statusMessage.type === 'success' ? 'var(--accent-primary)' : 'var(--status-red)',
              }}
            >
              {statusMessage.type === 'success' ? (
                <CheckCircle size={15} style={{ flexShrink: 0 }} />
              ) : (
                <AlertCircle size={15} style={{ flexShrink: 0 }} />
              )}
              <span>{statusMessage.text}</span>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 20 }}>
            <button
              type="button"
              className="btn-ghost"
              onClick={onClose}
              disabled={isLoading}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn-primary"
              disabled={isLoading || !url.trim()}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
            >
              {isLoading ? (
                <>
                  <Loader2 size={15} className="spinner" />
                  <span>Indexing Website...</span>
                </>
              ) : (
                <>
                  <Plus size={15} />
                  <span>Index Website</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
