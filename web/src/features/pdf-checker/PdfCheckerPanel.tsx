import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  FileUp,
  Search,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import type { Flashcard, PdfSearchMatch } from '../../types/flashcard';
import { loadAndIndexPdf, searchPdfPages, type LoadedPdfDocument } from '../../services/pdfService';
import { buildCardAutoQuery, normalizeVietnamese } from '../../utils/textUtils';
import { PdfPageCanvas } from './PdfPageCanvas';

interface PdfCheckerPanelProps {
  currentCard: Flashcard | null;
  requestedQuery: string;
  requestedQuerySeq: number;
  pdfDocState: LoadedPdfDocument | null;
  activePage: number;
  onPdfLoaded: (doc: LoadedPdfDocument) => void;
  onActivePageChange: (page: number) => void;
  onClose: () => void;
}

function renderHighlightedSnippet(snippet: string, query: string) {
  const normQuery = normalizeVietnamese(query);
  const terms = Array.from(new Set(normQuery.split(/\s+/).filter((t) => t.length >= 2)));
  if (!terms.length) return snippet;

  // Highlight matching words in raw snippet by comparing normalized words
  const tokens = snippet.split(/(\s+)/);
  return tokens.map((tok, i) => {
    const nt = normalizeVietnamese(tok);
    const isHit = nt.length >= 2 && terms.some((term) => nt.includes(term));
    return isHit ? <mark key={i}>{tok}</mark> : <Fragment key={i}>{tok}</Fragment>;
  });
}

export function PdfCheckerPanel({
  currentCard,
  requestedQuery,
  requestedQuerySeq,
  pdfDocState,
  activePage,
  onPdfLoaded,
  onActivePageChange,
  onClose,
}: PdfCheckerPanelProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [indexing, setIndexing] = useState<{ current: number; total: number } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [scale, setScale] = useState(1.1);
  const [viewTab, setViewTab] = useState<'results' | 'viewer'>('results');
  const [pageInput, setPageInput] = useState('1');

  useEffect(() => {
    setPageInput(String(activePage));
  }, [activePage]);

  // Sync query when user clicks "Soi trong PDF" or a yellow keyword chip on the card
  useEffect(() => {
    if (requestedQuerySeq > 0 && requestedQuery) {
      setSearchQuery(requestedQuery);
      setViewTab('results');
    }
  }, [requestedQuery, requestedQuerySeq]);

  const matches: PdfSearchMatch[] = useMemo(() => {
    if (!pdfDocState || !searchQuery.trim()) return [];
    return searchPdfPages(pdfDocState.pages, searchQuery, 15);
  }, [pdfDocState, searchQuery]);

  async function handleFileSelect(file: File | undefined) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      setLoadError('Vui lòng chọn đúng định dạng file giáo trình (.pdf)');
      return;
    }

    setLoadError(null);
    setIndexing({ current: 0, total: 1 });
    try {
      const loaded = await loadAndIndexPdf(file, (cur, total) => {
        setIndexing({ current: cur, total });
      });
      onPdfLoaded(loaded);
      onActivePageChange(1);
      // Auto-run search for current card immediately once PDF is ready!
      if (currentCard) {
        const autoQ = buildCardAutoQuery(
          currentCard.highlights,
          currentCard.searchKeywords,
          currentCard.sourceText
        );
        setSearchQuery(autoQ);
        setViewTab('results');
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Không thể đọc file PDF này.');
    } finally {
      setIndexing(null);
    }
  }

  const handleAutoCheckCard = () => {
    if (!currentCard) return;
    const autoQ = buildCardAutoQuery(
      currentCard.highlights,
      currentCard.searchKeywords,
      currentCard.sourceText
    );
    setSearchQuery(autoQ);
    setViewTab('results');
  };

  return (
    <section className="cute-panel pdf-panel pdf-panel-wrapper" aria-label="Đối chiếu giáo trình PDF">
      {/* Panel Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          <span
            style={{
              width: 34,
              height: 34,
              borderRadius: 12,
              background: 'var(--sky-soft)',
              display: 'grid',
              placeItems: 'center',
              flexShrink: 0,
            }}
          >
            📖
          </span>
          <div style={{ minWidth: 0 }}>
            <h2 style={{ margin: 0, fontFamily: 'var(--font-display)', fontSize: '1rem', fontWeight: 900 }}>
              Check Fact Giáo Trình PDF
            </h2>
            <p
              style={{
                margin: 0,
                fontSize: '0.73rem',
                color: 'var(--ink-muted)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}
            >
              {pdfDocState
                ? `${pdfDocState.fileName} (${pdfDocState.numPages} trang)`
                : 'Import PDF trực tiếp trên máy (100% riêng tư)'}
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 6 }}>
          {pdfDocState && (
            <button
              type="button"
              className="btn btn-soft btn-sm"
              onClick={() => fileInputRef.current?.click()}
              title="Đổi file PDF khác"
            >
              <FileUp size={13} />
              Đổi PDF
            </button>
          )}
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} title="Thu gọn bảng PDF">
            <X size={15} />
          </button>
        </div>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept="application/pdf,.pdf"
        style={{ display: 'none' }}
        onChange={(e) => {
          handleFileSelect(e.target.files?.[0]);
          e.target.value = '';
        }}
      />

      {/* Error banner */}
      {loadError && (
        <div
          style={{
            padding: '8px 12px',
            borderRadius: 12,
            background: 'var(--coral-soft)',
            color: '#b82532',
            fontSize: '0.82rem',
            fontWeight: 700,
          }}
        >
          ⚠️ {loadError}
        </div>
      )}

      {/* Indexing Progress */}
      {indexing && (
        <div
          style={{
            padding: 14,
            borderRadius: 16,
            background: 'var(--sky-soft)',
            border: '2px solid var(--sky-border)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', fontWeight: 800, marginBottom: 6 }}>
            <span>⚡ Đang đọc & lập chỉ mục giáo trình PDF…</span>
            <span>
              {indexing.current} / {indexing.total} trang
            </span>
          </div>
          <div className="progress-track">
            <div
              className="progress-fill"
              style={{ width: `${Math.round((indexing.current / Math.max(indexing.total, 1)) * 100)}%` }}
            />
          </div>
        </div>
      )}

      {/* Empty state: Dropzone */}
      {!pdfDocState && !indexing && (
        <div
          className={`pdf-dropzone ${dragOver ? 'drag-over' : ''}`}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFileSelect(e.dataTransfer.files?.[0]);
          }}
        >
          <div style={{ fontSize: '2.2rem', marginBottom: 8 }}>📚✨</div>
          <div style={{ fontFamily: 'var(--font-display)', fontWeight: 900, fontSize: '1rem', marginBottom: 4 }}>
            Kéo thả file PDF giáo trình LSĐ vào đây
          </div>
          <p style={{ margin: '0 0 14px', fontSize: '0.82rem', color: 'var(--ink-secondary)' }}>
            hoặc bấm để chọn file <code>.pdf</code> từ máy của bạn.
            <br />
            Mọi thao tác tìm kiếm & xem trang chạy 100% trên trình duyệt localhost!
          </p>
          <button type="button" className="btn btn-sky btn-sm">
            <FileUp size={15} />
            Chọn file PDF Giáo trình
          </button>
        </div>
      )}

      {/* Loaded PDF controls */}
      {pdfDocState && !indexing && (
        <>
          {/* Search box + Auto-check button */}
          <div style={{ display: 'flex', gap: 8 }}>
            <div className="search-box" style={{ flex: 1 }}>
              <Search size={15} className="search-icon" />
              <input
                type="text"
                placeholder="Tìm từ khóa trong giáo trình PDF (không cần dấu)..."
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setViewTab('results');
                }}
              />
            </div>
            <button
              type="button"
              className="btn btn-sun btn-sm"
              onClick={handleAutoCheckCard}
              title="Tự động tìm nội dung thẻ đang học trong PDF"
            >
              <Sparkles size={14} />
              Soi thẻ này
            </button>
          </div>

          {/* Suggested Keyword Chips from Current Card */}
          {currentCard && currentCard.searchKeywords.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, alignItems: 'center' }}>
              <span style={{ fontSize: '0.73rem', fontWeight: 800, color: 'var(--ink-muted)' }}>Gợi ý:</span>
              {currentCard.searchKeywords.map((kw, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="kw-chip"
                  style={{ fontSize: '0.74rem', padding: '3px 9px' }}
                  onClick={() => {
                    setSearchQuery(kw);
                    setViewTab('results');
                  }}
                >
                  {kw.length > 30 ? `${kw.slice(0, 30)}…` : kw}
                </button>
              ))}
            </div>
          )}

          {/* Tab Switcher */}
          <div style={{ display: 'flex', gap: 6, borderBottom: '2px solid var(--border-warm)', paddingBottom: 8 }}>
            <button
              type="button"
              className={`btn btn-sm ${viewTab === 'results' ? 'btn-pink' : 'btn-ghost'}`}
              onClick={() => setViewTab('results')}
            >
              <Search size={13} />
              Kết quả ({matches.length})
            </button>
            <button
              type="button"
              className={`btn btn-sm ${viewTab === 'viewer' ? 'btn-sky' : 'btn-ghost'}`}
              onClick={() => setViewTab('viewer')}
            >
              <BookOpen size={13} />
              Xem trang PDF (tr.{activePage})
            </button>
          </div>

          {/* Tab 1: Search Results */}
          {viewTab === 'results' && (
            <div className="pdf-results-scroll">
              {!searchQuery.trim() ? (
                <div style={{ textAlign: 'center', padding: '24px 10px', color: 'var(--ink-muted)', fontSize: '0.85rem' }}>
                  Nhập từ khóa hoặc bấm <strong>Soi thẻ này</strong> để tra cứu giáo trình ngay!
                </div>
              ) : matches.length === 0 ? (
                <div style={{ textAlign: 'center', padding: '24px 10px', color: 'var(--ink-muted)', fontSize: '0.85rem' }}>
                  Không tìm thấy đoạn khớp với <strong>“{searchQuery}”</strong>.
                  <br />
                  Thử rút gọn còn 2–3 từ khóa chính (ví dụ năm hoặc tên sự kiện).
                </div>
              ) : (
                matches.map((m) => (
                  <button
                    key={m.pageNumber}
                    type="button"
                    className={`pdf-match-item ${m.pageNumber === activePage ? 'active' : ''}`}
                    onClick={() => {
                      onActivePageChange(m.pageNumber);
                      setViewTab('viewer');
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                      <span className="pill pill-sky">📄 Trang {m.pageNumber}</span>
                      <span style={{ fontSize: '0.73rem', fontWeight: 700, color: 'var(--pink-primary)' }}>
                        Mở trang này →
                      </span>
                    </div>
                    <div className="pdf-snippet">{renderHighlightedSnippet(m.snippet, searchQuery)}</div>
                  </button>
                ))
              )}
            </div>
          )}

          {/* Tab 2: Live PDF Page Viewer */}
          {viewTab === 'viewer' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, minHeight: 0, flex: 1 }}>
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 6,
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <button
                    type="button"
                    className="btn btn-soft btn-sm"
                    disabled={activePage <= 1}
                    onClick={() => onActivePageChange(Math.max(1, activePage - 1))}
                  >
                    <ChevronLeft size={14} />
                  </button>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const p = Number(pageInput);
                      if (!Number.isNaN(p) && p >= 1 && p <= pdfDocState.numPages) {
                        onActivePageChange(p);
                      } else {
                        setPageInput(String(activePage));
                      }
                    }}
                    style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: '0.82rem', fontWeight: 700 }}
                  >
                    <span>Tr.</span>
                    <input
                      type="text"
                      value={pageInput}
                      onChange={(e) => setPageInput(e.target.value)}
                      style={{
                        width: 46,
                        textAlign: 'center',
                        padding: '4px 6px',
                        borderRadius: 10,
                        border: '2px solid var(--border-warm)',
                        fontWeight: 800,
                      }}
                    />
                    <span>/ {pdfDocState.numPages}</span>
                  </form>
                  <button
                    type="button"
                    className="btn btn-soft btn-sm"
                    disabled={activePage >= pdfDocState.numPages}
                    onClick={() => onActivePageChange(Math.min(pdfDocState.numPages, activePage + 1))}
                  >
                    <ChevronRight size={14} />
                  </button>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setScale((s) => Math.max(0.6, +(s - 0.15).toFixed(2)))}
                    title="Thu nhỏ"
                  >
                    <ZoomOut size={14} />
                  </button>
                  <span style={{ fontSize: '0.78rem', fontWeight: 800 }}>{Math.round(scale * 100)}%</span>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setScale((s) => Math.min(2.2, +(s + 0.15).toFixed(2)))}
                    title="Phóng to"
                  >
                    <ZoomIn size={14} />
                  </button>
                </div>
              </div>

              <PdfPageCanvas pdfDoc={pdfDocState.pdfDoc} pageNumber={activePage} scale={scale} />
            </div>
          )}
        </>
      )}
    </section>
  );
}
