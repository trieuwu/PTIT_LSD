import { useCallback, useMemo } from 'react';
import { useLocalStorage } from './useLocalStorage';
import type {
  CardProgress,
  FactCheckStatus,
  MasteryStatus,
  ProgressMap,
} from '../types/flashcard';

const STORAGE_KEY = 'ptit_lsd_flashcards_progress_v1';

const DEFAULT_CARD_PROGRESS: CardProgress = {
  mastery: 'new',
  factStatus: 'unchecked',
  note: '',
  reviewCount: 0,
  updatedAt: '',
};

export function useStudyProgress(totalCards: number) {
  const [progressMap, setProgressMap] = useLocalStorage<ProgressMap>(STORAGE_KEY, {});

  const getProgress = useCallback(
    (cardId: string): CardProgress => progressMap[cardId] ?? DEFAULT_CARD_PROGRESS,
    [progressMap]
  );

  const setMastery = useCallback(
    (cardId: string, mastery: MasteryStatus) => {
      setProgressMap((prev) => {
        const cur = prev[cardId] ?? DEFAULT_CARD_PROGRESS;
        return {
          ...prev,
          [cardId]: {
            ...cur,
            mastery,
            reviewCount: cur.reviewCount + 1,
            updatedAt: new Date().toISOString(),
          },
        };
      });
    },
    [setProgressMap]
  );

  const setFactStatus = useCallback(
    (cardId: string, factStatus: FactCheckStatus, pdfPageRef?: number) => {
      setProgressMap((prev) => {
        const cur = prev[cardId] ?? DEFAULT_CARD_PROGRESS;
        return {
          ...prev,
          [cardId]: {
            ...cur,
            factStatus,
            pdfPageRef: pdfPageRef ?? cur.pdfPageRef,
            updatedAt: new Date().toISOString(),
          },
        };
      });
    },
    [setProgressMap]
  );

  const setNote = useCallback(
    (cardId: string, note: string) => {
      setProgressMap((prev) => {
        const cur = prev[cardId] ?? DEFAULT_CARD_PROGRESS;
        return {
          ...prev,
          [cardId]: {
            ...cur,
            note,
            updatedAt: new Date().toISOString(),
          },
        };
      });
    },
    [setProgressMap]
  );

  const exportProgressJson = useCallback(() => {
    const blob = new Blob([JSON.stringify(progressMap, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ptit-lsd-progress-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }, [progressMap]);

  const importProgressJson = useCallback(
    async (file: File) => {
      const text = await file.text();
      const parsed = JSON.parse(text) as ProgressMap;
      if (parsed && typeof parsed === 'object') {
        setProgressMap((prev) => ({ ...prev, ...parsed }));
      }
    },
    [setProgressMap]
  );

  const resetProgress = useCallback(() => {
    setProgressMap({});
  }, [setProgressMap]);

  const stats = useMemo(() => {
    const entries = Object.values(progressMap);
    const mastered = entries.filter((e) => e.mastery === 'mastered').length;
    const learning = entries.filter((e) => e.mastery === 'again' || e.mastery === 'hard').length;
    const verified = entries.filter((e) => e.factStatus === 'verified').length;
    const flagged = entries.filter((e) => e.factStatus === 'flagged').length;
    const noted = entries.filter((e) => e.note.trim().length > 0).length;
    const percent = totalCards > 0 ? Math.round((mastered / totalCards) * 100) : 0;
    return { mastered, learning, verified, flagged, noted, percent };
  }, [progressMap, totalCards]);

  return {
    progressMap,
    getProgress,
    setMastery,
    setFactStatus,
    setNote,
    exportProgressJson,
    importProgressJson,
    resetProgress,
    stats,
  };
}
