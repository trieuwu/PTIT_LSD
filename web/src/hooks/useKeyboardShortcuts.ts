import { useEffect } from 'react';

interface ShortcutHandlers {
  onFlip: () => void;
  onPrev: () => void;
  onNext: () => void;
  onRateAgain: () => void;
  onRateHard: () => void;
  onRateMastered: () => void;
}

export function useKeyboardShortcuts(handlers: ShortcutHandlers) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return;
      }

      if (e.code === 'Space') {
        e.preventDefault();
        handlers.onFlip();
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        handlers.onNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handlers.onPrev();
      } else if (e.key === '1') {
        handlers.onRateAgain();
      } else if (e.key === '2') {
        handlers.onRateHard();
      } else if (e.key === '3') {
        handlers.onRateMastered();
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handlers]);
}
