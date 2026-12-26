// What is shown of a call: ID numbers are hidden, and a sentence stands once.

const D = '[0-9०-९০-৯੦-੯૦-૯୦-୯௦-௯౦-౯೦-೯൦-൯]';
const NUMBER = new RegExp(`${D}(?:[\\s.,-]*${D}){7,}`, 'g');           // Aadhaar, account and phone numbers
const PAN = /\b[A-Z]{5}[\s-]?\d{4}[\s-]?[A-Z]\b/gi;
const EPIC = /\b[A-Z]{3}[\s-]?\d{7}\b/gi;

export function mask(text) {
  return String(text)
    .replace(PAN, '[removed]')
    .replace(EPIC, '[removed]')
    .replace(NUMBER, n => /^1800/.test(n) ? n : '[removed]');           // 1800 numbers are public helplines
}

// Samvaad sends a sentence again and again while it is being said, each time longer. Is this the same one? answered: Arzi
// has spoken since. A short word such as "yes" is then the answer to another question.
const bare = text => String(text).replace(/[^\p{L}\p{M}\p{N}]/gu, '').toLowerCase();
export function grows(before, now, answered) {
  const a = bare(before ?? ''); return a.length > (answered ? 12 : 0) && bare(now).startsWith(a);
}
