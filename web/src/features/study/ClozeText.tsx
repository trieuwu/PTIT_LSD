import { Fragment, useState } from 'react';
import type { HighlightSpan } from '../../types/flashcard';
import { createWordHint } from '../../utils/textUtils';

interface ClozeTextProps {
  text: string;
  highlights: HighlightSpan[];
  mode: 'hidden' | 'revealed';
  showHints?: boolean;
}

export function ClozeText({ text, highlights, mode, showHints = false }: ClozeTextProps) {
  const [locallyRevealed, setLocallyRevealed] = useState<Record<number, boolean>>({});

  if (!highlights.length) {
    return <p className="card-main-text">{text}</p>;
  }

  const sorted = [...highlights].sort((a, b) => a.start - b.start);
  const parts: React.ReactNode[] = [];
  let cursor = 0;

  sorted.forEach((span, idx) => {
    if (span.start > cursor) {
      parts.push(<Fragment key={`t-${idx}`}>{text.slice(cursor, span.start)}</Fragment>);
    }

    const segment = text.slice(span.start, span.end);

    if (span.kind === 'red') {
      parts.push(
        <mark key={`r-${idx}`} className="hl-red">
          {segment}
        </mark>
      );
    } else if (mode === 'revealed') {
      parts.push(
        <mark key={`y-${idx}`} className="hl-yellow">
          {segment}
        </mark>
      );
    } else {
      const isOpen = !!locallyRevealed[idx];
      const wordCount = segment.trim().split(/\s+/).length;
      const hintLabel = showHints ? createWordHint(segment) : `✨ ${wordCount} từ ✨`;

      parts.push(
        <span
          key={`c-${idx}`}
          role="button"
          tabIndex={0}
          className={isOpen ? 'cloze-revealed' : 'cloze-blank'}
          title={isOpen ? 'Bấm để ẩn lại' : 'Bấm để hé lộ cụm bôi vàng này'}
          onClick={(e) => {
            e.stopPropagation();
            setLocallyRevealed((prev) => ({ ...prev, [idx]: !prev[idx] }));
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.stopPropagation();
              setLocallyRevealed((prev) => ({ ...prev, [idx]: !prev[idx] }));
            }
          }}
        >
          {isOpen ? segment : hintLabel}
        </span>
      );
    }

    cursor = span.end;
  });

  if (cursor < text.length) {
    parts.push(<Fragment key="tail">{text.slice(cursor)}</Fragment>);
  }

  return <p className="card-main-text">{parts}</p>;
}
