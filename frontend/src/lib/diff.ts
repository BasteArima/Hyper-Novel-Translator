// Word-level diff via a longest-common-subsequence table. Small inputs (a paragraph),
// so the O(n*m) DP is fine. Used to highlight what changed between two translations.

export type DiffPart = { type: 'eq' | 'del' | 'ins'; text: string }

function tokenize(text: string): string[] {
  // Keep whitespace as part of tokens so re-joining preserves spacing.
  return text.match(/\S+\s*|\s+/g) ?? []
}

export function diffWords(oldText: string, newText: string): DiffPart[] {
  const a = tokenize(oldText)
  const b = tokenize(newText)
  const n = a.length
  const m = b.length

  // LCS lengths table.
  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0))
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
    }
  }

  const parts: DiffPart[] = []
  const push = (type: DiffPart['type'], text: string) => {
    const last = parts[parts.length - 1]
    if (last && last.type === type) last.text += text
    else parts.push({ type, text })
  }

  let i = 0
  let j = 0
  while (i < n && j < m) {
    if (a[i] === b[j]) {
      push('eq', a[i])
      i++
      j++
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      push('del', a[i])
      i++
    } else {
      push('ins', b[j])
      j++
    }
  }
  while (i < n) push('del', a[i++])
  while (j < m) push('ins', b[j++])
  return parts
}
