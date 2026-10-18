import React, { useState } from 'react';
import {
  MessageSquare,
  Plus,
  Trash2,
  Search,
  Clock,
  ChevronLeft,
  X,
  FileText,
  Globe,
  CornerDownRight,
} from 'lucide-react';

export default function HistorySidebar({
  isOpen,
  onClose,
  conversations = [],
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  onSearchHistory,
}) {
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const [isSearching, setIsSearching] = useState(false);

  const handleSearchChange = async (e) => {
    const val = e.target.value;
    setSearchQuery(val);
    if (!val.trim()) {
      setSearchResults(null);
      setIsSearching(false);
      return;
    }

    setIsSearching(true);
    try {
      const data = await onSearchHistory(val);
      setSearchResults(data?.results || []);
    } catch {
      setSearchResults([]);
    } finally {
      setIsSearching(false);
    }
  };

  const clearSearch = () => {
    setSearchQuery('');
    setSearchResults(null);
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

  if (!isOpen) return null;

  return (
    <aside className="history-sidebar" aria-label="Conversation and Search History">
      {/* Header */}
      <div className="history-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Clock size={16} color="var(--accent-primary)" />
          <span style={{ fontWeight: 600, fontSize: '0.92rem' }}>Search & Chat History</span>
        </div>
        <button className="btn-ghost" onClick={onClose} aria-label="Close history">
          <ChevronLeft size={16} />
        </button>
      </div>

      {/* Action to Start New Chat */}
      <div style={{ padding: '12px 14px' }}>
        <button
          className="btn-upload-trigger"
          style={{ width: '100%', justifyContent: 'center' }}
          onClick={() => {
            onNewConversation();
          }}
        >
          <Plus size={15} />
          <span>New Conversation</span>
        </button>
      </div>

      {/* Keyword Search Input */}
      <div className="history-search-box">
        <Search size={14} color="var(--text-dim)" />
        <input
          type="text"
          className="search-input"
          placeholder="Search past conversations..."
          value={searchQuery}
          onChange={handleSearchChange}
        />
        {searchQuery && (
          <button className="btn-ghost" style={{ padding: 2 }} onClick={clearSearch}>
            <X size={12} />
          </button>
        )}
      </div>

      {/* History List or Keyword Search Results */}
      <div className="history-list">
        {searchResults !== null ? (
          // Keyword Match Results View
          <div className="history-search-results">
            <div className="history-section-title">
              Search Results ({searchResults.length})
            </div>
            {searchResults.length === 0 ? (
              <div className="history-empty">No matching conversation messages found.</div>
            ) : (
              searchResults.map((res) => (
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
          // Conversations Thread List View
          <>
            <div className="history-section-title">
              Previous Conversations ({conversations.length})
            </div>
            {conversations.length === 0 ? (
              <div className="history-empty">No conversations stored yet. Start asking questions!</div>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.conversation_id === activeConversationId;
                return (
                  <div
                    key={conv.conversation_id}
                    className={`history-item ${isActive ? 'active' : ''}`}
                    onClick={() => onSelectConversation(conv.conversation_id)}
                  >
                    <MessageSquare
                      size={14}
                      color={isActive ? 'var(--accent-primary)' : 'var(--text-muted)'}
                      style={{ flexShrink: 0 }}
                    />
                    <div className="history-item-body">
                      <div className="history-item-title" title={conv.title}>
                        {conv.title}
                      </div>
                      <div className="history-item-sub">
                        <span>{conv.message_count} msgs</span>
                        <span>·</span>
                        <span>{formatDate(conv.updated_at || conv.created_at)}</span>
                      </div>
                    </div>

                    <button
                      className="history-delete-btn"
                      title="Delete conversation"
                      aria-label="Delete conversation"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (window.confirm(`Delete conversation "${conv.title}"? (Indexed documents will remain safe)`)) {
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
          </>
        )}
      </div>
    </aside>
  );
}
