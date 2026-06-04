import { TestItem } from "./types";

/**
 * Calculates a Sorensen-Dice similarity coefficient (0 to 1) between two strings.
 */
function getDiceCoefficient(str1: string, str2: string): number {
  const s1 = str1.trim().replace(/\s+/g, '').toLowerCase();
  const s2 = str2.trim().replace(/\s+/g, '').toLowerCase();
  
  if (s1 === s2) return 1.0;
  if (s1.length < 2 || s2.length < 2) {
    // Falls back to direct character overlap if too tiny
    let matches = 0;
    for (const char of s1) {
      if (s2.includes(char)) matches++;
    }
    return s1.length > 0 ? matches / Math.max(s1.length, s2.length) : 0;
  }

  const getBigrams = (str: string) => {
    const bigrams = new Set<string>();
    for (let i = 0; i < str.length - 1; i++) {
      bigrams.add(str.substring(i, i + 2));
    }
    return bigrams;
  };

  const bigrams1 = getBigrams(s1);
  const bigrams2 = getBigrams(s2);

  let intersection = 0;
  bigrams1.forEach((val) => {
    if (bigrams2.has(val)) {
      intersection++;
    }
  });

  return (2 * intersection) / (bigrams1.size + bigrams2.size);
}

/**
 * Calculates a word-overlap (Token ratio) similarity between two sentences.
 * Good for catching out-of-order words.
 */
function getTokenIntersectionRatio(str1: string, str2: string): number {
  const words1 = str1.toLowerCase().replace(/[.,\/#!$%\^&\*;:{}=\-_`~()?]/g, "").split(/\s+/).filter(Boolean);
  const words2 = str2.toLowerCase().replace(/[.,\/#!$%\^&\*;:{}=\-_`~()?]/g, "").split(/\s+/).filter(Boolean);
  
  if (words1.length === 0 || words2.length === 0) return 0;

  let common = 0;
  const set2 = new Set(words2);
  words1.forEach((w) => {
    if (set2.has(w)) common++;
  });

  // Sorensen index on word level
  return (2 * common) / (words1.length + words2.length);
}

/**
 * Searches the test items mimicking the Python search priority:
 * 1. Exact Keyword Match: Returns Score 1.0 (100)
 * 2. Substring Match with Question text: Returns Score 0.95 (95)
 * 3. Fuzzy match: Max of Bigram similarity & Word overlap similarity
 */
export function simulateSearch(
  query: string,
  tests: TestItem[],
  thresholdPercent: number = 60
): { match: TestItem | null; score: number } {
  const qClean = query.trim().toLowerCase();
  if (!qClean) {
    return { match: null, score: 0 };
  }

  let bestMatch: TestItem | null = null;
  let bestScore = 0;

  for (const item of tests) {
    let score = 0;
    const itemKeywords = (item.keywords || []).map(k => k.trim().toLowerCase());
    const itemQuestion = item.question.trim().toLowerCase();

    // Priority 1: Exact keyword match
    if (itemKeywords.includes(qClean)) {
      score = 100;
    }
    // Priority 2: Substring matches
    else if (itemQuestion.includes(qClean) || qClean.includes(itemQuestion)) {
      score = 95;
    }
    // Priority 3: Fuzzy overlap matching
    else {
      // Calculate similarity against question text
      const fuzzyQDice = getDiceCoefficient(qClean, itemQuestion) * 100;
      const fuzzyQWords = getTokenIntersectionRatio(qClean, itemQuestion) * 100;
      const qFuzzy = Math.max(fuzzyQDice, fuzzyQWords);

      // Calculate similarity against keywords
      let maxKwFuzzy = 0;
      for (const kw of itemKeywords) {
        const fuzzyKwDice = getDiceCoefficient(qClean, kw) * 100;
        const fuzzyKwWords = getTokenIntersectionRatio(qClean, kw) * 100;
        maxKwFuzzy = Math.max(maxKwFuzzy, fuzzyKwDice, fuzzyKwWords);
      }

      score = Math.max(qFuzzy, maxKwFuzzy);
    }

    if (score > bestScore) {
      bestScore = score;
      bestMatch = item;
    }
  }

  if (bestScore >= thresholdPercent) {
    return { match: bestMatch, score: Math.round(bestScore) };
  }

  return { match: null, score: Math.round(bestScore) };
}
