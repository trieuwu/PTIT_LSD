import { BookOpenCheck, Eye, Lightbulb, RotateCw, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import type { CardProgress, Flashcard } from '../../types/flashcard';
import { ClozeText } from './ClozeText';

interface FlashcardStageProps {
  card: Flashcard;
  cardIndex: number;
  totalInFilter: number;
  isFlipped: boolean;
  progress: CardProgress;
  onFlip: () => void;
  onSearchInPdf: (query: string) => void;
}

const TYPE_BADGE: Record<Flashcard['type'], { label: string; className: string }> = {
  cloze: { label: '🖍️ Điền khuyết (Bôi vàng)', className: 'pill-yellow' },
  qa: { label: '💬 Hỏi – Đáp', className: 'pill-lavender' },
  concept: { label: '📌 Kiến thức / Sự kiện', className: 'pill-sky' },
};

export function FlashcardStage({
  card,
  cardIndex,
  totalInFilter,
  isFlipped,
  progress,
  onFlip,
  onSearchInPdf,
}: FlashcardStageProps) {
  const [showClozeHints, setShowClozeHints] = useState(false);

  // Reset hint toggle whenever user switches cards
  useEffect(() => {
    setShowClozeHints(false);
  }, [card.id]);

  const badge = TYPE_BADGE[card.type];
  const yellowSpans = card.highlights.filter((h) => h.kind === 'yellow');

  return (
    <div className="card-scene">
      <div
        className={`flashcard-body ${isFlipped ? 'is-flipped' : ''} ${card.hasYellowHighlight ? 'is-yellow-card' : ''}`}
        onClick={onFlip}
        role="button"
        tabIndex={0}
        aria-label="Lật thẻ flashcard"
        onKeyDown={(e) => {
          if (e.key === 'Enter') onFlip();
        }}
      >
        {/* Top Metadata Row */}
        <div className="flashcard-meta-row">
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span className="pill pill-pink">
              Thẻ {cardIndex + 1} / {totalInFilter} (#{card.order})
            </span>
            <span className="pill pill-sky">{card.chapterCode}</span>
            <span className={`pill ${badge.className}`}>{badge.label}</span>
            {progress.mastery === 'mastered' && <span className="pill pill-mint">🌟 Đã thuộc</span>}
            {progress.factStatus === 'verified' && (
              <span className="pill pill-mint">
                ✅ Đúng PDF{progress.pdfPageRef ? ` (tr.${progress.pdfPageRef})` : ''}
              </span>
            )}
            {progress.factStatus === 'flagged' && <span className="pill pill-danger">⚠️ Cần sửa fact</span>}
          </div>

          <span className="flashcard-breadcrumb">{card.section}</span>
        </div>

        {/* Center Content */}
        <div className="flashcard-content-area">
          {!isFlipped ? (
            <>
              <div className="face-banner front">
                <span>🐣 Mặt trước • Thử nhớ lại nào!</span>
              </div>

              {card.type === 'cloze' ? (
                <ClozeText
                  key={card.id}
                  text={card.sourceText}
                  highlights={card.highlights}
                  mode="hidden"
                  showHints={showClozeHints}
                />
              ) : (
                <p className="card-main-text" style={{ fontSize: '1.26rem', fontWeight: 800 }}>
                  {card.front}
                </p>
              )}

              {card.type === 'cloze' && (
                <div style={{ marginTop: 16, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn btn-soft btn-sm"
                    onClick={(e) => {
                      e.stopPropagation();
                      setShowClozeHints((v) => !v);
                    }}
                  >
                    <Lightbulb size={14} />
                    {showClozeHints ? 'Ẩn gợi ý chữ đầu' : 'Gợi ý chữ cái đầu'}
                  </button>
                  <span style={{ fontSize: '0.78rem', color: 'var(--ink-muted)', alignSelf: 'center' }}>
                    💡 Mẹo: Bấm trực tiếp từng ô vàng để hé lộ lẻ, hoặc bấm thẻ để lật toàn bộ!
                  </span>
                </div>
              )}
            </>
          ) : (
            <>
              <div className="face-banner back">
                <span>🌟 Mặt sau • Nguyên văn đáp án từ LSĐ.docx</span>
              </div>

              {card.highlights.length > 0 ? (
                <ClozeText
                  key={`${card.id}-back`}
                  text={card.sourceText}
                  highlights={card.highlights}
                  mode="revealed"
                />
              ) : card.bullets.length > 1 ? (
                <div>
                  <p className="card-main-text" style={{ marginBottom: 8 }}>
                    {card.front}
                  </p>
                  <ul className="card-bullets">
                    {card.bullets.map((b, i) => (
                      <li key={i}>{b}</li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="card-main-text">{card.back}</p>
              )}

              {yellowSpans.length > 0 && (
                <div className="keywords-box" onClick={(e) => e.stopPropagation()}>
                  <p className="keywords-box-title">
                    🖍️ Từ khóa bôi vàng trọng tâm (bấm để tìm ngay trong PDF giáo trình)
                  </p>
                  <div className="keyword-chips">
                    {yellowSpans.map((sp, i) => (
                      <button
                        key={i}
                        type="button"
                        className="kw-chip"
                        onClick={() => onSearchInPdf(sp.text)}
                        title="Tìm cụm từ này trong PDF giáo trình"
                      >
                        <Search size={12} />
                        {sp.text.length > 52 ? `${sp.text.slice(0, 52)}…` : sp.text}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {progress.note.trim() && (
                <div
                  style={{
                    marginTop: 12,
                    padding: '10px 14px',
                    borderRadius: 14,
                    background: 'var(--lavender-soft)',
                    border: '1.5px solid var(--lavender-border)',
                    fontSize: '0.86rem',
                  }}
                >
                  <strong>📝 Ghi chú của bạn:</strong> {progress.note}
                </div>
              )}
            </>
          )}
        </div>

        {/* Card Bottom Bar */}
        <div className="flashcard-footer" onClick={(e) => e.stopPropagation()}>
          <span style={{ fontSize: '0.76rem', color: 'var(--ink-muted)', fontWeight: 600 }}>
            Nguồn: LSĐ.docx • Đoạn #{card.sourceParagraphs.map((p) => p + 1).join(', #')}
          </span>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-sky btn-sm"
              onClick={() => onSearchInPdf(card.searchKeywords[0] ?? card.sourceText.slice(0, 40))}
            >
              <BookOpenCheck size={14} />
              Soi trong PDF
            </button>

            <button type="button" className="btn btn-pink btn-sm" onClick={onFlip}>
              {isFlipped ? <RotateCw size={14} /> : <Eye size={14} />}
              {isFlipped ? 'Lật về mặt trước' : 'Xem đáp án (Space)'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
