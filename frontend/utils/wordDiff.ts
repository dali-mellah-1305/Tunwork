/**
 * Diff mot à mot entre deux textes, pour l'affichage avant/après des
 * propositions (`DiffCard`).
 *
 * Découpage au mot et non au caractère : une reformulation change des mots
 * entiers, et un diff caractère produit un résultat illisible ("particip{ation
 * → é}"). Les espaces sont conservés comme jetons afin de pouvoir reconstruire
 * le texte exact.
 */

export type DiffOp = "equal" | "insert" | "delete";

export interface DiffToken {
  op: DiffOp;
  text: string;
}

/**
 * Au-delà de cette taille, la table LCS (O(n×m)) coûte trop cher pour un
 * rendu synchrone. On bascule alors sur un remplacement de bloc, qui reste
 * juste — simplement moins fin.
 */
const MAX_TOKENS = 1200;

function tokenize(text: string): string[] {
  // Les séparateurs sont capturés pour être restitués tels quels.
  return text.split(/(\s+)/).filter((token) => token.length > 0);
}

function isBlank(token: string): boolean {
  return /^\s+$/.test(token);
}

/** Table des plus longues sous-séquences communes (Longest Common Subsequence). */
function lcsLengths(a: string[], b: string[]): Uint32Array[] {
  const table: Uint32Array[] = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  return table;
}

function merge(tokens: DiffToken[]): DiffToken[] {
  const merged: DiffToken[] = [];
  for (const token of tokens) {
    const last = merged[merged.length - 1];
    if (last && last.op === token.op) {
      last.text += token.text;
    } else {
      merged.push({ ...token });
    }
  }
  return merged.filter((token) => token.text.length > 0);
}

export function wordDiff(before: string, after: string): DiffToken[] {
  if (before === after) {
    return before ? [{ op: "equal", text: before }] : [];
  }
  if (!before) return after ? [{ op: "insert", text: after }] : [];
  if (!after) return [{ op: "delete", text: before }];

  const a = tokenize(before);
  const b = tokenize(after);

  if (a.length > MAX_TOKENS || b.length > MAX_TOKENS) {
    return [
      { op: "delete", text: before },
      { op: "insert", text: after },
    ];
  }

  const table = lcsLengths(a, b);
  const tokens: DiffToken[] = [];
  let i = 0;
  let j = 0;

  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      tokens.push({ op: "equal", text: a[i] });
      i += 1;
      j += 1;
    } else if (table[i + 1][j] >= table[i][j + 1]) {
      tokens.push({ op: "delete", text: a[i] });
      i += 1;
    } else {
      tokens.push({ op: "insert", text: b[j] });
      j += 1;
    }
  }
  while (i < a.length) {
    tokens.push({ op: "delete", text: a[i] });
    i += 1;
  }
  while (j < b.length) {
    tokens.push({ op: "insert", text: b[j] });
    j += 1;
  }

  // Un espace isolé marqué ajouté/supprimé pique visuellement sans rien
  // apprendre : on le neutralise quand ses deux voisins sont inchangés.
  for (let k = 1; k < tokens.length - 1; k += 1) {
    if (tokens[k].op !== "equal" && isBlank(tokens[k].text)) {
      if (tokens[k - 1].op === "equal" && tokens[k + 1].op === "equal") {
        tokens[k].op = "equal";
      }
    }
  }

  return merge(tokens);
}

/** Aplatit une valeur de proposition (texte, liste de puces, objet) en texte comparable. */
export function valueToText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map((item) => `• ${valueToText(item)}`).join("\n");
  if (typeof value === "object") {
    return Object.entries(value as Record<string, unknown>)
      .filter(([, item]) => item !== null && item !== undefined && item !== "")
      .map(([key, item]) => `${key} : ${valueToText(item)}`)
      .join("\n");
  }
  return String(value);
}
