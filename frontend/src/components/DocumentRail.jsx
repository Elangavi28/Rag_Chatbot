import React, { useState, useRef } from 'react';
import {
  Search,
  MessageSquare,
  Plus,
  Trash2,
  FileText,
  Globe,
  Upload,
  Link,
  ChevronLeft,
  X,
  CornerDownRight,
  Database,
} from 'lucide-react';
import HealthPill from './HealthPill';

export default function DocumentRail({
  documents = [],
  totalChunks = 0,
  conversations = [],
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  onSearchHistory,
  onUploadFiles,
  uploadingFiles = [],
  backendOnline,
  ollamaHealth,
  isOpenMobile,
  onCloseMobile,
  isCollapsed = false,
  onToggleCollapse,
  onOpenWebModal,
}) {
  const [historySearchQuery, setHistorySearchQuery] = useState('');
  const [historySearchResults, setHistorySearchResults] = useState(null);
  const [isSearchingHistory, setIsSearchingHistory] = useState(false);
  const [showDocsModal, setShowDocsModal] = useState(false);
  const fileInputRef = useRef(null);

  // Handle history search
  const handleHistorySearchChange = async (e) => {
    const val = e.target.value;
    setHistorySearchQuery(val);
    if (!val.trim()) {
      setHistorySearchResults(null);
      setIsSearchingHistory(false);
      return;
    }
    setIsSearchingHistory(true);
    try {
      if (onSearchHistory) {
        const data = await onSearchHistory(val);
        setHistorySearchResults(data?.results || []);
      }
    } catch {
      setHistorySearchResults([]);
    } finally {
      setIsSearchingHistory(false);
    }
  };

  const clearHistorySearch = () => {
    setHistorySearchQuery('');
    setHistorySearchResults(null);
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      onUploadFiles(Array.from(e.target.files));
      e.target.value = '';
    }
  };

  const formatDate = (isoString) => {
    if (!isoString) return '';
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    } catch {
      return '';
    }
  };

  return (
    <aside className={`library-rail ${isCollapsed ? 'collapsed' : ''} ${isOpenMobile ? 'open-mobile' : ''}`}>
      {/* 1. Header: NexusRAG Brand + Health + Optional Collapse */}
      <div className="library-header">
        <div className="app-brand">
          <span className="brand-dot" />
          <span className="brand-title">NexusRAG</span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <HealthPill
            backendOnline={backendOnline}
            ollamaHealth={ollamaHealth}
            totalChunks={totalChunks}
          />

          {isOpenMobile ? (
            <button className="btn-ghost" onClick={onCloseMobile} aria-label="Close sidebar">
              <X size={16} />
            </button>
          ) : (
            onToggleCollapse && (
              <button
                className="btn-ghost"
                style={{ padding: '4px 6px' }}
                onClick={onToggleCollapse}
                aria-label="Collapse sidebar"
                title="Collapse sidebar"
              >
                <ChevronLeft size={16} />
              </button>
            )
          )}
        </div>
      </div>

      {/* 2. New Conversation Button */}
      <div style={{ padding: '12px 14px 6px' }}>
        <button
          className="btn-new-conversation"
          onClick={onNewConversation}
          title="Start a new conversation"
        >
          <Plus size={16} />
          <span>New Conversation</span>
        </button>
      </div>

      {/* 3. Search Past Conversations Field */}
      <div className="sidebar-search-container">
        <div className="search-input-box">
          <Search size={14} color="var(--text-dim)" />
          <input
            type="text"
            className="search-input"
            placeholder="Search conversations..."
            value={historySearchQuery}
            onChange={handleHistorySearchChange}
          />
          {historySearchQuery && (
            <button className="btn-ghost" style={{ padding: 2 }} onClick={clearHistorySearch}>
              <X size={12} />
            </button>
          )}
        </div>
      </div>

      {/* 4. Flexible Scrollable Conversation History Area */}
      <div className="sidebar-scrollable-area">
        {historySearchResults !== null ? (
          // Keyword search results
          <div className="history-search-results">
            <div className="sidebar-section-header">
              <span>Matching Messages ({historySearchResults.length})</span>
            </div>
            {historySearchResults.length === 0 ? (
              <div className="sidebar-empty-state">No matching messages found.</div>
            ) : (
              historySearchResults.map((res) => (
                <div
                  key={res.message_id}
                  className="history-search-card"
                  onClick={() => onSelectConversation(res.conversation_id)}
                >
                  <div className="history-search-title">
                    <MessageSquare size={13} color="var(--accent-primary)" />
                    <span>{res.conversation_title}</span>
                  </div>
                  <div className="history-search-snippet">
                    <span className="history-search-role">{res.role}:</span> {res.content}
                  </div>
                  <div className="history-search-meta">
                    <span>{formatDate(res.created_at)}</span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 2 }}>
                      Open <CornerDownRight size={11} />
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        ) : (
          // Permanent Conversations List
          <div className="conversations-history-list">
            <div className="sidebar-section-header">
              <span>Previous Conversations</span>
              <span className="count-badge">{conversations.length}</span>
            </div>

            {conversations.length === 0 ? (
              <div className="sidebar-empty-state">
                No past conversations yet. Start asking questions!
              </div>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.conversation_id === activeConversationId;
                return (
                  <div
                    key={conv.conversation_id}
                    className={`conversation-row ${isActive ? 'active' : ''}`}
                    onClick={() => onSelectConversation(conv.conversation_id)}
                  >
                    <MessageSquare
                      size={15}
                      color={isActive ? 'var(--accent-primary)' : 'var(--text-muted)'}
                      style={{ flexShrink: 0 }}
                    />
                    <div className="conversation-info">
                      <div className="conversation-title" title={conv.title}>
                        {conv.title}
                      </div>
                      <div className="conversation-sub">
                        <span>{conv.message_count || 0} msgs</span>
                        <span>·</span>
                        <span>{formatDate(conv.updated_at || conv.created_at)}</span>
                      </div>
                    </div>

                    <button
                      className="conversation-delete-btn"
                      title="Delete conversation"
                      aria-label="Delete conversation"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (
                          window.confirm(
                            `Delete conversation "${conv.title}"? Your indexed documents and knowledge base will NOT be affected.`
                          )
                        ) {
                          onDeleteConversation(conv.conversation_id);
                        }
                      }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* Upload Ingestion Progress indicators */}
        {uploadingFiles.length > 0 && (
          <div className="upload-progress-list" style={{ margin: '8px 12px' }}>
            {uploadingFiles.map((up) => (
              <div key={up.id} className="upload-progress-card">
                <div className="progress-header">
                  <span
                    style={{
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      whiteSpace: 'nowrap',
                      maxWidth: '160px',
                    }}
                  >
                    {up.name}
                  </span>
                  <span className="progress-stage">{up.stage}</span>
                </div>
                <div className="progress-bar-track">
                  <div className="progress-bar-fill" style={{ width: `${up.progress}%` }} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 5. Fixed Bottom Upload & Knowledge Section */}
      <div className="sidebar-bottom-upload-section">
        {/* Knowledge Library Indicator */}
        <div className="knowledge-summary-row">
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.74rem', color: 'var(--text-muted)' }}>
            <Database size={13} color="var(--accent-primary)" />
            <span>Indexed Sources: <strong>{documents.length}</strong></span>
            <span>·</span>
            <span>{totalChunks} chunks</span>
          </div>
        </div>

        {/* Hidden System File Picker */}
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.txt,.docx"
          multiple
          style={{ display: 'none' }}
          onChange={handleFileChange}
        />

        {/* Upload Action Buttons */}
        <div className="upload-actions-grid">
          <button
            className="btn-sidebar-action upload-files"
            onClick={() => fileInputRef.current?.click()}
            title="Upload PDF, TXT, or DOCX documents from your computer"
          >
            <Upload size={14} />
            <span>+ Upload Files</span>
          </button>

          <button
            className="btn-sidebar-action add-url"
            onClick={onOpenWebModal}
            title="Index a website URL into ChromaDB"
          >
            <Globe size={14} />
            <span>+ Add Website URL</span>
          </button>
        </div>
      </div>
    </aside>
  );
}
