import { Search, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { Flashcard } from '../../types/flashcard';
import { normalizeVietnamese } from '../../utils/textUtils';

interface CardListModalProps {
  cards: Flashcard[];
  masteredIds: string[];
  onPickCard: (card: Flashcard) => void;
  onClose: () => void;
}

export function CardListModal({
  cards,
  masteredIds,
  onPickCard,
  onClose,
}: CardListModalProps) {
  const [query, setQuery] = useState('');
  const masteredSet = useMemo(() => new Set(masteredIds), [masteredIds]);

  const visible = useMemo(() => {
    const nq = normalizeVietnamese(query);
    if (!nq) return cards;
    return cards.filter((c) =>
      normalizeVietnamese(`${c.order} ${c.section} ${c.front} ${c.sourceText}`).includes(nq)
    );
  }, [cards, query]);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-sheet" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem' }}>
            📑 Chọn nhanh thẻ ({visible.length})
          </strong>
          <button type="button" className="btn btn-soft btn-sm" onClick={onClose}>
            <X size={15} />
            Đóng
          </button>
        </div>

        <div style={{ padding: '12px 20px 0' }}>
          <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
            <Search size={15} style={{ position: 'absolute', left: 13, color: 'var(--ink-muted)' }} />
            <input
              type="text"
              placeholder="Tìm nhanh theo từ khóa hoặc năm (không cần dấu)..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              style={{
                width: '100%',
                padding: '9px 14px 9px 36px',
                borderRadius: 999,
                border: '2px solid var(--border-warm)',
                background: 'var(--bg-cream)',
                outline: 'none',
                fontSize: '0.88rem',
              }}
            />
          </div>
        </div>

        <div className="modal-body">
          {visible.map((card) => (
            <button
              key={card.id}
              type="button"
              className="card-list-row"
              onClick={() => {
                onPickCard(card);
                onClose();
              }}
            >
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
                <span className="pill pill-pink">#{card.order}</span>
                <span className="pill pill-sky">{card.chapterCode}</span>
                {card.hasYellowHighlight && <span className="pill pill-yellow">🖍️ Bôi vàng</span>}
                {masteredSet.has(card.id) && <span className="pill pill-mint">🌟 Đã nhớ</span>}
              </div>
              <div style={{ fontSize: '0.88rem', fontWeight: 600, lineHeight: 1.5 }}>
                {card.sourceText.length > 150 ? `${card.sourceText.slice(0, 150)}…` : card.sourceText}
              </div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
