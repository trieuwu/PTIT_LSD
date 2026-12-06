import { X } from 'lucide-react';
import type { Flashcard, ProgressMap } from '../../types/flashcard';

interface CardListModalProps {
  cards: Flashcard[];
  currentCardId: string | null;
  progressMap: ProgressMap;
  onSelectCard: (index: number) => void;
  onClose: () => void;
}

export function CardListModal({
  cards,
  currentCardId,
  progressMap,
  onSelectCard,
  onClose,
}: CardListModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-sheet" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <h2 style={{ margin: 0, fontFamily: 'var(--font-display)', fontSize: '1.1rem', fontWeight: 900 }}>
              📑 Danh sách thẻ đang lọc ({cards.length} thẻ)
            </h2>
            <p style={{ margin: '2px 0 0', fontSize: '0.8rem', color: 'var(--ink-muted)' }}>
              Bấm vào bất kỳ thẻ nào để nhảy thẳng tới ôn tập hoặc check fact
            </p>
          </div>
          <button type="button" className="btn btn-soft btn-sm" onClick={onClose}>
            <X size={16} />
            Đóng
          </button>
        </div>

        <div className="modal-body">
          {cards.map((card, idx) => {
            const p = progressMap[card.id];
            const isCurrent = card.id === currentCardId;
            return (
              <button
                key={card.id}
                type="button"
                className={`card-list-row ${isCurrent ? 'current' : ''}`}
                onClick={() => {
                  onSelectCard(idx);
                  onClose();
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, width: '100%', flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                    <span className="pill pill-pink">#{card.order}</span>
                    <span className="pill pill-sky">{card.chapterCode}</span>
                    {card.hasYellowHighlight && <span className="pill pill-yellow">🖍️ Bôi vàng</span>}
                    {p?.mastery === 'mastered' && <span className="pill pill-mint">🌟 Đã thuộc</span>}
                    {p?.factStatus === 'verified' && <span className="pill pill-mint">✅ Đúng PDF</span>}
                    {p?.factStatus === 'flagged' && <span className="pill pill-danger">⚠️ Cần sửa</span>}
                  </div>
                  <span style={{ fontSize: '0.74rem', color: 'var(--ink-muted)', fontWeight: 700 }}>
                    {card.section}
                  </span>
                </div>
                <div style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--ink-primary)', lineHeight: 1.5 }}>
                  {card.sourceText.length > 180 ? `${card.sourceText.slice(0, 180)}…` : card.sourceText}
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
