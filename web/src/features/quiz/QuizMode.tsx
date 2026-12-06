import { ArrowRight, BookOpen, Flame, RotateCcw, Sparkles } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ChapterFilter, QuizQuestion } from '../../types/flashcard';
import { shuffleArray } from '../../utils/textUtils';

interface QuizModeProps {
  quizzes: QuizQuestion[];
  chapterFilter: ChapterFilter;
}

const LETTERS = ['A', 'B', 'C', 'D'];

export function QuizMode({ quizzes, chapterFilter }: QuizModeProps) {
  const pool = useMemo(
    () =>
      chapterFilter === 'all'
        ? quizzes
        : quizzes.filter((q) => q.chapterId === chapterFilter),
    [quizzes, chapterFilter]
  );

  const [roundSize, setRoundSize] = useState<number>(10);
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [idx, setIdx] = useState(0);
  const [selectedOpt, setSelectedOpt] = useState<number | null>(null);
  const [score, setScore] = useState(0);
  const [streak, setStreak] = useState(0);
  const [wrongIds, setWrongIds] = useState<string[]>([]);
  const [finished, setFinished] = useState(false);
  const [showCitation, setShowCitation] = useState(false);

  const startRound = useCallback(
    (customList?: QuizQuestion[], sizeOverride?: number) => {
      const targetSize = sizeOverride ?? roundSize;
      const source = customList ?? shuffleArray(pool).slice(0, targetSize === 0 ? pool.length : targetSize);
      setQuestions(source);
      setIdx(0);
      setSelectedOpt(null);
      setScore(0);
      setStreak(0);
      setWrongIds([]);
      setFinished(false);
      setShowCitation(false);
    },
    [pool, roundSize]
  );

  // Reset round automatically whenever chapter filter or round size changes
  useEffect(() => {
    startRound();
  }, [startRound]);

  const currentQ = questions[idx] ?? null;

  const handleChoose = useCallback(
    (optIdx: number) => {
      if (!currentQ || selectedOpt !== null) return;
      setSelectedOpt(optIdx);
      if (optIdx === currentQ.correctIndex) {
        setScore((s) => s + 1);
        setStreak((st) => st + 1);
      } else {
        setStreak(0);
        setWrongIds((prev) => (prev.includes(currentQ.id) ? prev : [...prev, currentQ.id]));
      }
    },
    [currentQ, selectedOpt]
  );

  const handleNext = useCallback(() => {
    if (idx + 1 >= questions.length) {
      setFinished(true);
    } else {
      setIdx((i) => i + 1);
      setSelectedOpt(null);
      setShowCitation(false);
    }
  }, [idx, questions.length]);

  // Keyboard shortcuts: 1-4 to pick answer, Enter/Space for next
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (finished || !currentQ) return;
      if (selectedOpt === null && ['1', '2', '3', '4'].includes(e.key)) {
        handleChoose(Number(e.key) - 1);
      } else if (selectedOpt !== null && (e.key === 'Enter' || e.code === 'Space')) {
        e.preventDefault();
        handleNext();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [finished, currentQ, selectedOpt, handleChoose, handleNext]);

  const wrongQuestions = useMemo(
    () => questions.filter((q) => wrongIds.includes(q.id)),
    [questions, wrongIds]
  );

  if (pool.length === 0) {
    return (
      <div className="stage-card" style={{ textAlign: 'center' }}>
        <p>Chưa có câu hỏi cho mục này.</p>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Slim Round Selector */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {[
            { val: 10, label: '⚡ 10 câu nhanh' },
            { val: 20, label: '🎯 20 câu' },
            { val: 0, label: `📚 Toàn bộ (${pool.length})` },
          ].map((opt) => (
            <button
              key={opt.val}
              type="button"
              className={`btn btn-sm ${roundSize === opt.val ? 'btn-sky' : 'btn-ghost'}`}
              onClick={() => {
                setRoundSize(opt.val);
              }}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {streak >= 2 && (
            <span className="pill pill-yellow">
              <Flame size={13} /> {streak} chuỗi đúng!
            </span>
          )}
          <span className="pill pill-mint">Đúng {score}/{questions.length}</span>
        </div>
      </div>

      {/* Finished Summary Screen */}
      {finished ? (
        <div className="stage-card" style={{ textAlign: 'center', padding: '36px 24px' }}>
          <div style={{ fontSize: '3.2rem', marginBottom: 8 }}>
            {score === questions.length ? '🏆✨' : score / Math.max(questions.length, 1) >= 0.7 ? '🎉🌟' : '💪🔥'}
          </div>
          <h2 style={{ fontFamily: 'var(--font-display)', fontWeight: 900, fontSize: '1.5rem', margin: '0 0 6px' }}>
            Hoàn thành vòng phản xạ: {score} / {questions.length} câu đúng!
          </h2>
          <p style={{ color: 'var(--ink-secondary)', margin: '0 0 22px', fontSize: '0.94rem' }}>
            {wrongQuestions.length === 0
              ? 'Quá đỉnh! Bạn phản xạ đúng 100% không trượt phát nào!'
              : `Còn ${wrongQuestions.length} câu hơi nhầm — bấm ôn lại ngay để đóng đinh vào trí nhớ nhé!`}
          </p>

          <div style={{ display: 'flex', justifyContent: 'center', gap: 12, flexWrap: 'wrap' }}>
            {wrongQuestions.length > 0 && (
              <button
                type="button"
                className="btn btn-pink btn-lg"
                onClick={() => startRound(shuffleArray(wrongQuestions))}
              >
                <RotateCcw size={17} />
                Ôn lại ngay {wrongQuestions.length} câu sai!
              </button>
            )}
            <button type="button" className="btn btn-mint btn-lg" onClick={() => startRound()}>
              <Sparkles size={17} />
              Làm vòng mới
            </button>
          </div>
        </div>
      ) : (
        currentQ && (
          <div className="stage-card">
            {/* Progress */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <span className="pill pill-pink">
                  Câu {idx + 1} / {questions.length}
                </span>
                <span className="pill pill-lavender">{currentQ.category}</span>
              </div>
              <span style={{ fontSize: '0.76rem', color: 'var(--ink-muted)', fontWeight: 700 }}>
                Phím 1–4 chọn • Space qua câu
              </span>
            </div>

            <div className="progress-track">
              <div
                className="progress-fill"
                style={{ width: `${Math.round(((idx + (selectedOpt !== null ? 1 : 0)) / Math.max(questions.length, 1)) * 100)}%` }}
              />
            </div>

            {/* Question */}
            <h2 className="quiz-question">{currentQ.question}</h2>

            {/* 4 Options */}
            <div className="quiz-options">
              {currentQ.options.map((opt, i) => {
                let cls = 'quiz-opt';
                if (selectedOpt !== null) {
                  if (i === currentQ.correctIndex) cls += ' is-correct';
                  else if (i === selectedOpt) cls += ' is-wrong';
                }
                return (
                  <button
                    key={i}
                    type="button"
                    className={cls}
                    disabled={selectedOpt !== null}
                    onClick={() => handleChoose(i)}
                  >
                    <span className="quiz-opt-letter">{LETTERS[i]}</span>
                    <span>{opt}</span>
                  </button>
                );
              })}
            </div>

            {/* Instant Explanation + Next */}
            {selectedOpt !== null && (
              <>
                <div className="quiz-explain">
                  <strong>
                    {selectedOpt === currentQ.correctIndex ? '✅ Chuẩn rồi! ' : '💡 Giải thích chi tiết: '}
                  </strong>
                  {currentQ.explanation}

                  {currentQ.citations && currentQ.citations.length > 0 && (
                    <div style={{ marginTop: 12 }}>
                      <button
                        type="button"
                        className="citation-toggle"
                        onClick={() => setShowCitation((v) => !v)}
                      >
                        <BookOpen size={13} />
                        {showCitation
                          ? `Ẩn trích dẫn nguyên văn (Giáo trình ${Array.from(new Set(currentQ.citations.map((c) => `tr.${c.page}`))).join(', ')})`
                          : `Xem trích dẫn nguyên văn (Giáo trình ${Array.from(new Set(currentQ.citations.map((c) => `tr.${c.page}`))).join(', ')})`}
                      </button>

                      {showCitation && (
                        <div className="citation-stack">
                          {currentQ.citations.map((cit, cIdx) => (
                            <blockquote key={cIdx} className="citation-quote">
                              {cit.label && <div className="citation-label">{cit.label}</div>}
                              “{cit.quote}”
                              <cite>— Giáo trình Lịch sử Đảng Cộng sản Việt Nam, tr.{cit.page}</cite>
                            </blockquote>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {currentQ.sourceNote && (
                    <div className="citation-source-note">
                      📌 {currentQ.sourceNote}
                    </div>
                  )}
                </div>

                <div style={{ marginTop: 16, display: 'flex', justifyContent: 'flex-end' }}>
                  <button type="button" className="btn btn-pink btn-lg" onClick={handleNext}>
                    {idx + 1 >= questions.length ? 'Xem kết quả' : 'Câu tiếp theo'}
                    <ArrowRight size={17} />
                  </button>
                </div>
              </>
            )}
          </div>
        )
      )}
    </div>
  );
}
