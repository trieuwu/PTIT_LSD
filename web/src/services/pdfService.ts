import * as pdfjsLib from 'pdfjs-dist';
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import type { PDFDocumentProxy } from 'pdfjs-dist';
import type { PdfPageText, PdfSearchMatch } from '../types/flashcard';
import { extractSignificantTokens, normalizeVietnamese } from '../utils/textUtils';

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

export interface LoadedPdfDocument {
  fileName: string;
  numPages: number;
  pdfDoc: PDFDocumentProxy;
  pages: PdfPageText[];
}

export async function loadAndIndexPdf(
  file: File,
  onProgress?: (current: number, total: number) => void
): Promise<LoadedPdfDocument> {
  const buffer = await file.arrayBuffer();
  const loadingTask = pdfjsLib.getDocument({ data: buffer });
  const pdfDoc = await loadingTask.promise;
  const numPages = pdfDoc.numPages;
  const pages: PdfPageText[] = [];

  for (let pageNum = 1; pageNum <= numPages; pageNum++) {
    const page = await pdfDoc.getPage(pageNum);
    const textContent = await page.getTextContent();
    const rawText = textContent.items
      .map((item) => ('str' in item ? item.str : ''))
      .join(' ')
      .replace(/\s+/g, ' ')
      .trim();

    pages.push({
      pageNumber: pageNum,
      rawText,
      normalizedText: normalizeVietnamese(rawText),
    });

    if (onProgress && (pageNum % 5 === 0 || pageNum === numPages)) {
      onProgress(pageNum, numPages);
    }
  }

  return {
    fileName: file.name,
    numPages,
    pdfDoc,
    pages,
  };
}

function buildSnippetAroundPosition(rawText: string, approxRatio: number, radius = 125): string {
  if (!rawText) return '';
  const center = Math.min(Math.max(Math.floor(rawText.length * approxRatio), 0), rawText.length);
  const start = Math.max(0, center - radius);
  const end = Math.min(rawText.length, center + radius);
  const prefix = start > 0 ? '…' : '';
  const suffix = end < rawText.length ? '…' : '';
  return `${prefix}${rawText.slice(start, end).trim()}${suffix}`;
}

export function searchPdfPages(
  pages: PdfPageText[],
  query: string,
  maxResults = 15
): PdfSearchMatch[] {
  const normalizedQuery = normalizeVietnamese(query);
  if (!normalizedQuery || normalizedQuery.length < 2) {
    return [];
  }

  const tokens = extractSignificantTokens(query);
  const effectiveTokens = tokens.length > 0 ? tokens : normalizedQuery.split(/\s+/).filter(Boolean);
  if (effectiveTokens.length === 0) return [];

  // Build bigrams for stronger contextual precision
  const bigrams: string[] = [];
  for (let i = 0; i < effectiveTokens.length - 1; i++) {
    bigrams.push(`${effectiveTokens[i]} ${effectiveTokens[i + 1]}`);
  }

  const matches: PdfSearchMatch[] = [];

  for (const page of pages) {
    if (!page.normalizedText) continue;

    let score = 0;
    let firstHitPos = -1;
    const matchedTerms: string[] = [];

    // 1. Exact phrase match
    const exactIdx = page.normalizedText.indexOf(normalizedQuery);
    if (exactIdx !== -1) {
      score += 120;
      firstHitPos = exactIdx;
      matchedTerms.push(query.trim());
    }

    // 2. Bigram matches
    for (const bg of bigrams) {
      const idx = page.normalizedText.indexOf(bg);
      if (idx !== -1) {
        score += 22;
        if (firstHitPos === -1) firstHitPos = idx;
      }
    }

    // 3. Individual token coverage
    let tokenHits = 0;
    for (const tok of effectiveTokens) {
      const idx = page.normalizedText.indexOf(tok);
      if (idx !== -1) {
        tokenHits++;
        // Boost numbers/years/dates (e.g. 1930, 1945, 1954)
        score += /\d{4}/.test(tok) ? 18 : 9;
        if (firstHitPos === -1) firstHitPos = idx;
        matchedTerms.push(tok);
      }
    }

    // Require decent coverage if no exact match
    const minRequired = effectiveTokens.length >= 4 ? Math.ceil(effectiveTokens.length * 0.45) : 1;
    if (exactIdx === -1 && tokenHits < minRequired) {
      continue;
    }

    // Bonus for high coverage ratio
    score += Math.round((tokenHits / effectiveTokens.length) * 35);

    const ratio = firstHitPos >= 0 ? firstHitPos / Math.max(page.normalizedText.length, 1) : 0;
    const snippet = buildSnippetAroundPosition(page.rawText, ratio);

    matches.push({
      pageNumber: page.pageNumber,
      score,
      snippet,
      matchedTerms: Array.from(new Set(matchedTerms)).slice(0, 6),
    });
  }

  matches.sort((a, b) => b.score - a.score || a.pageNumber - b.pageNumber);
  return matches.slice(0, maxResults);
}
