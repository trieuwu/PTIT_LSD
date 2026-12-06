import { BookOpen, Lightbulb, List, RotateCcw, Shuffle } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocalStorage } from '../../hooks/useLocalStorage';
import type { ChapterFilter, Flashcard } from '../../types/flashcard';
import { shuffleArray } from '../../utils/textUtils';
import { CardListModal } from '../deck/CardListModal';
import { ClozeText } from './ClozeText';

interface FlashcardModeProps {
  cards: Flashcard[];
  chapterFilter: ChapterFilter;
}

export function FlashcardMode({ cards, chapterFilter }: FlashcardModeProps) {
  const [yellowOnly, setYellowOnly] = useState(true);
  const [masteredIds, setMasteredIds] = useLocalStorage<string[]>('ptit_lsd_mastered_v2', []);
  const [queue, setQueue] = useState<Flashcard[]>([]);
  const [isFlipped, setIsFlipped] = useState(false);
  const [showHints, setShowHints] = useState(false);
  const [showCitation, setShowCitation] = useState(false);
  const [listOpen, setListOpen] = useState(false);
  const [requeueToast, setRequeueToast] = useState(false);

  const filteredPool = useMemo(() => {
    return cards.filter((c) => {
      if (chapterFilter !== 'all' && c.chapterId !== chapterFilter) return false;
      if (yellowOnly && !c.hasYellowHighlight) return false;
      return true;
    });
  }, [cards, chapterFilter, yellowOnly]);

  const resetQueue = useCallback(
    (doShuffle = false) => {
      // Put unmastered cards first so learner focuses immediately on what's not learned yet!
      const masteredSet = new Set(masteredIds);
      const unmastered = filteredPool.filter((c) => !masteredSet.has(c.id));
      const base = unmastered.length > 0 ? unmastered : filteredPool;
      setQueue(doShuffle ? shuffleArray(base) : base);
      setIsFlipped(false);
      setShowHints(false);
      setShowCitation(false);
    },
    [filteredPool, masteredIds]
  );

  useEffect(() => {
    resetQueue(false);
    // Only re-init when filter changes (not on every mastery click!)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chapterFilter, yellowOnly, cards.length]);

  const currentCard = queue[0] ?? null;

  const handleForgot = useCallback(() => {
    if (!currentCard) return;
    setMasteredIds((prev) => prev.filter((id) => id !== currentCard.id));
    setQueue((prev) => {
      if (prev.length <= 1) return prev;
      const [first, ...rest] = prev;
      // Re-insert 3 cards ahead for active spaced repetition!
      const insertAt = Math.min(3, rest.length);
      return [...rest.slice(0, insertAt), first, ...rest.slice(insertAt)];
    });
    setIsFlipped(false);
    setShowHints(false);
    setShowCitation(false);
    setRequeueToast(true);
    window.setTimeout(() => setRequeueToast(false), 1400);
  }, [currentCard, setMasteredIds]);

  const handleRemembered = useCallback(() => {
    if (!currentCard) return;
    setMasteredIds((prev) => (prev.includes(currentCard.id) ? prev : [...prev, currentCard.id]));
    setQueue((prev) => prev.slice(1));
    setIsFlipped(false);
    setShowHints(false);
    setShowCitation(false);
  }, [currentCard, setMasteredIds]);

  // Keyboard shortcuts: Space flip, 1/ArrowLeft forgot, 2/ArrowRight remembered
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (listOpen || !currentCard) return;
      if (e.code === 'Space') {
        e.preventDefault();
        setIsFlipped((f) => !f);
      } else if (e.key === '1' || e.key === 'ArrowLeft') {
        e.preventDefault();
        handleForgot();
      } else if (e.key === '2' || e.key === 'ArrowRight') {
        e.preventDefault();
        handleRemembered();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [listOpen, currentCard, handleForgot, handleRemembered]);

  const masteredInPool = useMemo(() => {
    const set = new Set(masteredIds);
    return filteredPool.filter((c) => set.has(c.id)).length;
  }, [filteredPool, masteredIds]);

  const progressPct = filteredPool.length > 0 ? Math.round((masteredInPool / filteredPool.length) * 100) : 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Slim Top Controls */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className={`btn btn-sm ${yellowOnly ? 'btn-sun' : 'btn-ghost'}`}
            onClick={() => setYellowOnly((v) => !v)}
          >
            🖍️ {yellowOnly ? 'Đang lọc: Chỉ thẻ bôi vàng' : 'Chỉ học thẻ bôi vàng'}
          </button>

          <button type="button" className="btn btn-soft btn-sm" onClick={() => resetQueue(true)}>
            <Shuffle size={14} />
            Xáo trộn
          </button>

          <button type="button" className="btn btn-soft btn-sm" onClick={() => setListOpen(true)}>
            <List size={14} />
            Danh sách ({filteredPool.length})
          </button>
        </div>

        <span className="pill pill-mint">
          🌟 Đã nhớ {masteredInPool} / {filteredPool.length} ({progressPct}%)
        </span>
      </div>

      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${progressPct}%` }} />
      </div>

      {/* Main Card or Completed State */}
      {!currentCard ? (
        <div className="stage-card" style={{ textAlign: 'center', padding: '42px 24px' }}>
          <div style={{ fontSize: '3.2rem', marginBottom: 8 }}>🎊🌟</div>
          <h2 style={{ fontFamily: 'var(--font-display)', fontWeight: 900, margin: '0 0 8px' }}>
            Tuyệt vời! Bạn đã quét sạch toàn bộ thẻ trong mục này!
          </h2>
          <p style={{ color: 'var(--ink-secondary)', margin: '0 0 20px' }}>
            Chuyển sang tab <strong>⚡ Trắc nghiệm</strong> hoặc <strong>🧩 Ghép cặp</strong> để kiểm tra phản xạ ngay nhé!
          </p>
          <button
            type="button"
            className="btn btn-pink btn-lg"
            onClick={() => {
              const poolIds = new Set(filteredPool.map((c) => c.id));
              setMasteredIds((prev) => prev.filter((id) => !poolIds.has(id)));
              setQueue(shuffleArray(filteredPool));
              setIsFlipped(false);
            }}
          >
            <RotateCcw size={16} />
            Ôn lại vòng mới
          </button>
        </div>
      ) : (
        <>
          <div
            className={`flashcard-box ${isFlipped ? 'is-flipped' : ''} ${currentCard.hasYellowHighlight ? 'is-yellow' : ''}`}
            onClick={() => setIsFlipped((f) => !f)}
            role="button"
            tabIndex={0}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <span className="pill pill-pink">Còn {queue.length} thẻ</span>
                <span className="pill pill-sky">{currentCard.chapterCode}</span>
                {currentCard.hasYellowHighlight && <span className="pill pill-yellow">🖍️ Bôi vàng</span>}
              </div>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ink-muted)' }}>
                {currentCard.section}
              </span>
            </div>

            <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', padding: '12px 0' }}>
              {!isFlipped ? (
                <>
                  <div style={{ fontSize: '0.78rem', fontWeight: 900, color: 'var(--pink-primary)', textTransform: 'uppercase', marginBottom: 10 }}>
                    🐣 Mặt trước • Bấm thẻ (hoặc Space) để xem đáp án
                  </div>
                  {currentCard.type === 'cloze' ? (
                    <>
                      <ClozeText
                        key={currentCard.id}
                        text={currentCard.sourceText}
                        highlights={currentCard.highlights}
                        mode="hidden"
                        showHints={showHints}
                      />
                      <div style={{ marginTop: 14 }}>
                        <button
                          type="button"
                          className="btn btn-soft btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            setShowHints((h) => !h);
                          }}
                        >
                          <Lightbulb size={14} />
                          {showHints ? 'Ẩn gợi ý chữ đầu' : 'Gợi ý chữ đầu'}
                        </button>
                      </div>
                    </>
                  ) : (
                    <p className="card-main-text" style={{ fontSize: '1.26rem', fontWeight: 800 }}>
                      {currentCard.front}
                    </p>
                  )}
                </>
              ) : (
                <>
                  <div style={{ fontSize: '0.78rem', fontWeight: 900, color: 'var(--mint-dark)', textTransform: 'uppercase', marginBottom: 10 }}>
                    🌟 Đáp án chuẩn
                  </div>
                  {currentCard.highlights.length > 0 ? (
                    <ClozeText
                      key={`${currentCard.id}-b`}
                      text={currentCard.sourceText}
                      highlights={currentCard.highlights}
                      mode="revealed"
                    />
                  ) : currentCard.bullets.length > 1 ? (
                    <div>
                      <p className="card-main-text" style={{ fontWeight: 800, marginBottom: 8 }}>
                        {currentCard.front}
                      </p>
                      <ul style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6 }}>
                        {currentCard.bullets.map((b, i) => (
                          <li key={i} style={{ fontSize: '1rem' }}>{b}</li>
                        ))}
                      </ul>
                    </div>
                  ) : (
                    <p className="card-main-text">{currentCard.back}</p>
                  )}

                  {currentCard.citation && (
                    <div style={{ marginTop: 14 }} onClick={(e) => e.stopPropagation()}>
                      <button
                        type="button"
                        className="citation-toggle"
                        onClick={() => setShowCitation((v) => !v)}
                      >
                        <BookOpen size={13} />
                        {showCitation
                          ? `Ẩn nguyên văn Giáo trình (tr.${currentCard.citation.page})`
                          : `Trích dẫn nguyên văn Giáo trình (tr.${currentCard.citation.page})`}
                      </button>

                      {showCitation && (
                        <blockquote className="citation-quote">
                          “{currentCard.citation.quote}”
                          <cite>— Giáo trình Lịch sử Đảng Cộng sản Việt Nam, tr.{currentCard.citation.page}</cite>
                        </blockquote>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.76rem', color: 'var(--ink-muted)' }}>
              <span>{requeueToast ? '🔁 Đã xếp thẻ vừa rồi quay lại sau 3 thẻ!' : `Thẻ #${currentCard.order}`}</span>
              <span>Phím: Space lật • 1 Chưa nhớ • 2 Đã nhớ</span>
            </div>
          </div>

          {/* ONLY 2 BIG CLEAN BUTTONS */}
          <div className="two-btn-row">
            <button type="button" className="btn btn-pink btn-lg" onClick={handleForgot}>
              😅 Chưa nhớ — Lặp lại sau 3 thẻ (1)
            </button>
            <button type="button" className="btn btn-mint btn-lg" onClick={handleRemembered}>
              🌟 Đã nhớ rồi! (2)
            </button>
          </div>
        </>
      )}

      {listOpen && (
        <CardListModal
          cards={filteredPool}
          masteredIds={masteredIds}
          onPickCard={(picked) => {
            setQueue((prev) => [picked, ...prev.filter((c) => c.id !== picked.id)]);
            setIsFlipped(false);
            setShowHints(false);
          }}
          onClose={() => setListOpen(false)}
        />
      )}
    </div>
  );
}
