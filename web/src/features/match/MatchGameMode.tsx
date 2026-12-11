import {
  AlertCircle,
  ArrowRight,
  Bookmark,
  Check,
  ChevronDown,
  ChevronUp,
  Flame,
  RotateCcw,
  Timer,
  Trash2,
  Trophy,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocalStorage } from '../../hooks/useLocalStorage';
import type { ChapterFilter, CongressMatchData, MatchPair } from '../../types/flashcard';
import { shuffleArray } from '../../utils/textUtils';
import { CongressMatchMode } from './CongressMatchMode';

type MatchSubMode = 'general' | 'congress';

interface MatchGameModeProps {
  pairs: MatchPair[];
  congressData: CongressMatchData;
  chapterFilter: ChapterFilter;
}

interface WrongAttempt {
  leftId: string;
  rightId: string;
}

interface WrongPairReviewItem {
  pair: MatchPair;
  wrongRightTexts: string[];
}

const ROUND_PAIRS = 5;

export function MatchGameMode({ pairs, congressData, chapterFilter }: MatchGameModeProps) {
  const [subMode, setSubMode] = useLocalStorage<MatchSubMode>('ptit_lsd_match_submode_v1', 'general');
  const [trickyOnly, setTrickyOnly] = useState(false);
  const [bestTime, setBestTime] = useLocalStorage<number | null>('ptit_lsd_match_best_v2', null);
  const [unrememberedIds, setUnrememberedIds] = useLocalStorage<string[]>(
    'ptit_lsd_match_unremembered_v1',
    []
  );

  const pairMap = useMemo(() => new Map(pairs.map((p) => [p.id, p])), [pairs]);

  const pool = useMemo(() => {
    return pairs.filter((p) => {
      if (trickyOnly && !p.isTricky) return false;
      if (chapterFilter !== 'all' && p.chapterId !== chapterFilter) return false;
      return true;
    });
  }, [pairs, chapterFilter, trickyOnly]);

  const unrememberedPairs = useMemo(() => {
    const result: MatchPair[] = [];
    for (const id of unrememberedIds) {
      const pair = pairMap.get(id);
      if (!pair) continue;
      if (chapterFilter !== 'all' && pair.chapterId !== chapterFilter) continue;
      result.push(pair);
    }
    return result;
  }, [unrememberedIds, pairMap, chapterFilter]);

  const [leftItems, setLeftItems] = useState<MatchPair[]>([]);
  const [rightItems, setRightItems] = useState<MatchPair[]>([]);
  const [selectedLeft, setSelectedLeft] = useState<string | null>(null);
  const [selectedRight, setSelectedRight] = useState<string | null>(null);
  const [matchedIds, setMatchedIds] = useState<string[]>([]);
  const [wrongPair, setWrongPair] = useState<{ left: string; right: string } | null>(null);
  const [mistakes, setMistakes] = useState(0);
  const [roundWrongAttempts, setRoundWrongAttempts] = useState<WrongAttempt[]>([]);
  const [showRoundReview, setShowRoundReview] = useState(true);
  const [unrememberedOpen, setUnrememberedOpen] = useState(false);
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
    const picked = shuffleArray(pool).slice(0, Math.min(ROUND_PAIRS, pool.length));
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

  // Stopwatch (pauses while unremembered list modal is open or when switched to Congress sub-mode)
  useEffect(() => {
    if (subMode !== 'general' || !running || unrememberedOpen) return;
    const start = performance.now() - elapsedMs;
    const timer = window.setInterval(() => {
      setElapsedMs(performance.now() - start);
    }, 100);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subMode, running, unrememberedOpen]);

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

  const isComplete = leftItems.length > 0 && matchedIds.length === leftItems.length;
  const secondsDisplay = (elapsedMs / 1000).toFixed(1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Dedicated Sub-mode Switcher inside Match */}
      <div className="match-mode-switcher" role="tablist" aria-label="Chọn chế độ ghép cặp">
        <button
          type="button"
          role="tab"
          aria-selected={subMode === 'general'}
          className={`match-mode-btn ${subMode === 'general' ? 'active' : ''}`}
          onClick={() => setSubMode('general')}
        >
          <span>🧩</span>
          <span>Ghép cặp tổng hợp</span>
          <span className="match-mode-count">{pairs.length} cặp</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={subMode === 'congress'}
          className={`match-mode-btn is-congress ${subMode === 'congress' ? 'active' : ''}`}
          onClick={() => setSubMode('congress')}
        >
          <span>🏛️</span>
          <span>Ghép cặp Đại hội (Giáo trình)</span>
          <span className="match-mode-count">{congressData.meta.totalPairs} cặp</span>
        </button>
      </div>

      {subMode === 'congress' ? (
        <CongressMatchMode data={congressData} chapterFilter={chapterFilter} />
      ) : (
        <>
          {/* Top Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className={`btn btn-sm ${trickyOnly ? 'btn-pink' : 'btn-ghost'}`}
            onClick={() => setTrickyOnly((v) => !v)}
          >
            <Flame size={14} />
            {trickyOnly ? 'Đang bật: Bộ Siêu Dễ Nhầm' : 'Chỉ chơi Bộ Siêu Dễ Nhầm'}
          </button>

          <button type="button" className="btn btn-soft btn-sm" onClick={startBoard}>
            <RotateCcw size={14} />
            Đổi 5 cặp mới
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
            Kiến thức chưa nhớ ({unrememberedPairs.length})
          </button>
        </div>

        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <span className="pill pill-sky">
            <Timer size={13} /> {secondsDisplay}s
          </span>
          {bestTime !== null && (
            <span className="pill pill-yellow">
              <Trophy size={13} /> Kỷ lục: {bestTime}s
            </span>
          )}
        </div>
      </div>

      <div className="stage-card">
        {isComplete ? (
          <div style={{ textAlign: 'center', padding: '26px 12px' }}>
            <div style={{ fontSize: '3rem', marginBottom: 8 }}>🎉⚡</div>
            <h2 style={{ fontFamily: 'var(--font-display)', fontWeight: 900, margin: '0 0 6px' }}>
              Ghép chuẩn {leftItems.length} cặp trong {secondsDisplay} giây!
            </h2>
            <p style={{ color: 'var(--ink-secondary)', margin: '0 0 20px', fontSize: '0.92rem' }}>
              {mistakes === 0
                ? 'Không sai một nhịp nào — phản xạ quá đỉnh!'
                : `Chạm nhầm ${mistakes} lần — các đầu mục ghép sai đã được lưu vào Danh sách kiến thức chưa nhớ!`}
            </p>
            <button type="button" className="btn btn-pink btn-lg" onClick={startBoard}>
              🎮 Chơi ván tiếp theo (5 cặp mới)
            </button>

            {roundWrongReview.length > 0 && (
              <div className="match-wrong-box">
                <div className="match-wrong-header">
                  <h3 className="match-wrong-title">
                    <AlertCircle size={17} />
                    Xem lại các cặp ghép sai ({roundWrongReview.length} đầu mục)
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
                          <div className="match-wrong-side is-left">🌸 {pair.left}</div>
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
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: '0.84rem', fontWeight: 700, color: 'var(--ink-secondary)' }}>
                Bấm 1 thẻ bên trái rồi ghép với đáp án tương ứng bên phải!
              </span>
              <span className="pill pill-mint">
                Đã ghép {matchedIds.length} / {leftItems.length}
              </span>
            </div>

            <div className="match-board">
              <div className="match-col">
                <p className="match-col-title">🌸 Mốc / Sự kiện / Khái niệm</p>
                {leftItems.map((item) => {
                  const matched = matchedIds.includes(item.id);
                  const selected = selectedLeft === item.id;
                  const wrong = wrongPair?.left === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      disabled={matched}
                      className={`match-tile left-tile ${selected ? 'selected' : ''} ${matched ? 'matched' : ''} ${wrong ? 'wrong' : ''}`}
                      onClick={() => handlePickLeft(item.id)}
                    >
                      <span>{item.left}</span>
                      {matched && <Check size={18} />}
                    </button>
                  );
                })}
              </div>

              <div className="match-col">
                <p className="match-col-title">✨ Đáp án trọng tâm</p>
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

      {/* Unremembered Knowledge List Modal */}
      {unrememberedOpen && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Danh sách kiến thức chưa nhớ"
          onClick={() => setUnrememberedOpen(false)}
        >
          <div className="modal-sheet" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem', color: '#9e1f2a' }}>
                📌 Danh sách kiến thức chưa nhớ ({unrememberedPairs.length})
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
                <p style={{ textAlign: 'center', color: 'var(--ink-secondary)', margin: '28px 0', fontWeight: 600 }}>
                  🌟 Chưa có đầu mục nào bị ghép sai — tiếp tục giữ phong độ nhé!
                </p>
              ) : (
                unrememberedPairs.map((pair) => (
                  <div key={pair.id} className="match-wrong-card">
                    <div className="match-wrong-pair-row">
                      <div className="match-wrong-side is-left">🌸 {pair.left}</div>
                      <div className="match-wrong-arrow" aria-hidden="true">
                        <ArrowRight size={17} />
                      </div>
                      <div className="match-wrong-side is-right">✅ {pair.right}</div>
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

              <button type="button" className="btn btn-soft btn-sm" onClick={() => setUnrememberedOpen(false)}>
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
        </>
      )}
    </div>
  );
}
