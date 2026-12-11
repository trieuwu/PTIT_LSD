import {
  AlertCircle,
  ArrowRight,
  Bookmark,
  BookOpen,
  Check,
  ChevronDown,
  ChevronUp,
  Flame,
  RotateCcw,
  Search,
  Timer,
  Trash2,
  Trophy,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocalStorage } from '../../hooks/useLocalStorage';
import type {
  ChapterFilter,
  CongressCategoryId,
  CongressMatchData,
  CongressMatchPair,
} from '../../types/flashcard';
import { shuffleArray } from '../../utils/textUtils';

interface CongressMatchModeProps {
  data: CongressMatchData;
  chapterFilter: ChapterFilter;
}

interface WrongAttempt {
  leftId: string;
  rightId: string;
}

interface WrongPairReviewItem {
  pair: CongressMatchPair;
  wrongRightTexts: string[];
}

const ROUND_PAIRS = 5;

function pickRoundPairs(pool: CongressMatchPair[], count: number): CongressMatchPair[] {
  const shuffled = shuffleArray(pool);
  const picked: CongressMatchPair[] = [];
  const usedCongressIds = new Set<string>();

  // Pass 1: avoid putting two congress_to_fact cards from the same Congress in the same round
  for (const item of shuffled) {
    if (picked.length >= count) break;
    if (item.pairMode === 'congress_to_fact' && usedCongressIds.has(item.congressId)) {
      continue;
    }
    picked.push(item);
    if (item.pairMode === 'congress_to_fact') {
      usedCongressIds.add(item.congressId);
    }
  }

  // Pass 2: if filtered pool is tiny, fill up remaining slots without duplicating pair IDs
  if (picked.length < Math.min(count, shuffled.length)) {
    const pickedIds = new Set(picked.map((p) => p.id));
    for (const item of shuffled) {
      if (picked.length >= count) break;
      if (pickedIds.has(item.id)) continue;
      picked.push(item);
      pickedIds.add(item.id);
    }
  }

  return picked;
}

export function CongressMatchMode({ data, chapterFilter }: CongressMatchModeProps) {
  const [categoryFilter, setCategoryFilter] = useState<'all' | CongressCategoryId>('all');
  const [trickyOnly, setTrickyOnly] = useState(false);
  const [bestTime, setBestTime] = useLocalStorage<number | null>(
    'ptit_lsd_congress_match_best_v1',
    null
  );
  const [unrememberedIds, setUnrememberedIds] = useLocalStorage<string[]>(
    'ptit_lsd_congress_match_unremembered_v1',
    []
  );

  const pairMap = useMemo(() => new Map(data.pairs.map((p) => [p.id, p])), [data.pairs]);
  const categoryMap = useMemo(
    () => new Map(data.categories.map((c) => [c.id, c])),
    [data.categories]
  );

  // Pool respecting chapter + tricky (used to compute live category badge counts)
  const basePool = useMemo(() => {
    return data.pairs.filter((p) => {
      if (trickyOnly && !p.isTricky) return false;
      if (chapterFilter !== 'all' && p.chapterId !== chapterFilter) return false;
      return true;
    });
  }, [data.pairs, chapterFilter, trickyOnly]);

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = { all: basePool.length };
    for (const c of data.categories) counts[c.id] = 0;
    for (const p of basePool) {
      counts[p.category] = (counts[p.category] ?? 0) + 1;
    }
    return counts;
  }, [basePool, data.categories]);

  const pool = useMemo(() => {
    if (categoryFilter === 'all') return basePool;
    return basePool.filter((p) => p.category === categoryFilter);
  }, [basePool, categoryFilter]);

  const unrememberedPairs = useMemo(() => {
    const result: CongressMatchPair[] = [];
    for (const id of unrememberedIds) {
      const pair = pairMap.get(id);
      if (!pair) continue;
      if (chapterFilter !== 'all' && pair.chapterId !== chapterFilter) continue;
      result.push(pair);
    }
    return result;
  }, [unrememberedIds, pairMap, chapterFilter]);

  const [leftItems, setLeftItems] = useState<CongressMatchPair[]>([]);
  const [rightItems, setRightItems] = useState<CongressMatchPair[]>([]);
  const [selectedLeft, setSelectedLeft] = useState<string | null>(null);
  const [selectedRight, setSelectedRight] = useState<string | null>(null);
  const [matchedIds, setMatchedIds] = useState<string[]>([]);
  const [wrongPair, setWrongPair] = useState<{ left: string; right: string } | null>(null);
  const [mistakes, setMistakes] = useState(0);
  const [roundWrongAttempts, setRoundWrongAttempts] = useState<WrongAttempt[]>([]);
  const [showRoundReview, setShowRoundReview] = useState(true);
  const [unrememberedOpen, setUnrememberedOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [guideSearch, setGuideSearch] = useState('');
  const [elapsedMs, setElapsedMs] = useState(0);
  const [running, setRunning] = useState(false);

  const wrongTimerRef = useRef<number | null>(null);

  const clearWrongTimer = useCallback(() => {
    if (wrongTimerRef.current !== null) {
      window.clearTimeout(wrongTimerRef.current);
      wrongTimerRef.current = null;
    }
  }, []);

  useEffect(() => clearWrongTimer, [clearWrongTimer]);

  const startBoard = useCallback(() => {
    clearWrongTimer();
    const picked = pickRoundPairs(pool, Math.min(ROUND_PAIRS, pool.length));
    setLeftItems(shuffleArray(picked));
    setRightItems(shuffleArray(picked));
    setSelectedLeft(null);
    setSelectedRight(null);
    setMatchedIds([]);
    setWrongPair(null);
    setMistakes(0);
    setRoundWrongAttempts([]);
    setShowRoundReview(true);
    setElapsedMs(0);
    setRunning(picked.length > 0);
  }, [pool, clearWrongTimer]);

  useEffect(() => {
    startBoard();
  }, [startBoard]);

  // Pause stopwatch while any modal is open
  useEffect(() => {
    if (!running || unrememberedOpen || guideOpen) return;
    const start = performance.now() - elapsedMs;
    const timer = window.setInterval(() => {
      setElapsedMs(performance.now() - start);
    }, 100);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running, unrememberedOpen, guideOpen]);

  const roundWrongReview = useMemo<WrongPairReviewItem[]>(() => {
    if (roundWrongAttempts.length === 0) return [];
    const orderedIds: string[] = [];
    const wrongRightMap = new Map<string, string[]>();

    for (const attempt of roundWrongAttempts) {
      const leftPair = pairMap.get(attempt.leftId);
      const rightPair = pairMap.get(attempt.rightId);
      if (!leftPair || !rightPair) continue;

      if (!orderedIds.includes(attempt.leftId)) orderedIds.push(attempt.leftId);

      const list = wrongRightMap.get(attempt.leftId) ?? [];
      if (!list.includes(rightPair.right)) {
        list.push(rightPair.right);
        wrongRightMap.set(attempt.leftId, list);
      }
    }

    return orderedIds
      .map((id) => {
        const pair = pairMap.get(id);
        if (!pair) return null;
        return {
          pair,
          wrongRightTexts: wrongRightMap.get(id) ?? [],
        };
      })
      .filter((item): item is WrongPairReviewItem => item !== null);
  }, [roundWrongAttempts, pairMap]);

  const evaluatePair = useCallback(
    (leftId: string, rightId: string) => {
      if (leftId === rightId) {
        const nextMatched = [...matchedIds, leftId];
        setMatchedIds(nextMatched);
        setSelectedLeft(null);
        setSelectedRight(null);

        if (nextMatched.length === leftItems.length && leftItems.length > 0) {
          setRunning(false);
          const sec = +(elapsedMs / 1000).toFixed(1);
          if (bestTime === null || sec < bestTime) {
            setBestTime(sec);
          }
        }
      } else {
        setMistakes((m) => m + 1);
        setRoundWrongAttempts((prev) => [...prev, { leftId, rightId }]);
        setUnrememberedIds((prev) => (prev.includes(leftId) ? prev : [...prev, leftId]));

        setWrongPair({ left: leftId, right: rightId });
        clearWrongTimer();
        wrongTimerRef.current = window.setTimeout(() => {
          setWrongPair(null);
          setSelectedLeft(null);
          setSelectedRight(null);
          wrongTimerRef.current = null;
        }, 420);
      }
    },
    [matchedIds, leftItems.length, elapsedMs, bestTime, setBestTime, setUnrememberedIds, clearWrongTimer]
  );

  const handlePickLeft = (id: string) => {
    if (matchedIds.includes(id) || wrongPair) return;
    if (selectedRight) {
      evaluatePair(id, selectedRight);
    } else {
      setSelectedLeft(selectedLeft === id ? null : id);
    }
  };

  const handlePickRight = (id: string) => {
    if (matchedIds.includes(id) || wrongPair) return;
    if (selectedLeft) {
      evaluatePair(selectedLeft, id);
    } else {
      setSelectedRight(selectedRight === id ? null : id);
    }
  };

  const handleMarkRemembered = (id: string) => {
    setUnrememberedIds((prev) => prev.filter((itemId) => itemId !== id));
  };

  const handleClearUnremembered = () => {
    const visibleIds = new Set(unrememberedPairs.map((p) => p.id));
    setUnrememberedIds((prev) => prev.filter((id) => !visibleIds.has(id)));
  };

  const filteredCongresses = useMemo(() => {
    const q = guideSearch.trim().toLowerCase();
    return data.congresses.filter((c) => {
      if (chapterFilter !== 'all' && c.chapterId !== chapterFilter) return false;
      if (!q) return true;
      const haystack = [
        c.shortName,
        c.fullName,
        c.time,
        c.location,
        c.leader,
        c.themeOrLabel,
        ...c.highlights,
        ...c.changes,
        ...c.numbers,
      ]
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [data.congresses, chapterFilter, guideSearch]);

  const isComplete = leftItems.length > 0 && matchedIds.length === leftItems.length;
  const secondsDisplay = (elapsedMs / 1000).toFixed(1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Congress Category Pills */}
      <div className="congress-cat-bar" role="group" aria-label="Nhóm kiến thức Đại hội">
        <button
          type="button"
          className={`congress-cat-pill ${categoryFilter === 'all' ? 'active' : ''}`}
          onClick={() => setCategoryFilter('all')}
        >
          <span>🌈</span>
          <span>Tất cả ({categoryCounts.all ?? 0})</span>
        </button>
        {data.categories.map((cat) => (
          <button
            key={cat.id}
            type="button"
            className={`congress-cat-pill ${categoryFilter === cat.id ? 'active' : ''}`}
            onClick={() => setCategoryFilter(cat.id)}
            title={cat.description}
          >
            <span>{cat.emoji}</span>
            <span>
              {cat.label} ({categoryCounts[cat.id] ?? 0})
            </span>
          </button>
        ))}
      </div>

      {/* Action & Timer Bar */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 8,
        }}
      >
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className={`btn btn-sm ${trickyOnly ? 'btn-pink' : 'btn-ghost'}`}
            onClick={() => setTrickyOnly((v) => !v)}
          >
            <Flame size={14} />
            {trickyOnly ? 'Đang bật: Dễ nhầm Đại hội' : 'Chỉ chơi cặp Dễ nhầm'}
          </button>

          <button type="button" className="btn btn-soft btn-sm" onClick={startBoard}>
            <RotateCcw size={14} />
            Đổi {Math.min(ROUND_PAIRS, pool.length)} cặp mới
          </button>

          <button
            type="button"
            className="btn btn-sm btn-ghost"
            style={
              unrememberedPairs.length > 0
                ? { borderColor: '#ffb3ba', color: '#b42331', background: 'var(--coral-soft)' }
                : undefined
            }
            onClick={() => setUnrememberedOpen(true)}
          >
            <Bookmark size={14} />
            Chưa nhớ ({unrememberedPairs.length})
          </button>

          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={() => setGuideOpen(true)}
          >
            <BookOpen size={14} />
            Tra cứu 14 mốc Đại hội
          </button>
        </div>

        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <span className="pill pill-sky">
            <Timer size={13} /> {secondsDisplay}s
          </span>
          {bestTime !== null && (
            <span className="pill pill-yellow">
              <Trophy size={13} /> Kỷ lục ĐH: {bestTime}s
            </span>
          )}
        </div>
      </div>

      <div className="stage-card">
        {pool.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '28px 12px' }}>
            <div style={{ fontSize: '2.4rem', marginBottom: 8 }}>🔎🏛️</div>
            <p style={{ fontWeight: 800, margin: '0 0 8px' }}>
              Không có cặp ghép Đại hội nào khớp bộ lọc hiện tại.
            </p>
            <p style={{ color: 'var(--ink-secondary)', fontSize: '0.9rem', margin: '0 0 16px' }}>
              Các cặp so sánh biến động số liệu & thay đổi tư duy xuyên suốt các Đại hội thường nằm ở{' '}
              <strong>Tất cả 3 chương</strong> hoặc <strong>Chương 3</strong>.
            </p>
            <button
              type="button"
              className="btn btn-pink btn-sm"
              onClick={() => {
                setCategoryFilter('all');
                setTrickyOnly(false);
              }}
            >
              Đặt lại bộ lọc nhóm Đại hội
            </button>
          </div>
        ) : isComplete ? (
          <div style={{ textAlign: 'center', padding: '26px 12px' }}>
            <div style={{ fontSize: '3rem', marginBottom: 8 }}>🏛️✨</div>
            <h2 style={{ fontFamily: 'var(--font-display)', fontWeight: 900, margin: '0 0 6px' }}>
              Ghép chuẩn {leftItems.length} cặp Đại hội trong {secondsDisplay} giây!
            </h2>
            <p style={{ color: 'var(--ink-secondary)', margin: '0 0 20px', fontSize: '0.92rem' }}>
              {mistakes === 0
                ? 'Không nhầm một kỳ Đại hội nào — nắm chắc giáo trình rồi!'
                : `Chạm nhầm ${mistakes} lần — xem ngay giải thích điểm thay đổi & số trang Giáo trình bên dưới nhé!`}
            </p>
            <button type="button" className="btn btn-pink btn-lg" onClick={startBoard}>
              🎮 Chơi ván tiếp theo ({Math.min(ROUND_PAIRS, pool.length)} cặp mới)
            </button>

            {roundWrongReview.length > 0 && (
              <div className="match-wrong-box">
                <div className="match-wrong-header">
                  <h3 className="match-wrong-title">
                    <AlertCircle size={17} />
                    Xem lại các cặp Đại hội ghép sai ({roundWrongReview.length} đầu mục)
                  </h3>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setShowRoundReview((v) => !v)}
                  >
                    {showRoundReview ? (
                      <>
                        Thu gọn <ChevronUp size={14} />
                      </>
                    ) : (
                      <>
                        Xem chi tiết <ChevronDown size={14} />
                      </>
                    )}
                  </button>
                </div>

                {showRoundReview && (
                  <div className="match-wrong-list">
                    {roundWrongReview.map(({ pair, wrongRightTexts }) => (
                      <div key={pair.id} className="match-wrong-card">
                        <div className="match-wrong-pair-row">
                          <div className="match-wrong-side is-left">🏛️ {pair.left}</div>
                          <div className="match-wrong-arrow" aria-hidden="true">
                            <ArrowRight size={17} />
                          </div>
                          <div className="match-wrong-side is-right">✅ {pair.right}</div>
                        </div>

                        {wrongRightTexts.length > 0 && (
                          <div className="match-wrong-notes">
                            {wrongRightTexts.map((txt, idx) => (
                              <div key={idx} className="match-wrong-note">
                                ❌ Bạn từng ghép nhầm với: “{txt}”
                              </div>
                            ))}
                          </div>
                        )}

                        {pair.changeNote && (
                          <div className="match-change-note">💡 {pair.changeNote}</div>
                        )}

                        <div className="match-citation-note">
                          📖 <strong>Giáo trình tr. {pair.citation.page}:</strong> “
                          {pair.citation.quote}”
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: 8,
              }}
            >
              <span style={{ fontSize: '0.84rem', fontWeight: 700, color: 'var(--ink-secondary)' }}>
                🏛️ Nguồn lọc 100% từ Giáo trình PDF (1930 → Đại hội XII 2016) • Không trùng Đại hội trong cùng 1 bảng!
              </span>
              <span className="pill pill-mint">
                Đã ghép {matchedIds.length} / {leftItems.length}
              </span>
            </div>

            <div className="match-board">
              <div className="match-col">
                <p className="match-col-title">🏛️ Đại hội / Trục thay đổi</p>
                {leftItems.map((item) => {
                  const matched = matchedIds.includes(item.id);
                  const selected = selectedLeft === item.id;
                  const wrong = wrongPair?.left === item.id;
                  const catInfo = categoryMap.get(item.category);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      disabled={matched}
                      className={`match-tile left-tile ${selected ? 'selected' : ''} ${matched ? 'matched' : ''} ${wrong ? 'wrong' : ''}`}
                      onClick={() => handlePickLeft(item.id)}
                    >
                      <span className="congress-tile-body">
                        {categoryFilter === 'all' && catInfo && (
                          <span className="congress-tile-tag">
                            {catInfo.emoji} {catInfo.label}
                          </span>
                        )}
                        <span>{item.left}</span>
                      </span>
                      {matched && <Check size={18} />}
                    </button>
                  );
                })}
              </div>

              <div className="match-col">
                <p className="match-col-title">✨ Mốc / Nội dung / Số liệu thay đổi</p>
                {rightItems.map((item) => {
                  const matched = matchedIds.includes(item.id);
                  const selected = selectedRight === item.id;
                  const wrong = wrongPair?.right === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      disabled={matched}
                      className={`match-tile right-tile ${selected ? 'selected' : ''} ${matched ? 'matched' : ''} ${wrong ? 'wrong' : ''}`}
                      onClick={() => handlePickRight(item.id)}
                    >
                      <span>{item.right}</span>
                      {matched && <Check size={18} />}
                    </button>
                  );
                })}
              </div>
            </div>
          </>
        )}
      </div>

      {/* Unremembered Congress Pairs Modal */}
      {unrememberedOpen && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Danh sách kiến thức Đại hội chưa nhớ"
          onClick={() => setUnrememberedOpen(false)}
        >
          <div className="modal-sheet" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <strong
                style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem', color: '#9e1f2a' }}
              >
                📌 Kiến thức Đại hội chưa nhớ ({unrememberedPairs.length})
              </strong>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                aria-label="Đóng"
                onClick={() => setUnrememberedOpen(false)}
              >
                <X size={16} />
              </button>
            </div>

            <div className="modal-body">
              {unrememberedPairs.length === 0 ? (
                <p
                  style={{
                    textAlign: 'center',
                    color: 'var(--ink-secondary)',
                    margin: '28px 0',
                    fontWeight: 600,
                  }}
                >
                  🌟 Chưa có cặp Đại hội nào bị ghép sai — giữ vững phong độ nhé!
                </p>
              ) : (
                unrememberedPairs.map((pair) => (
                  <div key={pair.id} className="match-wrong-card">
                    <div className="match-wrong-pair-row">
                      <div className="match-wrong-side is-left">🏛️ {pair.left}</div>
                      <div className="match-wrong-arrow" aria-hidden="true">
                        <ArrowRight size={17} />
                      </div>
                      <div className="match-wrong-side is-right">✅ {pair.right}</div>
                    </div>
                    {pair.changeNote && (
                      <div className="match-change-note">💡 {pair.changeNote}</div>
                    )}
                    <div className="match-citation-note">
                      📖 <strong>Giáo trình tr. {pair.citation.page}:</strong> “
                      {pair.citation.quote}”
                    </div>
                    <div className="match-wrong-card-actions">
                      <button
                        type="button"
                        className="btn btn-soft btn-sm"
                        onClick={() => handleMarkRemembered(pair.id)}
                      >
                        <Check size={14} />
                        Đã nhớ
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="match-modal-footer">
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={unrememberedPairs.length === 0}
                onClick={handleClearUnremembered}
              >
                <Trash2 size={14} />
                Xóa tất cả
              </button>

              <button
                type="button"
                className="btn btn-soft btn-sm"
                onClick={() => setUnrememberedOpen(false)}
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Quick Reference Modal for all 14 Congress Milestones */}
      {guideOpen && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Bảng tóm tắt 14 mốc Đại hội theo Giáo trình"
          onClick={() => setGuideOpen(false)}
        >
          <div className="modal-sheet congress-guide-sheet" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem' }}>
                🏛️ Tóm tắt {filteredCongresses.length} mốc Đại hội theo Giáo trình PDF (1930 → 2016)
              </strong>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                aria-label="Đóng"
                onClick={() => setGuideOpen(false)}
              >
                <X size={16} />
              </button>
            </div>

            <div style={{ padding: '10px 20px 0' }}>
              <div className="congress-search-wrap">
                <Search size={15} />
                <input
                  type="text"
                  className="congress-search-input"
                  value={guideSearch}
                  onChange={(e) => setGuideSearch(e.target.value)}
                  placeholder="Tìm nhanh: ĐH VI, đổi tên, 8 đặc trưng, lạm phát, Nguyễn Phú Trọng..."
                />
              </div>
            </div>

            <div className="modal-body" style={{ gap: 12 }}>
              {filteredCongresses.map((c) => (
                <article key={c.id} className="congress-guide-card">
                  <div className="congress-guide-head">
                    <strong>
                      {c.order}. {c.shortName}
                    </strong>
                    <span className="pill pill-lavender">📖 GT tr. {c.pages}</span>
                  </div>
                  <div className="congress-guide-meta">
                    <span>📅 {c.time}</span>
                    <span>📍 {c.location}</span>
                    <span>👤 {c.leader}</span>
                    <span>👥 {c.delegates} • {c.partyMembers}</span>
                  </div>
                  <div className="congress-guide-theme">⭐ {c.themeOrLabel}</div>

                  <div className="congress-guide-section">
                    <div className="congress-guide-label">📜 Nội dung đáng chú ý</div>
                    <ul>
                      {c.highlights.map((h, i) => (
                        <li key={i}>{h}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="congress-guide-section">
                    <div className="congress-guide-label">🔄 Điểm mới & Điều thay đổi</div>
                    <ul>
                      {c.changes.map((ch, i) => (
                        <li key={i}>{ch}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="congress-guide-section">
                    <div className="congress-guide-label">🔢 Số liệu nổi bật</div>
                    <ul>
                      {c.numbers.map((n, i) => (
                        <li key={i}>{n}</li>
                      ))}
                    </ul>
                  </div>
                </article>
              ))}
            </div>

            <div className="match-modal-footer">
              <span style={{ fontSize: '0.82rem', color: 'var(--ink-secondary)', fontWeight: 600 }}>
                Nguồn: Giáo trình Lịch sử Đảng Cộng sản Việt Nam (PDF)
              </span>
              <button
                type="button"
                className="btn btn-pink btn-sm"
                onClick={() => setGuideOpen(false)}
              >
                Vào ghép cặp ngay!
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
