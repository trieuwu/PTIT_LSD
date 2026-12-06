/**
 * Vietnamese text normalization & tokenization utilities
 * used for diacritic-insensitive card search and textbook PDF fact-checking.
 */

const VIETNAMESE_STOPWORDS = new Set([
  'cua', 'va', 'la', 'cac', 'cho', 'trong', 'den', 'voi', 'mot', 'nhung',
  'duoc', 'tu', 've', 'tai', 'nam', 'ngay', 'thang', 'nhu', 'nay', 'khi',
  'da', 'se', 'dang', 'co', 'khong', 'bi', 'do', 'theo', 'tren', 'duoi',
  'giua', 'sau', 'truoc', 'hay', 'hoac', 'nhung', 'ma', 'thi', 'de', 'lam',
  'noi', 'dung', 'van', 'de', 'phai', 'can', 'ra', 'vao', 'len', 'xuong',
]);

export function normalizeVietnamese(input: string): string {
  return input
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s/-]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function extractSignificantTokens(input: string): string[] {
  const norm = normalizeVietnamese(input);
  if (!norm) return [];
  const rawTokens = norm.split(/\s+/);
  const filtered = rawTokens.filter(
    (t) => t.length >= 2 && !VIETNAMESE_STOPWORDS.has(t)
  );
  // Deduplicate while keeping order
  return Array.from(new Set(filtered));
}

export function createWordHint(phrase: string): string {
  return phrase
    .split(/\s+/)
    .map((word) => {
      if (word.length <= 2) return word;
      return `${word[0]}${'•'.repeat(Math.min(word.length - 1, 4))}`;
    })
    .join(' ');
}

export function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export function buildCardAutoQuery(
  highlights: { text: string; kind: string }[],
  searchKeywords: string[],
  sourceText: string
): string {
  // Prefer crisp dates/congresses or short yellow highlights
  if (searchKeywords.length > 0) {
    return searchKeywords[0];
  }
  const firstYellow = highlights.find((h) => h.kind === 'yellow');
  if (firstYellow) {
    return firstYellow.text.split(/\s+/).slice(0, 6).join(' ');
  }
  return sourceText
    .replace(/^\d+\.\s*/, '')
    .split(/\s+/)
    .slice(0, 6)
    .join(' ');
}
