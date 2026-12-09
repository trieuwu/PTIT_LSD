import {
  ArrowLeft,
  ArrowRight,
  ExternalLink,
  RotateCcw,
  Shuffle,
  Sparkles,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocalStorage } from '../../hooks/useLocalStorage';
import type { ChapterFilter, LmsData, LmsQuestion } from '../../types/flashcard';
import { shuffleArray } from '../../utils/textUtils';

interface LmsModeProps {
  lmsData: LmsData;
  chapterFilter: ChapterFilter;
}

interface LmsSessionState {
  order: string[];
  optionsOrder: Record<string, number[]>;
  answers: Record<string, number>;
  index: number;
}

const LETTERS = ['A', 'B', 'C', 'D'];

function createSession(questions: LmsQuestion[]): LmsSessionState {
  const order = questions.map((q) => q.id);
  const optionsOrder: Record<string, number[]> = {};
  for (const q of questions) {
    optionsOrder[q.id] = shuffleArray([0, 1, 2, 3]);
  }
  return {
    order,
    optionsOrder,
    answers: {},
    index: 0,
  };
}

function isValidSession(session: LmsSessionState | undefined, validIds: Set<string>): session is LmsSessionState {
  if (!session || !Array.isArray(session.order) || session.order.length === 0) return false;
  if (!session.order.every((id) => validIds.has(id))) return false;
  if (!session.optionsOrder || !session.answers) return false;
  return session.order.every(
    (id) => Array.isArray(session.optionsOrder[id]) && session.optionsOrder[id].length === 4
  );
}

export function LmsMode({ lmsData, chapterFilter }: LmsModeProps) {
  const [selectedPartId, setSelectedPartId] = useState<string>('all');
  const [sessions, setSessions] = useLocalStorage<Record<string, LmsSessionState>>('ptit_lsd_lms_sessions_v2', {});
  const [confirmReset, setConfirmReset] = useState(false);

  // Reset part filter whenever top chapter filter changes
  useEffect(() => {
    setSelectedPartId('all');
    setConfirmReset(false);
  }, [chapterFilter]);

  const chapterParts = useMemo(
    () => (chapterFilter === 'all' ? [] : lmsData.parts.filter((p) => p.chapterId === chapterFilter)),
    [lmsData.parts, chapterFilter]
  );

  const scopeKey = chapterFilter === 'all' ? 'all' : selectedPartId === 'all' ? chapterFilter : selectedPartId;

  const scopeQuestions = useMemo(() => {
    if (chapterFilter === 'all') return lmsData.questions;
    if (selectedPartId === 'all') {
      return lmsData.questions.filter((q) => q.chapterId === chapterFilter);
    }
    return lmsData.questions.filter((q) => q.partId === selectedPartId);
  }, [lmsData.questions, chapterFilter, selectedPartId]);

  const questionsById = useMemo(
    () => Object.fromEntries(lmsData.questions.map((q) => [q.id, q])) as Record<string, LmsQuestion>,
    [lmsData.questions]
  );

  const validIds = useMemo(() => new Set(scopeQuestions.map((q) => q.id)), [scopeQuestions]);

  // Ensure a valid session exists for the active scope
  useEffect(() => {
    if (scopeQuestions.length === 0) return;
    setSessions((prev) => {
      if (isValidSession(prev[scopeKey], validIds)) return prev;
      return {
        ...prev,
        [scopeKey]: createSession(scopeQuestions),
      };
    });
  }, [scopeQuestions, scopeKey, validIds, setSessions]);

  const activeSession = useMemo(() => {
    const saved = sessions[scopeKey];
    if (isValidSession(saved, validIds)) return saved;
    return createSession(scopeQuestions);
  }, [sessions, scopeKey, validIds, scopeQuestions]);

  const updateSession = useCallback(
    (updater: (curr: LmsSessionState) => LmsSessionState) => {
      setSessions((prev) => {
        const base = isValidSession(prev[scopeKey], validIds)
          ? prev[scopeKey]
          : createSession(scopeQuestions);
        return {
          ...prev,
          [scopeKey]: updater(base),
        };
      });
    },
    [scopeKey, validIds, scopeQuestions, setSessions]
  );

  const safeIndex = Math.max(0, Math.min(activeSession.index, Math.max(activeSession.order.length - 1, 0)));
  const currentId = activeSession.order[safeIndex];
  const currentQ = currentId ? questionsById[currentId] : undefined;
  const currentOptionsOrder = currentId ? activeSession.optionsOrder[currentId] ?? [0, 1, 2, 3] : [0, 1, 2, 3];

  const currentAnswer = currentId ? activeSession.answers[currentId] : undefined;
  const isAnswered = (id: string) => Number.isInteger(activeSession.answers[id]);
  const isCorrect = (id: string) => {
    const q = questionsById[id];
    return Boolean(q && activeSession.answers[id] === q.correctIndex);
  };

  const isRevealed = Boolean(currentId && isAnswered(currentId));

  const { answeredCount, correctCount, wrongCount } = useMemo(() => {
    let answered = 0;
    let correct = 0;
    let wrong = 0;
    for (const id of activeSession.order) {
      if (Number.isInteger(activeSession.answers[id])) {
        answered += 1;
        const q = questionsById[id];
        if (q && activeSession.answers[id] === q.correctIndex) {
          correct += 1;
        } else {
          wrong += 1;
        }
      }
    }
    return { answeredCount: answered, correctCount: correct, wrongCount: wrong };
  }, [activeSession, questionsById]);

  const isCompleted = activeSession.order.length > 0 && answeredCount === activeSession.order.length;

  const scopeLabel = useMemo(() => {
    if (chapterFilter === 'all') return `Toàn bộ học phần (${lmsData.meta.totalQuestions} câu)`;
    const ch = lmsData.chapters.find((c) => c.id === chapterFilter);
    if (!ch) return 'Ôn theo LMS';
    if (selectedPartId === 'all') return `${ch.code} (${ch.questionCount} câu)`;
    const part = lmsData.parts.find((p) => p.id === selectedPartId);
    return part ? `${ch.code} · ${part.label}` : ch.code;
  }, [chapterFilter, selectedPartId, lmsData]);

  const handleChoose = useCallback(
    (originalOptionIndex: number) => {
      if (!currentId || isRevealed) return;
      updateSession((curr) => {
        if (Number.isInteger(curr.answers[currentId])) return curr;
        return {
          ...curr,
          answers: { ...curr.answers, [currentId]: originalOptionIndex },
        };
      });
    },
    [currentId, isRevealed, updateSession]
  );

  const handleGo = useCallback(
    (delta: number) => {
      updateSession((curr) => {
        const next = curr.index + delta;
        if (next < 0 || next >= curr.order.length) return curr;
        return { ...curr, index: next };
      });
    },
    [updateSession]
  );

  const handleJump = useCallback(
    (idx: number) => {
      updateSession((curr) => ({ ...curr, index: idx }));
    },
    [updateSession]
  );

  const handleResetSession = useCallback(() => {
    setConfirmReset(false);
    setSessions((prev) => ({
      ...prev,
      [scopeKey]: createSession(scopeQuestions),
    }));
  }, [scopeQuestions, scopeKey, setSessions]);

  const handleRetryWrong = useCallback(() => {
    const wrongList = activeSession.order
      .filter((id) => {
        const q = questionsById[id];
        return q && Number.isInteger(activeSession.answers[id]) && activeSession.answers[id] !== q.correctIndex;
      })
      .map((id) => questionsById[id]);

    if (wrongList.length === 0) return;
    setSessions((prev) => ({
      ...prev,
      [scopeKey]: createSession(wrongList),
    }));
  }, [activeSession, questionsById, scopeKey, setSessions]);

  // Keyboard shortcuts: 1-4 pick option, Left/Right navigate
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (confirmReset) {
        if (e.key === 'Escape') setConfirmReset(false);
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag && ['INPUT', 'TEXTAREA', 'SELECT'].includes(tag)) return;

      if (['1', '2', '3', '4'].includes(e.key)) {
        const chosenOriginal = currentOptionsOrder[Number(e.key) - 1];
        if (typeof chosenOriginal === 'number') {
          e.preventDefault();
          handleChoose(chosenOriginal);
        }
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleGo(1);
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handleGo(-1);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [confirmReset, currentOptionsOrder, handleChoose, handleGo]);

  if (!currentQ) {
    return (
      <div className="stage-card" style={{ textAlign: 'center' }}>
        <p>Chưa có câu hỏi LMS cho mục này.</p>
      </div>
    );
  }

  const percent = Math.round((correctCount / Math.max(activeSession.order.length, 1)) * 100);
  const correctDisplayIndex = currentOptionsOrder.indexOf(currentQ.correctIndex);
  const correctLetter = LETTERS[correctDisplayIndex] ?? 'A';

  return (
    <div className="lms-wrap">
      {/* Header Banner */}
      <div className="lms-banner">
        <div>
          <div className="lms-banner-eyebrow">
            NGÂN HÀNG CÂU HỎI LMS PTIT · {lmsData.meta.courseCode} · {lmsData.meta.semester}
          </div>
          <h2 className="lms-banner-title">Ôn tập chuẩn đáp án LMS ({lmsData.meta.totalQuestions} câu)</h2>
          <p className="lms-banner-sub">
            Đủ {lmsData.meta.totalChapters} chương · {lmsData.meta.totalParts} mục ôn tập · Chọn xong hiện đáp án LMS ngay
          </p>
        </div>
        <span className="pill pill-mint">✅ Đối chiếu LMS</span>
      </div>

      {/* Sub-part selector when filtering by a specific chapter */}
      {chapterParts.length > 0 && (
        <div className="lms-part-bar" role="tablist" aria-label="Chọn mục ôn tập LMS">
          <button
            type="button"
            className={`btn btn-sm ${selectedPartId === 'all' ? 'btn-pink' : 'btn-ghost'}`}
            onClick={() => setSelectedPartId('all')}
          >
            📚 Cả chương ({chapterParts.reduce((sum, p) => sum + p.questionCount, 0)} câu)
          </button>
          {chapterParts.map((p) => (
            <button
              key={p.id}
              type="button"
              className={`btn btn-sm ${selectedPartId === p.id ? 'btn-sky' : 'btn-ghost'}`}
              onClick={() => setSelectedPartId(p.id)}
            >
              {p.label} ({p.questionCount})
            </button>
          ))}
        </div>
      )}

      {/* Compact Stats & Reset Toolbar */}
      <div className="lms-toolbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <span className="pill pill-mint">✅ Đúng: {correctCount}</span>
          <span className="pill pill-coral">❌ Sai: {wrongCount}</span>
          <span className="pill pill-sky">
            Tiến độ: {answeredCount}/{activeSession.order.length}
          </span>
        </div>

        <button
          type="button"
          className="btn btn-soft btn-sm"
          onClick={() => setConfirmReset(true)}
        >
          <Shuffle size={14} />
          Lượt mới · Đảo đáp án
        </button>
      </div>

      {/* Completion Summary Banner */}
      {isCompleted && (
        <section className="lms-result-card" aria-live="polite">
          <div>
            <div className="lms-result-eyebrow">HOÀN THÀNH · {scopeLabel}</div>
            <h3 className="lms-result-score">
              {correctCount} / {activeSession.order.length} câu đúng ({percent}%)
            </h3>
            <p className="lms-result-desc">
              {wrongCount === 0
                ? 'Xuất sắc! Bạn đã trả lời đúng toàn bộ câu hỏi trong mục này!'
                : `Còn ${wrongCount} câu sai — bấm “Luyện lại câu sai” để đóng đinh ngay nhé!`}
            </p>
          </div>
          <div className="lms-result-actions">
            {wrongCount > 0 && (
              <button type="button" className="btn btn-pink" onClick={handleRetryWrong}>
                <RotateCcw size={15} />
                Luyện lại {wrongCount} câu sai
              </button>
            )}
            <button type="button" className="btn btn-mint" onClick={handleResetSession}>
              <Sparkles size={15} />
              Làm lượt mới
            </button>
          </div>
        </section>
      )}

      {/* Main Content Grid: Question Card + Navigator Map */}
      <div className="lms-grid">
        <section className="stage-card lms-question-card" aria-label="Câu hỏi LMS">
          <div className="lms-q-meta">
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
              <span className="pill pill-pink">
                Câu {safeIndex + 1} / {activeSession.order.length}
              </span>
              <span className="pill pill-lavender">
                Chương {lmsData.chapters[currentQ.chapter - 1]?.roman} · Mục ôn tập {currentQ.part}
              </span>
            </div>

            <span style={{ fontSize: '0.76rem', color: 'var(--ink-muted)', fontWeight: 700 }}>
              Phím 1–4 chọn • ← → chuyển câu
            </span>
          </div>

          <div className="progress-track" style={{ marginTop: 10 }}>
            <div
              className="progress-fill"
              style={{
                width: `${Math.round((answeredCount / Math.max(activeSession.order.length, 1)) * 100)}%`,
              }}
            />
          </div>

          <h3 className="quiz-question">
            <span style={{ color: 'var(--ink-muted)', marginRight: 6 }}>{safeIndex + 1}.</span>
            {currentQ.question}
          </h3>

          <div className="quiz-options" role="radiogroup" aria-label="Lựa chọn đáp án">
            {currentOptionsOrder.map((originalIdx, displayIdx) => {
              const isChosen = currentAnswer === originalIdx;
              const isRightOpt = isRevealed && originalIdx === currentQ.correctIndex;
              const isWrongOpt = isRevealed && isChosen && !isRightOpt;

              let cls = 'quiz-opt';
              if (isRightOpt) cls += ' is-correct';
              else if (isWrongOpt) cls += ' is-wrong';

              return (
                <button
                  key={originalIdx}
                  type="button"
                  role="radio"
                  aria-checked={isChosen}
                  className={cls}
                  disabled={isRevealed}
                  onClick={() => handleChoose(originalIdx)}
                >
                  <span className="quiz-opt-letter">{LETTERS[displayIdx]}</span>
                  <span style={{ flex: 1 }}>{currentQ.options[originalIdx]}</span>
                  {isRightOpt && <span className="lms-opt-tag is-ok">Đáp án đúng</span>}
                  {isWrongOpt && <span className="lms-opt-tag is-bad">Bạn chọn</span>}
                </button>
              );
            })}
          </div>

          {/* Instant LMS Answer Feedback */}
          {isRevealed && (
            <div
              className={`lms-feedback ${isCorrect(currentId) ? 'is-ok' : 'is-bad'}`}
              role="status"
            >
              <div>
                <strong>
                  {isCorrect(currentId) ? '✅ Chính xác! ' : '❌ Chưa chính xác. '}
                </strong>
                Đáp án theo LMS: <strong>{correctLetter}</strong>. {currentQ.options[currentQ.correctIndex]}
              </div>
              {currentQ.note && <div className="lms-note">⚠️ {currentQ.note}</div>}
            </div>
          )}

          {/* Question Footer Navigation */}
          <div className="lms-q-bottom">
            <button
              type="button"
              className="btn btn-soft btn-sm"
              disabled={safeIndex === 0}
              onClick={() => handleGo(-1)}
            >
              <ArrowLeft size={15} />
              Câu trước
            </button>

            <a
              href={currentQ.url}
              target="_blank"
              rel="noreferrer"
              className="lms-source-link"
              title="Mở trang LMS PTIT gốc của câu này"
            >
              Nguồn LMS · câu {currentQ.sourceNumber}
              <ExternalLink size={12} />
            </a>

            <button
              type="button"
              className={`btn btn-sm ${safeIndex < activeSession.order.length - 1 ? 'btn-pink' : 'btn-ghost'}`}
              disabled={safeIndex >= activeSession.order.length - 1}
              onClick={() => handleGo(1)}
            >
              Câu sau
              <ArrowRight size={15} />
            </button>
          </div>
        </section>

        {/* Right Side: Question Map (only Correct / Wrong) */}
        <aside className="stage-card lms-map-card" aria-label="Bảng câu hỏi">
          <div className="lms-map-head">
            <h4>Bảng câu hỏi</h4>
            <span className="lms-map-counter">
              {correctCount} đúng · {wrongCount} sai / {activeSession.order.length} câu
            </span>
          </div>

          <div className="lms-num-grid">
            {activeSession.order.map((id, i) => {
              const answered = isAnswered(id);
              const ok = isCorrect(id);

              let cls = 'lms-num';
              if (i === safeIndex) cls += ' is-current';
              if (answered) cls += ok ? ' is-correct' : ' is-wrong';

              return (
                <button
                  key={id}
                  type="button"
                  className={cls}
                  onClick={() => handleJump(i)}
                  aria-current={i === safeIndex ? 'step' : undefined}
                  aria-label={`Câu ${i + 1}`}
                >
                  {i + 1}
                </button>
              );
            })}
          </div>

          <div className="lms-legend">
            <span>
              <i className="lms-dot is-ok" /> Đúng
            </span>
            <span>
              <i className="lms-dot is-bad" /> Sai
            </span>
          </div>

          {wrongCount > 0 && (
            <button
              type="button"
              className="btn btn-pink btn-sm lms-submit-btn"
              onClick={handleRetryWrong}
            >
              <RotateCcw size={14} />
              Luyện lại {wrongCount} câu sai
            </button>
          )}
        </aside>
      </div>

      {/* Reset Confirmation Modal */}
      {confirmReset && (
        <div className="modal-backdrop" onClick={() => setConfirmReset(false)}>
          <div className="lms-confirm-modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true">
            <h3>Tạo lượt mới & đảo đáp án?</h3>
            <p>
              Toàn bộ kết quả đúng/sai của lượt hiện tại trong mục này sẽ được làm mới và các đáp án sẽ được đảo vị trí.
            </p>
            <div className="lms-confirm-actions">
              <button type="button" className="btn btn-soft btn-sm" onClick={() => setConfirmReset(false)}>
                Quay lại
              </button>
              <button type="button" className="btn btn-pink btn-sm" onClick={handleResetSession}>
                Tạo lượt mới
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
