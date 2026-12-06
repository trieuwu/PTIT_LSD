import { Check, Flame, RotateCcw, Timer, Trophy } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocalStorage } from '../../hooks/useLocalStorage';
import type { ChapterFilter, MatchPair } from '../../types/flashcard';
import { shuffleArray } from '../../utils/textUtils';

interface MatchGameModeProps {
  pairs: MatchPair[];
  chapterFilter: ChapterFilter;
}

const ROUND_PAIRS = 5;

export function MatchGameMode({ pairs, chapterFilter }: MatchGameModeProps) {
  const [trickyOnly, setTrickyOnly] = useState(false);
  const [bestTime, setBestTime] = useLocalStorage<number | null>('ptit_lsd_match_best_v2', null);

  const pool = useMemo(() => {
    return pairs.filter((p) => {
      if (trickyOnly && !p.isTricky) return false;
      if (chapterFilter !== 'all' && p.chapterId !== chapterFilter) return false;
      return true;
    });
  }, [pairs, chapterFilter, trickyOnly]);

  const [leftItems, setLeftItems] = useState<MatchPair[]>([]);
  const [rightItems, setRightItems] = useState<MatchPair[]>([]);
  const [selectedLeft, setSelectedLeft] = useState<string | null>(null);
  const [selectedRight, setSelectedRight] = useState<string | null>(null);
  const [matchedIds, setMatchedIds] = useState<string[]>([]);
  const [wrongPair, setWrongPair] = useState<{ left: string; right: string } | null>(null);
  const [mistakes, setMistakes] = useState(0);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [running, setRunning] = useState(false);

  const startBoard = useCallback(() => {
    const picked = shuffleArray(pool).slice(0, Math.min(ROUND_PAIRS, pool.length));
    setLeftItems(shuffleArray(picked));
    setRightItems(shuffleArray(picked));
    setSelectedLeft(null);
    setSelectedRight(null);
    setMatchedIds([]);
    setWrongPair(null);
    setMistakes(0);
    setElapsedMs(0);
    setRunning(picked.length > 0);
  }, [pool]);

  useEffect(() => {
    startBoard();
  }, [startBoard]);

  // Stopwatch
  useEffect(() => {
    if (!running) return;
    const start = performance.now() - elapsedMs;
    const timer = window.setInterval(() => {
      setElapsedMs(performance.now() - start);
    }, 100);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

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
        setWrongPair({ left: leftId, right: rightId });
        window.setTimeout(() => {
          setWrongPair(null);
          setSelectedLeft(null);
          setSelectedRight(null);
        }, 420);
      }
    },
    [matchedIds, leftItems.length, elapsedMs, bestTime, setBestTime]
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

  const isComplete = leftItems.length > 0 && matchedIds.length === leftItems.length;
  const secondsDisplay = (elapsedMs / 1000).toFixed(1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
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
                : `Chạm nhầm ${mistakes} lần — chơi thêm 1 ván nữa cho phá kỷ lục nhé!`}
            </p>
            <button type="button" className="btn btn-pink btn-lg" onClick={startBoard}>
              🎮 Chơi ván tiếp theo (5 cặp mới)
            </button>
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
    </div>
  );
}
