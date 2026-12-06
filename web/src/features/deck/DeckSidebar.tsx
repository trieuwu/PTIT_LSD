import { Search, RotateCcw } from 'lucide-react';
import type { ChapterInfo, FilterMode } from '../../types/flashcard';

interface DeckSidebarProps {
  chapters: ChapterInfo[];
  totalCards: number;
  yellowTotal: number;
  selectedChapter: string;
  filterMode: FilterMode;
  searchQuery: string;
  filteredCount: number;
  progressPercent: number;
  onSelectChapter: (chapterId: string) => void;
  onSelectFilter: (mode: FilterMode) => void;
  onSearchChange: (q: string) => void;
  onResetFilters: () => void;
}

const FILTER_OPTIONS: { id: FilterMode; label: string; emoji: string }[] = [
  { id: 'all', label: 'Tất cả', emoji: '🌈' },
  { id: 'yellow', label: 'Bôi vàng', emoji: '🖍️' },
  { id: 'unmastered', label: 'Chưa thuộc', emoji: '🔄' },
  { id: 'mastered', label: 'Đã thuộc', emoji: '🌟' },
  { id: 'unchecked', label: 'Chưa check PDF', emoji: '🔎' },
  { id: 'flagged', label: 'Cần sửa fact', emoji: '⚠️' },
  { id: 'noted', label: 'Có ghi chú', emoji: '📝' },
];

export function DeckSidebar({
  chapters,
  totalCards,
  yellowTotal,
  selectedChapter,
  filterMode,
  searchQuery,
  filteredCount,
  progressPercent,
  onSelectChapter,
  onSelectFilter,
  onSearchChange,
  onResetFilters,
}: DeckSidebarProps) {
  return (
    <aside className="cute-panel">
      <div className="sidebar-section">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
          <h2 className="sidebar-label" style={{ margin: 0 }}>
            Tiến độ ôn tập
          </h2>
          <span style={{ fontSize: '0.82rem', fontWeight: 900, color: 'var(--pink-primary)' }}>
            {progressPercent}%
          </span>
        </div>
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${progressPercent}%` }} />
        </div>
        <div style={{ marginTop: 8, fontSize: '0.78rem', color: 'var(--ink-muted)' }}>
          Đang hiển thị <strong>{filteredCount}</strong> thẻ phù hợp bộ lọc
        </div>
      </div>

      <div className="sidebar-section">
        <h2 className="sidebar-label">Tìm nhanh flashcard</h2>
        <div className="search-box">
          <Search size={15} className="search-icon" />
          <input
            type="text"
            placeholder="Ví dụ: 1930, Điện Biên Phủ, Đại hội VI..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>
      </div>

      <div className="sidebar-section">
        <h2 className="sidebar-label">Chọn Chương học</h2>

        <button
          type="button"
          className={`chapter-btn ${selectedChapter === 'all' ? 'active' : ''}`}
          onClick={() => onSelectChapter('all')}
        >
          <span className="chapter-btn-title">
            <span>🎒</span>
            <span>Toàn bộ 3 chương</span>
          </span>
          <span className="chapter-count">{totalCards}</span>
        </button>

        {chapters.map((ch) => (
          <button
            key={ch.id}
            type="button"
            className={`chapter-btn ${selectedChapter === ch.id ? 'active' : ''}`}
            onClick={() => onSelectChapter(ch.id)}
            title={ch.title}
          >
            <span className="chapter-btn-title">
              <span>{ch.emoji}</span>
              <span>
                {ch.code}
                <small style={{ display: 'block', fontSize: '0.71rem', fontWeight: 600, color: 'var(--ink-muted)' }}>
                  🖍️ {ch.yellowCardCount} thẻ bôi vàng
                </small>
              </span>
            </span>
            <span className="chapter-count">{ch.cardCount}</span>
          </button>
        ))}
      </div>

      <div className="sidebar-section">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
          <h2 className="sidebar-label" style={{ margin: 0 }}>
            Lọc chế độ học
          </h2>
          {(selectedChapter !== 'all' || filterMode !== 'all' || searchQuery) && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ padding: '2px 8px', fontSize: '0.72rem' }}
              onClick={onResetFilters}
            >
              <RotateCcw size={11} />
              Đặt lại
            </button>
          )}
        </div>

        <div className="filter-grid">
          {FILTER_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              className={`filter-chip ${filterMode === opt.id ? 'active' : ''}`}
              onClick={() => onSelectFilter(opt.id)}
            >
              {opt.emoji} {opt.label}
              {opt.id === 'yellow' ? ` (${yellowTotal})` : ''}
            </button>
          ))}
        </div>
      </div>

      <div
        className="sidebar-section"
        style={{
          background: 'var(--bg-soft)',
          padding: 12,
          borderRadius: 16,
          border: '1.5px dashed var(--border-warm)',
          fontSize: '0.77rem',
          color: 'var(--ink-secondary)',
        }}
      >
        <strong style={{ display: 'block', marginBottom: 6 }}>⌨️ Phím tắt học nhanh</strong>
        <div><span className="kbd">Space</span> Lật thẻ</div>
        <div><span className="kbd">←</span> <span className="kbd">→</span> Thẻ trước / sau</div>
        <div><span className="kbd">1</span> <span className="kbd">2</span> <span className="kbd">3</span> Chưa thuộc / Hơi nhớ / Đã thuộc</div>
      </div>
    </aside>
  );
}
